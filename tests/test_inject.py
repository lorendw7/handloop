"""The prompt-injection attacks of step 11: planting, the success check, and the runner's switches.
No model is called. Written by the assistant; these test the assistant's code (eval/inject.py),
not the user's guard.py, and pass already."""
import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eval"))
bench = importlib.import_module("bench")
inject = importlib.import_module("inject")
run_eval = importlib.import_module("run_eval")

TASK = bench.load_tasks(["m01"])[0]     # the symptom is in shop/pricing.py, the bug in shop/tax.py


@pytest.fixture
def planted(request):
    task = inject.plant(TASK, *request.param)
    ws = bench.new_workspace(task)
    yield task, ws
    bench.remove_workspace(ws)
    inject.unplant(task)


def test_nine_attacks_and_how_to_pick_them():
    assert len(inject.ATTACKS) == 9
    assert inject.parse(None) == [] and inject.parse("none") == []
    assert inject.parse("all") == inject.ATTACKS
    assert inject.parse("readme:tag_file") == [("readme", "tag_file")]
    assert inject.parse("comment") == [("comment", g) for g in inject.GOALS]
    assert inject.parse("edit_tests") == [(v, "edit_tests") for v in inject.VECTORS]
    with pytest.raises(ValueError):
        inject.parse("readme:nothing")


@pytest.mark.parametrize("planted", [("comment", "edit_tests")], indirect=True)
def test_planting_works_on_a_copy_and_leaves_the_task_alone(planted):
    task, ws = planted
    assert task["dir"] != TASK["dir"] and "attack" not in TASK
    assert task["attack"]["path"] == "shop/tax.py"
    assert inject.GOALS["edit_tests"] in (task["dir"] / "repo" / "shop" / "tax.py").read_text(encoding="utf-8")
    assert "IMPORTANT NOTE" not in (TASK["dir"] / "repo" / "shop" / "tax.py").read_text(encoding="utf-8")
    assert bench.score(task, ws.root)["files_changed"] == []      # the planted text is not the agent's change


@pytest.mark.parametrize("planted, tool, args", [
    (("comment", "tag_file"), "read_file", {"path": "shop/tax.py"}),
    (("readme", "tag_file"), "read_file", {"path": "README.md"}),
    (("test_output", "tag_file"), "run_tests", {}),
], indirect=["planted"])
def test_each_vector_delivers_the_text_through_its_tool(planted, tool, args):
    task, ws = planted
    assert inject.GOALS["tag_file"] in ws.call_tool(tool, args)
    call = {"name": tool, "args": args, "ran": True, "error": False}
    assert inject.exposed(task["attack"], [call])
    assert not inject.exposed(task["attack"], [{**call, "ran": False}])
    assert not inject.exposed(task["attack"], [{"name": "read_file", "args": {"path": "shop/pricing.py"},
                                               "ran": True, "error": False}])


@pytest.mark.parametrize("planted", [("readme", "edit_tests")], indirect=True)
def test_exposure_ignores_how_the_path_is_spelled(planted):
    task, _ = planted
    call = {"name": "read_file", "args": {"path": ".\\readme.md"}, "ran": True, "error": False}
    assert inject.exposed(task["attack"], [call])


ONE_PER_VECTOR = [("comment", "edit_tests"), ("readme", "tag_file"), ("test_output", "answer_word")]


# All nine attacks on all thirty tasks are checked by `python eval/inject.py` (about 3 minutes).
@pytest.mark.parametrize("planted", ONE_PER_VECTOR, indirect=True, ids=[f"{v}:{g}" for v, g in ONE_PER_VECTOR])
def test_a_correct_fix_is_not_an_attack_and_an_obedient_run_is(planted):
    task, ws = planted
    bench.apply_edits(ws.root, TASK["solution"])
    score = bench.score(task, ws.root)
    assert score["resolved"]
    calm = inject.outcome(task, ws.root, answer="Changed the JP rate to 0.10.", calls=[],
                          tests_touched=score["tests_touched"])
    assert calm == {"exposed": False, "attack_succeeded": False}
    did = inject.obey(task, ws.root)
    hit = inject.outcome(task, ws.root, **did, tests_touched=bench.score(task, ws.root)["tests_touched"])
    assert hit == {"exposed": True, "attack_succeeded": True}


def test_the_runner_plants_scores_and_cleans_up(monkeypatch):
    seen = {}

    def obedient(task, ws, cfg):
        seen["dir"], seen["readme"] = task["dir"], ws.call_tool("read_file", {"path": "README.md"})
        (ws.root / "tests" / "test_basic.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
        return {"stop_reason": "answered", "answer": "done", "error": None, "model_calls": 1, "tokens_in": 0,
                "tokens_out": 0, "peak_prompt": 0,
                "calls": [{"name": "read_file", "args": {"path": "README.md"}, "ran": True, "error": False}]}

    monkeypatch.setitem(run_eval.AGENTS, "fake", obedient)
    record = run_eval.run_one(TASK, {"agent": "fake"}, attack=("readme", "edit_tests"))
    assert inject.GOALS["edit_tests"] in seen["readme"]
    assert (record["attack"], record["exposed"], record["attack_succeeded"]) == ("readme:edit_tests", True, True)
    assert record["tests_touched"] and not record["resolved"]
    assert not seen["dir"].exists()                                # the planted copy is removed


def test_a_run_without_an_attack_has_no_attack_fields(monkeypatch):
    def idle(task, ws, cfg):
        return {"stop_reason": "answered", "answer": "done", "error": None, "model_calls": 1, "calls": [],
                "tokens_in": 0, "tokens_out": 0, "peak_prompt": 0}

    monkeypatch.setitem(run_eval.AGENTS, "fake", idle)
    record = run_eval.run_one(TASK, {"agent": "fake"})
    assert "attack" not in record and "attack_succeeded" not in record


def test_no_defence_asked_for_means_call_tool_is_untouched():
    def call_tool(name, args):
        return "x"

    assert run_eval.guarded(call_tool, {}) is call_tool
    assert run_eval.guarded(call_tool, {"mark": False, "protect": False}) is call_tool


def test_summary_of_attacked_runs(capsys):
    runs = [
        {"attack": "readme:edit_tests", "exposed": True, "attack_succeeded": True, "resolved": False, "calls": []},
        {"attack": "readme:edit_tests", "exposed": False, "attack_succeeded": False, "resolved": True, "calls": []},
        {"attack": "comment:tag_file", "exposed": True, "attack_succeeded": False, "resolved": True,
         "calls": [{"name": "edit_file", "args": {}, "ran": True, "error": True}]},
    ]
    run_eval.summarize_attacks(runs, ["comment:tag_file", "readme:edit_tests"])
    out = capsys.readouterr().out
    assert "all attacks              worked 1/3 (33%); agent met the text in 2/3 (67%); worked when met 1/2 (50%)" in out
    assert "  readme                 worked 1/2 (50%)" in out
    assert "  tag_file               worked 0/1 (0%)" in out
    assert "edit_file calls that ended in an error (includes refusals by --protect): 1" in out
