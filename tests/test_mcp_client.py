"""Acceptance tests for handloop/mcp_client.py (step 7). Written first by the assistant.

The first group starts the real server (handloop/mcp_server.py, built on the official MCP SDK) on
a small repository; the second group starts tests/fake_mcp_server.py, which misbehaves on purpose.
The SDK is needed for the first group only."""
import sys
from pathlib import Path

import pytest

from handloop import mcp_client
from handloop.tools import TOOL_SPECS, ToolError

FAKE = [sys.executable, str(Path(__file__).with_name("fake_mcp_server.py"))]


def test_to_tool_spec():
    schema = {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}
    assert mcp_client.to_tool_spec({"name": "read_file", "description": "Read.", "inputSchema": schema}) == \
        {"type": "function", "function": {"name": "read_file", "description": "Read.", "parameters": schema}}
    assert mcp_client.to_tool_spec({"name": "x", "inputSchema": {}})["function"]["description"] == ""


# ---- against the real server ---------------------------------------------------------------
@pytest.fixture
def repo(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "calc.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
    (tmp_path / "tests" / "test_calc.py").write_text(
        "from calc import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(repo):
    pytest.importorskip("mcp")
    from handloop.mcp_server import server_command
    with mcp_client.McpClient(*server_command(repo)) as c:
        yield c


def test_the_server_tools_are_listed_in_ollama_shape(client):
    assert client.tool_specs == TOOL_SPECS


def test_a_tool_runs_on_the_server(client):
    assert client.call_tool("read_file", {"path": "calc.py"}) == "def add(a, b):\n    return a - b\n"
    assert client.call_tool("list_files", {}).splitlines() == ["calc.py", "tests/test_calc.py"]


def test_fixing_a_bug_through_the_server(client, repo):
    assert client.call_tool("run_tests", {}).startswith("FAILED")
    client.call_tool("edit_file", {"path": "calc.py", "old_text": "a - b", "new_text": "a + b"})
    assert "a + b" in (repo / "calc.py").read_text(encoding="utf-8")
    assert client.call_tool("run_tests", {}).startswith("PASSED")


def test_a_tool_failure_is_a_tool_error_with_the_tools_own_message(client):
    with pytest.raises(ToolError, match="There is no file 'nope.py'"):
        client.call_tool("read_file", {"path": "nope.py"})
    with pytest.raises(ToolError, match="Wrong arguments for read_file"):
        client.call_tool("read_file", {"file": "calc.py"})
    assert client.call_tool("list_files", {})          # and the client still works afterwards


def test_non_ascii_text_survives(client, repo):
    (repo / "note.txt").write_text("税率は10％\n", encoding="utf-8")
    assert client.call_tool("read_file", {"path": "note.txt"}) == "税率は10％\n"


def test_close_stops_the_server(repo):
    pytest.importorskip("mcp")
    from handloop.mcp_server import server_command
    c = mcp_client.McpClient(*server_command(repo))
    c.close()                                           # before start(): nothing to do
    c.start()
    assert c.process.poll() is None
    c.close()
    assert c.process.poll() is not None
    c.close()                                           # twice: still fine


# ---- against the fake server -----------------------------------------------------------------
@pytest.fixture
def fake():
    with mcp_client.McpClient(FAKE) as c:
        yield c


def test_handshake_order_and_notifications_are_skipped(fake):
    # The fake refuses tools/list until notifications/initialized has arrived, and writes a log
    # notification before every answer.
    assert [s["function"]["name"] for s in fake.tool_specs] == ["echo", "plain"]
    assert fake.tool_specs[1]["function"]["description"] == ""


def test_text_items_are_joined(fake):
    assert fake.call_tool("echo", {"text": "héllo"}) == "héllo\nsecond part"


def test_is_error_raises_tool_error(fake):
    with pytest.raises(ToolError, match="it went wrong"):
        fake.call_tool("fail", {})


def test_a_json_rpc_error_raises_runtime_error(fake):
    with pytest.raises(RuntimeError, match="Unknown tool: boom") as caught:
        fake.call_tool("boom", {})
    assert not isinstance(caught.value, ToolError)
    assert fake.call_tool("echo", {"text": "still here"}).startswith("still here")


def test_a_server_that_dies_raises_runtime_error(fake):
    with pytest.raises(RuntimeError):
        fake.call_tool("die", {})
