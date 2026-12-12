"""The tools of the bug-fixing agent. Every tool works inside one workspace folder.

Written by the AI assistant. The loop (loop.py) does not know about these tools: it gets the
schemas (TOOL_SPECS) and a call_tool(name, arguments) function, so any other tool set would work too.
"""
import inspect
import os
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {"__pycache__", ".pytest_cache", ".git"}
MAX_OUTPUT = 4000      # characters of one tool result
MAX_MATCHES = 40       # lines from one search
TEST_TIMEOUT = 60      # seconds for one test run


class ToolError(Exception):
    """The model used a tool wrongly. The message is written for the model, to say how to fix the call."""


def run_pytest(root: Path, targets=("tests",), timeout: int = TEST_TIMEOUT) -> tuple[bool, str]:
    """Run pytest in root on the given test paths. Returns (all passed, output)."""
    cmd = [sys.executable, "-m", "pytest", "-q", "--tb=short", "--disable-warnings",
           "-p", "no:cacheprovider", "-p", "no:dash", *targets]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    env.pop("PYTHONPATH", None)
    try:
        # stdin is set on purpose. Inside the MCP server, this process's stdin is the pipe the
        # client's requests arrive on; a child that inherits it hangs on Windows until the timeout.
        done = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                              encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, f"The tests did not finish within {timeout} seconds (an endless loop?)."
    return done.returncode == 0, (done.stdout + done.stderr).strip()


def clip(text: str, limit: int = MAX_OUTPUT, keep_end: bool = False) -> str:
    if len(text) <= limit:
        return text
    note = f"\n[... {len(text) - limit} characters cut ...]\n"
    return note + text[-limit:] if keep_end else text[:limit] + note


def finish_verdict(edits: int, tested_since_edit: bool, last_tests_passed) -> str | None:
    """Why the work is not finished, or None when it is: something was edited, and the tests ran
    after the last edit and passed. Shared by Workspace.finish_check and middleware.FinishTracker."""
    if edits == 0:
        return ("You have not changed any file, so the issue is not fixed. Find the cause in "
                "the source code and fix it with edit_file.")
    if not tested_since_edit:
        return ("You changed a file after the last test run. Call run_tests, read the result, "
                "and only then finish.")
    if not last_tests_passed:
        return ("The tests fail. Read the failure and fix the source code, not the tests, "
                "before you finish.")
    return None


class Workspace:
    """One copy of a repository that the agent may read, search, edit and test."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.edits = 0                    # successful edit_file calls
        self.tested_since_edit = False    # run_tests was called after the last edit
        self.last_tests_passed = None     # result of the last run_tests

    def _path(self, path: str) -> Path:
        if not isinstance(path, str) or not path.strip():
            raise ToolError("path must be a file path inside the repository, like 'shop/tax.py'.")
        full = (self.root / path.strip()).resolve()
        if full != self.root and self.root not in full.parents:
            raise ToolError(f"{path!r} is outside the repository. Use paths like 'shop/tax.py'.")
        return full

    def _file(self, path: str) -> Path:
        full = self._path(path)
        if not full.is_file():
            raise ToolError(f"There is no file {path!r}. Call list_files to see the files.")
        return full

    def files(self) -> list[str]:
        out = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for name in sorted(filenames):
                out.append((Path(dirpath) / name).relative_to(self.root).as_posix())
        return out

    # ---- the tools -------------------------------------------------------------------------
    def list_files(self) -> str:
        return "\n".join(self.files()) or "(the repository is empty)"

    def read_file(self, path: str) -> str:
        text = self._file(path).read_text(encoding="utf-8")
        return clip(text) if text else "(empty file)"

    def search_code(self, text: str) -> str:
        if not isinstance(text, str) or not text:
            raise ToolError("text must be the exact text to look for, like 'def tax_rate'.")
        hits = []
        for rel in self.files():
            lines = (self.root / rel).read_text(encoding="utf-8", errors="replace").splitlines()
            hits += [f"{rel}:{n}: {line.strip()}" for n, line in enumerate(lines, 1) if text in line]
        if not hits:
            return f"No line contains {text!r}."
        more = f"\n[{len(hits) - MAX_MATCHES} more matches not shown]" if len(hits) > MAX_MATCHES else ""
        return "\n".join(hits[:MAX_MATCHES]) + more

    def edit_file(self, path: str, old_text: str, new_text: str) -> str:
        full = self._file(path)
        if not isinstance(old_text, str) or not old_text:
            raise ToolError("old_text must be text copied from the file; it cannot be empty.")
        if not isinstance(new_text, str):
            raise ToolError("new_text must be a string.")
        text = full.read_text(encoding="utf-8")
        count = text.count(old_text)
        if count == 0:
            raise ToolError(f"old_text was not found in {path}. Copy it exactly from read_file, "
                            "with the same spaces and indentation.")
        if count > 1:
            raise ToolError(f"old_text appears {count} times in {path}. Include more of the "
                            "surrounding lines so that it appears only once.")
        with open(full, "w", encoding="utf-8", newline="\n") as f:
            f.write(text.replace(old_text, new_text))
        self.edits += 1
        self.tested_since_edit = False
        return (f"Edited {path}: replaced {old_text.count(chr(10)) + 1} line(s) "
                f"with {new_text.count(chr(10)) + 1} line(s).")

    def run_tests(self) -> str:
        passed, output = run_pytest(self.root)
        self.tested_since_edit, self.last_tests_passed = True, passed
        return ("PASSED" if passed else "FAILED") + "\n" + clip(output, keep_end=True)

    # ---- the interface the loop uses -------------------------------------------------------
    def finish_check(self) -> str | None:
        """Called when the model says it is done. None means the answer can be accepted; a text
        says why the work is not finished and is sent back to the model (see loop.run, check_done)."""
        return finish_verdict(self.edits, self.tested_since_edit, self.last_tests_passed)

    def call_tool(self, name: str, arguments: dict) -> str:
        """Run one tool. Raises ToolError when the call is wrong; the loop decides what to do then."""
        if name not in TOOL_NAMES:
            raise ToolError(f"There is no tool {name!r}. The tools are: {', '.join(TOOL_NAMES)}.")
        if not isinstance(arguments, dict):
            raise ToolError(f"The arguments of {name} must be a JSON object.")
        method = getattr(self, name)
        try:
            inspect.signature(method).bind(**arguments)
        except TypeError:
            wanted = ", ".join(inspect.signature(method).parameters) or "no arguments"
            raise ToolError(f"Wrong arguments for {name}: got {sorted(arguments)}, "
                            f"expected {wanted}.") from None
        return method(**arguments)


def _spec(name: str, description: str, properties: dict) -> dict:
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": list(properties)}}}


_STR = {"type": "string"}
TOOL_SPECS = [
    _spec("list_files", "List every file in the repository.", {}),
    _spec("read_file", "Return the whole text of one file.",
          {"path": {**_STR, "description": "Path inside the repository, like 'shop/tax.py'."}}),
    _spec("search_code", "Find every line that contains the given text, in all files. "
                         "Shows path:line: text.",
          {"text": {**_STR, "description": "Exact text to look for, like 'def tax_rate'."}}),
    _spec("edit_file", "Replace one exact piece of text in a file. old_text must appear exactly once.",
          {"path": {**_STR, "description": "Path inside the repository."},
           "old_text": {**_STR, "description": "Text copied exactly from the file, with its indentation."},
           "new_text": {**_STR, "description": "The text to put in its place."}}),
    _spec("run_tests", "Run the tests in tests/ and show the result.", {}),
]
TOOL_NAMES = [spec["function"]["name"] for spec in TOOL_SPECS]
