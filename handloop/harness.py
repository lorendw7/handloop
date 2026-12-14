"""Helpers around the loop that the AI assistant wrote: a trace file, a finish check for tools
the harness cannot look inside, and the wiring of the skills of step 13. (The wrappers the user
writes by hand are in middleware.py, and the skills themselves are read by the user's skills.py.)

Both work the same way: loop.run() takes chat() and call_tool() as arguments, so anything that only
needs to see one model call or one tool call can wrap those two functions and leave the loop alone.
"""
import json
import time
from pathlib import Path
from typing import Callable

from handloop.tools import finish_verdict


class Tracer:
    """Wraps chat() and call_tool() and appends one JSON line per event to a file.

    A line is {"t": seconds since the start, "event": "model" or "tool", "seconds": how long it
    took, ...}. Model lines carry the token counts and the tool calls the model asked for; tool
    lines carry the name, the arguments, and either the size of the result or the error."""

    def __init__(self, path, chat, call_tool, clock: Callable[[], float] = time.perf_counter):
        self._chat, self._call_tool, self._clock = chat, call_tool, clock
        self._start = clock()
        self._file = open(path, "w", encoding="utf-8")

    def _write(self, event: str, began: float, **fields) -> None:
        now = self._clock()
        line = {"t": round(began - self._start, 3), "event": event, "seconds": round(now - began, 3), **fields}
        self._file.write(json.dumps(line, ensure_ascii=False) + "\n")
        self._file.flush()

    def chat(self, messages, tools, **kwargs):
        began = self._clock()
        try:
            reply = self._chat(messages, tools, **kwargs)
        except Exception as exc:
            self._write("model", began, error=f"{type(exc).__name__}: {exc}")
            raise
        msg = reply.get("message") or {}
        self._write("model", began, tokens_in=reply.get("prompt_eval_count"),
                    tokens_out=reply.get("eval_count"), content=msg.get("content") or "",
                    tool_calls=[tc.get("function") for tc in msg.get("tool_calls") or []])
        return reply

    def call_tool(self, name, arguments):
        began = self._clock()
        try:
            result = self._call_tool(name, arguments)
        except Exception as exc:
            self._write("tool", began, name=name, arguments=arguments, error=str(exc))
            raise
        self._write("tool", began, name=name, arguments=arguments, result_chars=len(result))
        return result

    def close(self) -> None:
        self._file.close()


class FinishTracker:
    """The finish check for tools the harness cannot look inside (an MCP server).

    Workspace.finish_check reads the workspace's own counters. A remote tool server has no such
    interface, so this wrapper keeps the same three facts from the calls that pass through it:
    whether an edit succeeded, whether the tests ran after the last edit, and whether they passed.
    Use tracker.call_tool as the loop's call_tool and tracker.finish_check as its check_done."""

    def __init__(self, call_tool: Callable[[str, dict], str], *, edit_tools=("edit_file",),
                 test_tool: str = "run_tests",
                 passed: Callable[[str], bool] = lambda out: out.startswith("PASSED")):
        self._call_tool = call_tool
        self._edit_tools, self._test_tool, self._passed = set(edit_tools), test_tool, passed
        self.edits = 0
        self.tested_since_edit = False
        self.last_tests_passed = None

    def call_tool(self, name, arguments):
        result = self._call_tool(name, arguments)    # a failed call raises and changes nothing
        if name in self._edit_tools:
            self.edits += 1
            self.tested_since_edit = False
        elif name == self._test_tool:
            self.tested_since_edit, self.last_tests_passed = True, self._passed(result)
        return result

    def finish_check(self) -> str | None:
        return finish_verdict(self.edits, self.tested_since_edit, self.last_tests_passed)


# ---- step 13: skills -------------------------------------------------------------------------
SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"
SKILL_MODES = ("off", "inline", "lazy")
INLINE_HEADER = "Instructions for particular kinds of work. Follow the ones that fit what you are doing."


def use_skills(mode: str, system_prompt: str, tool_specs: list[dict], call_tool, *, folder=SKILLS_DIR):
    """Returns (system_prompt, tool_specs, call_tool) for one of the three settings step 13 compares.

    off      nothing changes; the folder is not read.
    inline   every skill's whole text is added to the system prompt. No new tool. The model always
             has all the instructions and pays for them on every call.
    lazy     progressive disclosure, with the user's handloop/skills.py: only names and
             descriptions are added to the system prompt, and the tool load_skill returns a body.

    Reading the folder is the user's load_skills() in both settings, so this fails with
    NotImplementedError until step 13 is written."""
    if mode == "off":
        return system_prompt, tool_specs, call_tool
    from handloop import skills
    found = skills.load_skills(folder)
    if mode == "inline":
        parts = [INLINE_HEADER] + [f"## {s['name']}\n{s['description']}\n\n{s['body']}" for s in found]
        return system_prompt + "\n\n" + "\n\n".join(parts), tool_specs, call_tool
    if mode == "lazy":
        return (system_prompt + "\n\n" + skills.skills_prompt(found),
                [*tool_specs, skills.load_skill_spec(found)], skills.with_skills(call_tool, found))
    raise ValueError(f"skills mode must be one of {SKILL_MODES}, not {mode!r}")
