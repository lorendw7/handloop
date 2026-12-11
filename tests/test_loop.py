"""Acceptance tests for handloop/loop.py (step 2). Written first by the assistant; they pass once
run() works. A fake chat() stands in for the model, so no Ollama is needed."""
from handloop import loop

SPECS = [{"type": "function", "function": {"name": "echo", "description": "Echo.", "parameters": {}}}]


def reply(content="", tool_calls=(), prompt_tokens=10, output_tokens=5):
    message = {"role": "assistant", "content": content}
    if tool_calls:
        message["tool_calls"] = [{"function": {"name": n, "arguments": a}} for n, a in tool_calls]
    return {"message": message, "prompt_eval_count": prompt_tokens, "eval_count": output_tokens}


class FakeChat:
    """Answers with the scripted replies in order (the last one repeats) and keeps what it was sent."""

    def __init__(self, *replies):
        self.replies, self.sent, self.tools = list(replies), [], []

    def __call__(self, messages, tools, **kwargs):
        self.sent.append([dict(m) for m in messages])
        self.tools.append(tools)
        return self.replies[min(len(self.sent), len(self.replies)) - 1]


def no_tools(name, args):
    raise AssertionError(f"no tool should run, but {name} was called")


def test_answer_without_tools():
    chat = FakeChat(reply("hi"))
    result = loop.run("hello", system_prompt="SYS", tool_specs=SPECS, call_tool=no_tools, chat=chat)
    assert result["answer"] == "hi"
    assert result["stop_reason"] == "answered"
    assert len(chat.sent) == 1


def test_history_starts_with_system_then_user():
    chat = FakeChat(reply("hi"))
    loop.run("hello", system_prompt="SYS", tool_specs=SPECS, call_tool=no_tools, chat=chat)
    assert chat.sent[0][0] == {"role": "system", "content": "SYS"}
    assert chat.sent[0][1] == {"role": "user", "content": "hello"}


def test_tool_result_goes_back_to_the_model():
    ran = []

    def call_tool(name, args):
        ran.append((name, args))
        return '"pong"'

    first = reply(tool_calls=[("echo", {"x": 1})])
    chat = FakeChat(first, reply("done"))
    result = loop.run("ping", system_prompt="SYS", tool_specs=SPECS, call_tool=call_tool, chat=chat)

    assert ran == [("echo", {"x": 1})]
    second_request = chat.sent[1]
    assert second_request[2] == first["message"]  # the model's own message, unchanged
    assert second_request[3] == {"role": "tool", "tool_name": "echo", "content": '"pong"'}
    assert result["answer"] == "done"
    assert result["stop_reason"] == "answered"


def test_two_calls_in_one_reply_run_in_order():
    ran = []

    def call_tool(name, args):
        ran.append(args["x"])
        return str(args["x"])

    chat = FakeChat(reply(tool_calls=[("echo", {"x": 1}), ("echo", {"x": 2})]), reply("done"))
    loop.run("ping", system_prompt="SYS", tool_specs=SPECS, call_tool=call_tool, chat=chat)

    assert ran == [1, 2]
    assert [m["content"] for m in chat.sent[1][3:]] == ["1", "2"]


def test_tools_are_sent_on_every_call():
    chat = FakeChat(reply(tool_calls=[("echo", {})]), reply("done"))
    loop.run("ping", system_prompt="SYS", tool_specs=SPECS, call_tool=lambda n, a: "ok", chat=chat)
    assert chat.tools == [SPECS, SPECS]


def test_stops_after_max_steps():
    chat = FakeChat(reply(tool_calls=[("echo", {})]))  # always asks for the tool again
    result = loop.run("ping", system_prompt="SYS", tool_specs=SPECS, call_tool=lambda n, a: "ok",
                      chat=chat, max_steps=3)
    assert len(chat.sent) == 3
    assert result["stop_reason"] == "max_steps"
    assert result["answer"] is None


def test_returns_the_whole_history():
    chat = FakeChat(reply(tool_calls=[("echo", {})]), reply("done"))
    result = loop.run("ping", system_prompt="SYS", tool_specs=SPECS, call_tool=lambda n, a: "ok", chat=chat)
    roles = [m["role"] for m in result["messages"]]
    assert roles == ["system", "user", "assistant", "tool", "assistant"]
    assert result["messages"][-1]["content"] == "done"
