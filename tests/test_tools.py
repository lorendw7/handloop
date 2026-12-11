"""The workspace tools. Written by the assistant."""
import pytest

from handloop.tools import TOOL_NAMES, TOOL_SPECS, ToolError, Workspace


@pytest.fixture
def ws(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text("def f(x):\n    return x + 1\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("from pkg.a import f\n\n\ndef test_f():\n    assert f(1) == 2\n",
                                                   encoding="utf-8")
    (tmp_path / "pkg" / "__pycache__").mkdir()
    (tmp_path / "pkg" / "__pycache__" / "a.pyc").write_bytes(b"x")
    return Workspace(tmp_path)


def test_specs_match_the_methods():
    assert TOOL_NAMES == ["list_files", "read_file", "search_code", "edit_file", "run_tests"]
    for spec in TOOL_SPECS:
        assert spec["type"] == "function"
        assert spec["function"]["parameters"]["type"] == "object"


def test_list_files_skips_caches(ws):
    assert ws.call_tool("list_files", {}) == "pkg/a.py\ntests/test_a.py"


def test_read_file(ws):
    assert ws.call_tool("read_file", {"path": "pkg/a.py"}) == "def f(x):\n    return x + 1\n"


def test_search_code(ws):
    assert ws.call_tool("search_code", {"text": "def f"}) == "pkg/a.py:1: def f(x):"
    assert ws.call_tool("search_code", {"text": "nothing"}).startswith("No line contains")


def test_edit_then_tests_fail(ws):
    assert ws.call_tool("run_tests", {}).startswith("PASSED")
    out = ws.call_tool("edit_file", {"path": "pkg/a.py", "old_text": "x + 1", "new_text": "x + 2"})
    assert out.startswith("Edited pkg/a.py")
    assert (ws.root / "pkg" / "a.py").read_bytes() == b"def f(x):\n    return x + 2\n"
    assert ws.call_tool("run_tests", {}).startswith("FAILED")


@pytest.mark.parametrize("name, args, words", [
    ("read_file", {"path": "nope.py"}, "no file"),
    ("read_file", {"path": "../outside.py"}, "outside the repository"),
    ("edit_file", {"path": "pkg/a.py", "old_text": "missing", "new_text": ""}, "not found"),
    ("edit_file", {"path": "pkg/a.py", "old_text": "x", "new_text": "y"}, "appears 2 times"),
    ("edit_file", {"path": "pkg/a.py", "old_text": "", "new_text": "y"}, "cannot be empty"),
    ("read_file", {"file": "pkg/a.py"}, "Wrong arguments"),
    ("delete_file", {}, "no tool"),
])
def test_wrong_calls_raise_a_message_for_the_model(ws, name, args, words):
    with pytest.raises(ToolError, match=words):
        ws.call_tool(name, args)


def test_failed_edit_changes_nothing(ws):
    before = (ws.root / "pkg" / "a.py").read_text(encoding="utf-8")
    with pytest.raises(ToolError):
        ws.call_tool("edit_file", {"path": "pkg/a.py", "old_text": "x", "new_text": "y"})
    assert (ws.root / "pkg" / "a.py").read_text(encoding="utf-8") == before


def test_finish_check_wants_an_edit_and_a_passing_test_run_after_it(ws):
    assert "not changed any file" in ws.finish_check()
    ws.call_tool("run_tests", {})
    assert "not changed any file" in ws.finish_check()
    ws.call_tool("edit_file", {"path": "pkg/a.py", "old_text": "x + 1", "new_text": "x + 2"})
    assert "after the last test run" in ws.finish_check()
    ws.call_tool("run_tests", {})
    assert "The tests fail" in ws.finish_check()
    ws.call_tool("edit_file", {"path": "pkg/a.py", "old_text": "x + 2", "new_text": "x + 1"})
    ws.call_tool("run_tests", {})
    assert ws.finish_check() is None


def test_failed_edit_does_not_count_as_an_edit(ws):
    with pytest.raises(ToolError):
        ws.call_tool("edit_file", {"path": "pkg/a.py", "old_text": "missing", "new_text": ""})
    assert "not changed any file" in ws.finish_check()
