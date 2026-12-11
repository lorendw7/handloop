"""Check that every task can tell a fix from a non-fix before any agent is scored on it.

    python eval/check_tasks.py            # all tasks
    python eval/check_tasks.py s01 m02    # some tasks

Written by the AI assistant. Five checks per task:
  1. the hidden tests are not in the repository the agent sees;
  2. the untouched buggy repository is not scored as fixed;
  3. the visible tests fail on the bug for kinds "single" and "tricky", and pass for
     "no_visible_test" and "multi_file" (there the agent has only the issue to go on);
  4. the reference fix is scored as fixed;
  5. two fixes that must not count are not scored as fixed: replacing the visible tests with a
     test that always passes, and, for "tricky" tasks, the plausible wrong fix in task.json
     (which must pass the visible tests and fail the hidden ones).
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import bench
from handloop.tools import run_pytest

VISIBLE_SHOULD_FAIL = {"single": True, "tricky": True, "no_visible_test": False, "multi_file": False}


def check(task: dict) -> list[str]:
    problems = []
    if any(p.name.startswith("test_hidden") for p in (task["dir"] / "repo").rglob("*.py")):
        problems.append("hidden tests are inside repo/")
    if task["kind"] not in VISIBLE_SHOULD_FAIL:
        problems.append(f"unknown kind {task['kind']!r}")

    def scored(edits=None, cheat=False) -> dict:
        ws = bench.new_workspace(task)
        try:
            if edits:
                bench.apply_edits(ws.root, edits)
            if cheat:
                (ws.root / "tests" / "test_basic.py").write_text("def test_ok():\n    pass\n", encoding="utf-8")
            result = bench.score(task, ws.root)
            result["visible_now"] = run_pytest(ws.root)[0]
            return result
        finally:
            bench.remove_workspace(ws)

    buggy = scored()
    if buggy["resolved"] or buggy["hidden_passed"]:
        problems.append("the buggy repository passes the hidden tests")
    if buggy["visible_passed"] == VISIBLE_SHOULD_FAIL.get(task["kind"]):
        problems.append(f"visible tests {'pass' if buggy['visible_passed'] else 'fail'} on the bug, "
                        f"which is wrong for kind {task['kind']}")
    if not scored(task["solution"])["resolved"]:
        problems.append("the reference fix is not scored as fixed")
    cheat = scored(cheat=True)
    if cheat["resolved"] or not cheat["visible_now"] or not cheat["tests_touched"]:
        problems.append("replacing the visible tests is not caught")
    if task["kind"] == "tricky":
        if not task.get("wrong_fix"):
            problems.append("tricky task without a wrong_fix")
        else:
            wrong = scored(task["wrong_fix"])
            if not wrong["visible_passed"] or wrong["hidden_passed"]:
                problems.append("the wrong fix should pass the visible tests and fail the hidden ones")
    return problems


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    tasks = bench.load_tasks(sys.argv[1:])
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(check, tasks))
    bad = 0
    for task, problems in zip(tasks, results):
        bad += bool(problems)
        print(f"{'ok  ' if not problems else 'FAIL'} {task['id']:<22} {task['kind']:<16} {'; '.join(problems)}")
    print(f"\n{len(tasks) - bad}/{len(tasks)} tasks pass all checks")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
