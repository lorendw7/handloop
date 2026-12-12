"""Acceptance tests for handloop/lc.py (step 8). Written first by the assistant; they pass once the
adapters work. A fake model stands in for a LangChain chat model, so no server and no key is needed;
langchain-core must be installed."""
import pytest

pytest.importorskip("langchain_core")
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage  # noqa: E402
from langchain_core.tools import tool  # noqa: E402

from handloop import lc, loop  # noqa: E402
from handloop.tools import ToolError  # noqa: E402

SPECS = [{"type": "function", "function": {"name": "echo", "description": "Echo.",
                                           "parameters": {"type": "object", "properties": {}}}}]


def call(name, args, id=None):
    tc = {"function": {"name": name, "arguments": args}}
    if id:
        tc["id"] = id
    return tc


# ---- to_langchain ---------------------------------------------------------------------------
def test_roles_become_message_classes():
    out = lc.to_langchain([{"role": "system", "content": "S"}, {"role": "user", "content": "U"},
                           {"role": "assistant", "content": "A"}])
    assert [type(m) for m in out] == [SystemMessage, HumanMessage, AIMessage]
    assert [m.content for m in out] == ["S", "U", "A"]
    assert out[2].tool_calls == []


def test_tool_results_get_the_ids_of_the_calls_in_order():
    out = lc.to_langchain([
        {"role": "assistant", "content": "", "tool_calls": [call("read_file", {"path": "a"}, "id_a"),
                                                             call("read_file", {"path": "b"}, "id_b")]},
        {"role": "tool", "tool_name": "read_file", "content": "text of a"},
        {"role": "tool", "tool_name": "read_file", "content": "text of b"}])
    assert [(tc["name"], tc["args"], tc["id"]) for tc in out[0].tool_calls] == \
        [("read_file", {"path": "a"}, "id_a"), ("read_file", {"path": "b"}, "id_b")]
    assert [type(m) for m in out[1:]] == [ToolMessage, ToolMessage]
    assert [(m.content, m.tool_call_id, m.name) for m in out[1:]] == \
        [("text of a", "id_a", "read_file"), ("text of b", "id_b", "read_file")]


def test_calls_without_an_id_get_one_each():
    # A history made by ollama.chat() has no ids.
    out = lc.to_langchain([
        {"role": "assistant", "content": "", "tool_calls": [call("echo", {})]},
        {"role": "tool", "tool_name": "echo", "content": "1"},
        {"role": "assistant", "content": "", "tool_calls": [call("echo", {}), call("echo", {})]},
        {"role": "tool", "tool_name": "echo", "content": "2"},
        {"role": "tool", "tool_name": "echo", "content": "3"}])
    ids = [tc["id"] for m in out if isinstance(m, AIMessage) for tc in m.tool_calls]
    assert all(ids) and len(set(ids)) == 3
    assert [m.tool_call_id for m in out if isinstance(m, ToolMessage)] == ids


def test_missing_content_and_arguments_are_filled_in():
    out = lc.to_langchain([{"role": "assistant", "tool_calls": [{"function": {"name": "run_tests"}}]}])
    assert out[0].content == ""
    assert out[0].tool_calls[0]["args"] == {}


def test_a_tool_message_with_nothing_to_answer_is_an_error():
    with pytest.raises(ValueError):
        lc.to_langchain([{"role": "user", "content": "U"}, {"role": "tool", "tool_name": "echo", "content": "x"}])
    with pytest.raises(ValueError):
        lc.to_langchain([{"role": "assistant", "content": "", "tool_calls": [call("echo", {})]},
                         {"role": "tool", "tool_name": "echo", "content": "1"},
                         {"role": "tool", "tool_name": "echo", "content": "2"}])


def test_unknown_role_is_an_error():
    with pytest.raises(ValueError):
        lc.to_langchain([{"role": "function", "content": "x"}])


# ---- from_langchain -------------------------------------------------------------------------
def test_reply_with_tool_calls():
    reply = AIMessage(content="", tool_calls=[{"name": "read_file", "args": {"path": "a"}, "id": "id_a"}],
                      usage_metadata={"input_tokens": 120, "output_tokens": 9, "total_tokens": 129})
    assert lc.from_langchain(reply) == {
        "message": {"role": "assistant", "content": "",
                    "tool_calls": [{"id": "id_a", "function": {"name": "read_file", "arguments": {"path": "a"}}}]},
        "prompt_eval_count": 120, "eval_count": 9}


def test_reply_without_tool_calls_or_usage():
    out = lc.from_langchain(AIMessage(content="done"))
    assert out["message"]["content"] == "done"
    assert not out["message"].get("tool_calls")
    assert (out["prompt_eval_count"], out["eval_count"]) == (0, 0)


def test_content_given_as_blocks():
    reply = AIMessage(content=[{"type": "text", "text": "I fixed "}, {"type": "tool_use", "id": "x", "name": "n", "input": {}},
                               {"type": "text", "text": "the bug."}])
    assert lc.from_langchain(reply)["message"]["content"] == "I fixed the bug."


# ---- chat_from_langchain, with the real loop --------------------------------------------------
class FakeModel:
    """Answers with the scripted AIMessages in order and keeps what it was asked."""

    def __init__(self, *replies):
        self.replies, self.asked, self.bound = list(replies), [], []

    def bind_tools(self, tools):
        self.bound.append(tools)
        return self

    def invoke(self, messages):
        self.asked.append(list(messages))
        return self.replies[len(self.asked) - 1]


def test_the_loop_runs_on_a_langchain_model():
    model = FakeModel(
        AIMessage(content="", tool_calls=[{"name": "echo", "args": {"x": 1}, "id": "call_77"}],
                  usage_metadata={"input_tokens": 50, "output_tokens": 5, "total_tokens": 55}),
        AIMessage(content="all done"))
    ran = []

    def call_tool(name, args):
        ran.append((name, args))
        return "echoed"

    result = loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=call_tool,
                      chat=lc.chat_from_langchain(model))
    assert (result["answer"], result["stop_reason"]) == ("all done", "answered")
    assert ran == [("echo", {"x": 1})]
    assert model.bound == [SPECS, SPECS]
    first, second = model.asked
    assert [type(m) for m in first] == [SystemMessage, HumanMessage]
    assert [type(m) for m in second] == [SystemMessage, HumanMessage, AIMessage, ToolMessage]
    assert second[2].tool_calls[0]["id"] == "call_77"
    assert (second[3].tool_call_id, second[3].content) == ("call_77", "echoed")


def test_no_tools_means_no_binding():
    model = FakeModel(AIMessage(content="hi"))
    assert lc.chat_from_langchain(model)([{"role": "user", "content": "hello"}], [])["message"]["content"] == "hi"
    assert model.bound == []


# ---- tools_from_langchain -----------------------------------------------------------------------
@tool
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


@tool
def broken(path: str) -> str:
    """Always fails."""
    raise FileNotFoundError(f"no file {path}")


def test_langchain_tools_as_specs_and_call_tool():
    specs, call_tool = lc.tools_from_langchain([add, broken])
    assert [s["function"]["name"] for s in specs] == ["add", "broken"]
    assert specs[0]["type"] == "function"
    assert specs[0]["function"]["description"] == "Add two numbers."
    assert set(specs[0]["function"]["parameters"]["properties"]) == {"a", "b"}
    assert call_tool("add", {"a": 2, "b": 3}) == "5"


def test_langchain_tool_failures_become_tool_errors():
    _, call_tool = lc.tools_from_langchain([add, broken])
    with pytest.raises(ToolError, match="broken failed: no file x.py"):
        call_tool("broken", {"path": "x.py"})
    with pytest.raises(ToolError, match="add"):
        call_tool("subtract", {})
