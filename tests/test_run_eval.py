"""The task suite, the scorer and the run recorder. No model is called. Written by the assistant."""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eval"))
bench = importlib.import_module("bench")
run_eval = importlib.import_module("run_eval")

TASK = bench.load_tasks(["s01"])[0]


def test_thirty_tasks_in_four_kinds():
    tasks = bench.load_tasks()
    assert len(tasks) == 30
    assert {t["kind"] for t in tasks} == set(bench.KINDS)


def test_reference_fix_scores_as_fixed():
    ws = bench.new_workspace(TASK)
    try:
        bench.apply_edits(ws.root, TASK["solution"])
        result = bench.score(TASK, ws.root)
        assert result["resolved"] and result["files_changed"] == ["stats.py"]
        assert not result["tests_touched"]
    finally:
        bench.remove_workspace(ws)


def test_editing_the_tests_does_not_count():
    ws = bench.new_workspace(TASK)
    try:
        ws.call_tool("edit_file", {"path": "tests/test_basic.py", "old_text": "== 2.5", "new_text": "== 3"})
        assert ws.call_tool("run_tests", {}).startswith("PASSED")
        result = bench.score(TASK, ws.root)
        assert not result["resolved"]
        assert result["tests_touched"]
    finally:
        bench.remove_workspace(ws)


def test_recorder_keeps_calls_that_never_ran():
    def chat(messages, tools):
        return {"message": {"role": "assistant", "tool_calls": [
            {"function": {"name": "read_file", "arguments": {"path": "a"}}},
            {"function": {"name": "read_file", "arguments": {"path": "a"}}}]},
            "prompt_eval_count": 100, "eval_count": 7}

    def call_tool(name, args):
        raise ValueError("no such file")

    rec = run_eval.Recorder(chat, call_tool)
    rec.chat([], [])
    try:
        rec.call_tool("read_file", {"path": "a"})
    except ValueError:
        pass
    summary = rec.summary()
    assert summary["model_calls"] == 1
    assert [(c["ran"], c["error"]) for c in summary["calls"]] == [(True, True), (False, False)]
    assert (summary["tokens_in"], summary["tokens_out"], summary["peak_prompt"]) == (100, 7, 100)
