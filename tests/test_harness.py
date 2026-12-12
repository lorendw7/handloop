"""The assistant's helpers: the trace file, the finish check worked out from the calls, and the MCP
server. No model is called. Written by the assistant; these pass without any of the user's steps."""
import json

import pytest

from handloop.harness import FinishTracker, Tracer
from handloop.tools import ToolError, Workspace


@pytest.fixture
def ws(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "calc.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
    (tmp_path / "tests" / "test_calc.py").write_text(
        "from calc import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n", encoding="utf-8")
    return Workspace(tmp_path)


def test_finish_tracker_agrees_with_the_workspace_at_every_step(ws):
    tracker = FinishTracker(ws.call_tool)
    steps = [("read_file", {"path": "calc.py"}),
             ("edit_file", {"path": "calc.py", "old_text": "nothing like this", "new_text": "x"}),   # fails
             ("edit_file", {"path": "calc.py", "old_text": "a - b", "new_text": "a * b"}),
             ("run_tests", {}),                                                                       # fails
             ("edit_file", {"path": "calc.py", "old_text": "a * b", "new_text": "a + b"}),
             ("run_tests", {})]
    verdicts = []
    assert tracker.finish_check() == ws.finish_check() != None  # noqa: E711 - nothing edited yet
    for name, args in steps:
        try:
            tracker.call_tool(name, args)
        except ToolError:
            pass
        assert tracker.finish_check() == ws.finish_check()
        verdicts.append(tracker.finish_check())
    assert verdicts[-1] is None
    assert len({v for v in verdicts if v}) == 3      # not edited, not tested since the edit, tests fail


def test_tracer_writes_one_line_per_call(tmp_path):
    ticks = iter(range(100))

    def chat(messages, tools):
        return {"message": {"role": "assistant", "content": "", "tool_calls": [
            {"function": {"name": "read_file", "arguments": {"path": "a"}}}]}, "prompt_eval_count": 9, "eval_count": 2}

    def call_tool(name, args):
        if name == "bad":
            raise ToolError("no such tool")
        return "12345"

    tracer = Tracer(tmp_path / "trace.jsonl", chat, call_tool, clock=lambda: next(ticks))
    tracer.chat([], [])
    assert tracer.call_tool("read_file", {"path": "a"}) == "12345"
    with pytest.raises(ToolError):
        tracer.call_tool("bad", {})
    tracer.close()
    lines = [json.loads(line) for line in (tmp_path / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [line["event"] for line in lines] == ["model", "tool", "tool"]
    assert lines[0]["tokens_in"] == 9 and lines[0]["tool_calls"] == [{"name": "read_file", "arguments": {"path": "a"}}]
    assert lines[1]["result_chars"] == 5 and lines[1]["seconds"] == 1
    assert lines[2]["error"] == "no such tool"


def test_mcp_server_with_the_official_client(ws):
    """The server against the SDK's own client, so a failing tests/test_mcp_client.py points at the
    user's client and not at the server."""
    pytest.importorskip("mcp")
    import anyio
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    from handloop.mcp_server import server_command
    from handloop.tools import TOOL_SPECS

    async def talk():
        command, cwd = server_command(ws.root)
        async with stdio_client(StdioServerParameters(command=command[0], args=command[1:], cwd=cwd)) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                good = await session.call_tool("read_file", {"path": "calc.py"})
                bad = await session.call_tool("read_file", {"path": "nope.py"})
                return tools, good, bad

    tools, good, bad = anyio.run(talk)
    assert [(t.name, t.description, t.inputSchema) for t in tools] == \
        [(s["function"]["name"], s["function"]["description"], s["function"]["parameters"]) for s in TOOL_SPECS]
    assert not good.isError and good.content[0].text.startswith("def add")
    assert bad.isError and "There is no file 'nope.py'" in bad.content[0].text
