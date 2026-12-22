"""Acceptance tests for handloop/results_server.py (step 14). Written first by the assistant.

Four groups: the two tools; handle(), one message at a time; serve(), on text streams in memory; and
the real process, talked to by raw bytes, by your own McpClient of step 7, and by the official SDK
(that last test is skipped when the `mcp` package is not installed)."""
import io
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from handloop import results_server as rs
from handloop.mcp_client import McpClient
from handloop.tools import ToolError

ROOT = Path(__file__).resolve().parent.parent
LINE_A = "run_a: fixed 2/3, model qwen3:8b, started 2026-12-14 20:44"


def write_result(folder, name, resolved, model="qwen3:8b"):
    (folder / f"{name}.json").write_text(json.dumps({
        "config": {"model": model, "label": name}, "started": "2026-12-14 20:44",
        "runs": [{"task": "s01", "answer": "税率", "resolved": r} for r in resolved]},
        ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def folder(tmp_path):
    results = tmp_path / "results"
    results.mkdir()
    write_result(results, "run_b", [False])
    write_result(results, "run_a", [True, False, True])
    (results / "run_a.log").write_text("not a result", encoding="utf-8")
    write_result(tmp_path, "secret", [True])            # next to the folder, not in it
    return results


def request(method, params=None, id=1):
    message = {"jsonrpc": "2.0", "id": id, "method": method}
    return message if params is None else {**message, "params": params}


def call(folder, name, arguments=None, id=1):
    params = {"name": name} if arguments is None else {"name": name, "arguments": arguments}
    return rs.handle(request("tools/call", params, id), folder)


# ---- the tools ------------------------------------------------------------------------------
def test_results_are_listed_by_name(folder):
    assert rs.list_results(folder) == "run_a\nrun_b"


def test_an_empty_folder_has_no_results(tmp_path):
    assert rs.list_results(tmp_path) == "No results."


def test_a_summary_is_one_line(folder):
    assert rs.result_summary(folder, "run_a") == LINE_A


def test_a_real_result_file():
    assert rs.result_summary(ROOT / "results", "step7_mcp") == \
        "step7_mcp: fixed 52/90, model qwen3:8b, started 2026-12-14 20:44"


@pytest.mark.parametrize("name", ["nope", "../secret", "run_a.json", "run_a.log", ""])
def test_a_name_that_is_not_listed_is_a_tool_error(folder, name):
    with pytest.raises(ToolError) as caught:
        rs.result_summary(folder, name)
    text = str(caught.value)
    assert name in text and "run_a" in text and "run_b" in text


# ---- handle() -------------------------------------------------------------------------------
@pytest.mark.parametrize("version", ["2025-06-18", "1999-01-01"])
def test_initialize_answers_with_the_version_this_server_supports(folder, version):
    params = {"protocolVersion": version, "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}
    assert rs.handle(request("initialize", params), folder) == {
        "jsonrpc": "2.0", "id": 1, "result": {
            "protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
            "serverInfo": {"name": "handloop-results", "version": "0.1"}}}


@pytest.mark.parametrize("id", [0, 7, "abc"])
def test_the_answer_carries_the_id_of_the_request(folder, id):
    assert rs.handle(request("ping", id=id), folder) == {"jsonrpc": "2.0", "id": id, "result": {}}


@pytest.mark.parametrize("method", ["notifications/initialized", "notifications/cancelled", "ping"])
def test_a_message_without_an_id_gets_no_answer(folder, method):
    assert rs.handle({"jsonrpc": "2.0", "method": method}, folder) is None


def test_the_tools_are_described(folder):
    tools = rs.handle(request("tools/list", {}), folder)["result"]["tools"]
    assert [t["name"] for t in tools] == ["list_results", "result_summary"]
    assert all(t["description"].strip() for t in tools)
    assert all(t["inputSchema"]["type"] == "object" for t in tools)
    assert not tools[0]["inputSchema"].get("properties")
    assert tools[1]["inputSchema"]["properties"]["name"]["type"] == "string"
    assert tools[1]["inputSchema"]["required"] == ["name"]


@pytest.mark.parametrize("arguments", [None, {}])
def test_a_tool_without_parameters_may_be_called_without_arguments(folder, arguments):
    assert call(folder, "list_results", arguments) == {
        "jsonrpc": "2.0", "id": 1,
        "result": {"content": [{"type": "text", "text": "run_a\nrun_b"}], "isError": False}}


def test_a_tool_gets_its_arguments(folder):
    assert call(folder, "result_summary", {"name": "run_a"})["result"] == \
        {"content": [{"type": "text", "text": LINE_A}], "isError": False}


@pytest.mark.parametrize("arguments, expected", [({"name": "nope"}, "nope"), ({}, "name"), (None, "name")])
def test_a_mistake_the_model_can_fix_is_a_result_with_is_error(folder, arguments, expected):
    answer = call(folder, "result_summary", arguments)
    assert "error" not in answer
    assert answer["result"]["isError"] is True
    assert expected in answer["result"]["content"][0]["text"]


def test_an_unknown_tool_is_a_protocol_error(folder):
    assert call(folder, "delete_results", {}, id=5) == {
        "jsonrpc": "2.0", "id": 5, "error": {"code": -32602, "message": "Unknown tool: delete_results"}}


def test_an_unknown_method_is_a_protocol_error(folder):
    assert rs.handle(request("resources/list"), folder) == {
        "jsonrpc": "2.0", "id": 1, "error": {"code": -32601, "message": "Method not found: resources/list"}}


def test_a_tool_that_breaks_is_an_internal_error(folder):
    (folder / "half.json").write_text('{"config": {"mod', encoding="utf-8")
    answer = call(folder, "result_summary", {"name": "half"})
    assert "result" not in answer
    assert answer["error"]["code"] == -32603 and answer["error"]["message"]


# ---- serve() --------------------------------------------------------------------------------
class Out(io.StringIO):
    """Remembers how much had been written at each flush."""
    def __init__(self):
        super().__init__()
        self.flushed = []

    def flush(self):
        self.flushed.append(self.getvalue().count("\n"))


def test_one_line_in_one_line_out(folder):
    lines = [json.dumps(request("ping", id=0)), "",
             json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
             "this is not JSON",
             json.dumps(request("tools/call", {"name": "list_results"}, id=2))]
    out = Out()
    rs.serve(folder, io.StringIO("\n".join(lines) + "\n"), out)
    answers = [json.loads(line) for line in out.getvalue().splitlines()]
    assert [a["id"] for a in answers] == [0, None, 2]
    assert answers[1]["error"]["code"] == -32700 and answers[1]["error"]["message"]
    assert answers[2]["result"]["content"][0]["text"] == "run_a\nrun_b"
    assert {1, 2, 3} <= set(out.flushed)                # every answer was flushed when it was written


# ---- the real process -----------------------------------------------------------------------
def command(folder):
    return [sys.executable, "-m", "handloop.results_server", str(folder)]


def test_the_process_speaks_utf8_and_stops_when_its_input_ends(folder):
    write_result(folder, "税率", [True], model="模型")
    message = json.dumps(request("tools/call", {"name": "result_summary", "arguments": {"name": "税率"}}),
                         ensure_ascii=False)
    # Start Python with pipes that are not UTF-8, as on a Windows machine without PYTHONUTF8, so
    # that the result does not depend on the settings of this machine.
    env = {**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"}
    done = subprocess.run(command(folder), input=(message + "\n").encode("utf-8"),
                          capture_output=True, cwd=ROOT, timeout=30, env=env)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    answer = json.loads(done.stdout.decode("utf-8"))    # exactly one line, nothing else on stdout
    assert answer["result"]["content"][0]["text"] == "税率: fixed 1/1, model 模型, started 2026-12-14 20:44"


@pytest.mark.parametrize("arguments", [[], ["a", "b"]])
def test_wrong_command_line_arguments_print_the_usage(arguments):
    done = subprocess.run([sys.executable, "-m", "handloop.results_server", *arguments],
                          stdin=subprocess.DEVNULL, capture_output=True, cwd=ROOT, timeout=30)
    assert done.returncode != 0
    assert b"usage" in done.stderr and done.stdout == b""


@pytest.fixture
def client(folder):
    """Your McpClient waits for an answer without a time limit, so a server that never answers (a
    forgotten flush, say) would hang the test. After 10 seconds the server is killed instead, and
    the client raises RuntimeError."""
    c = McpClient(command(folder), cwd=str(ROOT))
    timer = threading.Timer(10, lambda: c.process and c.process.kill())
    timer.start()
    yield c
    timer.cancel()


def test_your_own_client_can_use_it(client):
    with client:
        assert [s["function"]["name"] for s in client.tool_specs] == ["list_results", "result_summary"]
        assert client.call_tool("result_summary", {"name": "run_a"}) == LINE_A
        with pytest.raises(ToolError, match="nope"):
            client.call_tool("result_summary", {"name": "nope"})
        with pytest.raises(RuntimeError, match="Unknown tool: boom"):
            client.call_tool("boom", {})
        assert client.call_tool("list_results", {}) == "run_a\nrun_b"      # still alive
    assert client.process.returncode == 0               # it stopped by itself, it was not killed


def test_the_official_client_can_use_it(folder):
    pytest.importorskip("mcp")
    import anyio
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def talk():
        server = StdioServerParameters(command=command(folder)[0], args=command(folder)[1:], cwd=str(ROOT))
        with anyio.fail_after(10):
            async with stdio_client(server) as (read, write), ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                result = await session.call_tool("result_summary", {"name": "run_a"})
                return [t.name for t in tools.tools], result.content[0].text

    assert anyio.run(talk) == (["list_results", "result_summary"], LINE_A)
