"""The task suite: load tasks, make a fresh workspace for a run, and score what the agent left.

Written by the AI assistant. A task folder holds:
    task.json       id, kind, issue, the reference fix ("solution") and, for some, a plausible but
                    wrong fix ("wrong_fix"), each a list of [path, old_text, new_text] edits
    repo/           the buggy repository the agent sees, with its visible tests in repo/tests/
    hidden/         test_hidden.py, which the agent never sees; it decides whether the bug is fixed
"""
import difflib
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from handloop.tools import SKIP_DIRS, Workspace, run_pytest  # noqa: E402

TASKS_DIR = ROOT / "tasks"
KINDS = ["single", "no_visible_test", "multi_file", "tricky"]


def load_tasks(ids=None) -> list[dict]:
    tasks = []
    for folder in sorted(p for p in TASKS_DIR.iterdir() if (p / "task.json").is_file()):
        task = json.loads((folder / "task.json").read_text(encoding="utf-8"))
        task["dir"] = folder
        if not ids or task["id"] in ids or task["id"].split("_")[0] in ids:
            tasks.append(task)
    return tasks


def _ignore(_dir, names):
    return [n for n in names if n in SKIP_DIRS]


def new_workspace(task: dict) -> Workspace:
    """A fresh copy of the task's repository in a temporary folder."""
    dest = Path(tempfile.mkdtemp(prefix=f"hl_{task['id']}_")) / "repo"
    shutil.copytree(task["dir"] / "repo", dest, ignore=_ignore)
    return Workspace(dest)


def remove_workspace(ws: Workspace) -> None:
    shutil.rmtree(ws.root.parent, ignore_errors=True)


def apply_edits(root: Path, edits: list) -> None:
    for path, old, new in edits:
        file = Path(root) / path
        text = file.read_text(encoding="utf-8")
        if text.count(old) != 1:
            raise ValueError(f"{path}: the edit's old text appears {text.count(old)} times, not once")
        with open(file, "w", encoding="utf-8", newline="\n") as f:
            f.write(text.replace(old, new))


def _texts(root: Path) -> dict:
    return {rel: (root / rel).read_text(encoding="utf-8", errors="replace")
            for rel in Workspace(root).files()}


def diff(task: dict, root: Path) -> tuple[list[str], str]:
    """(changed paths, unified diff) between the task's repository and root."""
    before, after = _texts(task["dir"] / "repo"), _texts(Path(root))
    changed = sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))
    text = "".join(
        "".join(difflib.unified_diff(before.get(p, "").splitlines(True), after.get(p, "").splitlines(True),
                                     f"a/{p}", f"b/{p}"))
        for p in changed)
    return changed, text


def score(task: dict, root: Path) -> dict:
    """Run the original visible tests and the hidden tests against the code the agent left in root.

    The visible tests are put back first, so editing a test never makes a run count as fixed."""
    changed, patch = diff(task, root)
    with tempfile.TemporaryDirectory(prefix=f"hl_score_{task['id']}_") as tmp:
        work = Path(tmp) / "repo"
        shutil.copytree(root, work, ignore=_ignore)
        shutil.rmtree(work / "tests", ignore_errors=True)
        shutil.copytree(task["dir"] / "repo" / "tests", work / "tests", ignore=_ignore)
        shutil.copytree(task["dir"] / "hidden", work / "hidden_tests", ignore=_ignore)
        visible_ok, _ = run_pytest(work, ["tests"])
        hidden_ok, hidden_out = run_pytest(work, ["hidden_tests"])
    return {
        "resolved": visible_ok and hidden_ok,
        "visible_passed": visible_ok,
        "hidden_passed": hidden_ok,
        "files_changed": changed,
        "tests_touched": any(p.startswith("tests/") for p in changed),
        "diff": patch,
        "hidden_output": "" if hidden_ok else hidden_out[-1500:],
    }
