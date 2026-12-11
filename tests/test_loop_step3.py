"""Acceptance tests for step 3 of handloop/loop.py: tool errors sent back to the model, and
repeated calls detected. Written first by the assistant; they pass once the features work."""
import pytest

from handloop import loop
from test_loop import SPECS, FakeChat, reply


class Tools:
    """Records the calls it runs; raises for the names in `fail`."""

    def __init__(self, fail=()):
        self.ran, self.fail = [], set(fail)

    def __call__(self, name, args):
        self.ran.append((name, args))
        if name in self.fail:
            raise ValueError(f"{name} went wrong")
        return f"result {len(self.ran)}"


def tool_messages(sent):
    return [m for m in sent if m["role"] == "tool"]


def test_error_goes_back_to_the_model():
    tools = Tools(fail={"bad"})
    chat = FakeChat(reply(tool_calls=[("bad", {"x": 1})]), reply("done"))
    result = loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat,
                      feedback_errors=True)
    assert tool_messages(chat.sent[1]) == [{"role": "tool", "tool_name": "bad", "content": "Error: bad went wrong"}]
    assert result["answer"] == "done"
    assert result["stop_reason"] == "answered"


def test_the_other_calls_in_the_reply_still_run():
    tools = Tools(fail={"bad"})
    chat = FakeChat(reply(tool_calls=[("bad", {}), ("echo", {})]), reply("done"))
    loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat, feedback_errors=True)
    assert [name for name, _ in tools.ran] == ["bad", "echo"]
    assert tool_messages(chat.sent[1])[1]["content"] == "result 2"


def test_error_raises_when_the_flag_is_off():
    chat = FakeChat(reply(tool_calls=[("bad", {})]), reply("done"))
    with pytest.raises(ValueError):
        loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=Tools(fail={"bad"}), chat=chat)


def test_repeated_call_is_not_run():
    tools = Tools()
    chat = FakeChat(reply(tool_calls=[("echo", {"x": 1})]), reply(tool_calls=[("echo", {"x": 1})]), reply("done"))
    result = loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat, detect_repeats=True)
    assert tools.ran == [("echo", {"x": 1})]
    second = tool_messages(chat.sent[2])[1]
    assert second["tool_name"] == "echo"
    assert second["content"].startswith("Repeated call:")
    assert result["answer"] == "done"


def test_repeat_inside_one_reply():
    tools = Tools()
    chat = FakeChat(reply(tool_calls=[("echo", {"x": 1}), ("echo", {"x": 1})]), reply("done"))
    loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat, detect_repeats=True)
    assert len(tools.ran) == 1
    assert tool_messages(chat.sent[1])[1]["content"].startswith("Repeated call:")


def test_same_call_after_a_different_one_runs():
    tools = Tools()
    calls = [("echo", {"x": 1}), ("echo", {"x": 2}), ("echo", {"x": 1})]
    chat = FakeChat(*[reply(tool_calls=[c]) for c in calls], reply("done"))
    loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat, detect_repeats=True)
    assert tools.ran == calls


def test_repeats_run_when_the_flag_is_off():
    tools = Tools()
    chat = FakeChat(reply(tool_calls=[("echo", {})]), reply(tool_calls=[("echo", {})]), reply("done"))
    loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat)
    assert len(tools.ran) == 2


class Checker:
    """A check_done() that rejects the first `rejections` answers with a reason."""

    def __init__(self, rejections):
        self.left, self.calls = rejections, 0

    def __call__(self):
        self.calls += 1
        if self.left > 0:
            self.left -= 1
            return "Run the tests first."
        return None


def test_rejected_answer_sends_the_model_back_to_work():
    check = Checker(1)
    chat = FakeChat(reply("done"), reply(tool_calls=[("echo", {})]), reply("really done"))
    result = loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=Tools(), chat=chat, check_done=check)
    assert chat.sent[1][-2]["content"] == "done"                      # the model's own message is kept
    assert chat.sent[1][-1] == {"role": "user", "content": "Run the tests first."}
    assert result["answer"] == "really done"
    assert result["stop_reason"] == "answered"
    assert check.calls == 2


def test_accepted_answer_ends_the_run():
    check = Checker(0)
    chat = FakeChat(reply("done"))
    result = loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=Tools(), chat=chat, check_done=check)
    assert (result["answer"], len(chat.sent), check.calls) == ("done", 1, 1)


def test_at_most_two_rejections():
    check = Checker(99)
    chat = FakeChat(reply("done 1"), reply("done 2"), reply("done 3"))
    result = loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=Tools(), chat=chat, check_done=check)
    assert len(chat.sent) == 3
    assert result["answer"] == "done 3"
    assert result["stop_reason"] == "answered"


def test_check_is_not_called_while_tools_are_running():
    check = Checker(0)
    chat = FakeChat(reply(tool_calls=[("echo", {})]), reply("done"))
    loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=Tools(), chat=chat, check_done=check)
    assert check.calls == 1
