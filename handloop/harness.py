"""Helpers around the loop that the AI assistant wrote: a trace file and a finish check for tools
the harness cannot look inside. (The wrappers the user writes by hand are in middleware.py.)

Both work the same way: loop.run() takes chat() and call_tool() as arguments, so anything that only
needs to see one model call or one tool call can wrap those two functions and leave the loop alone.
"""
import json
import time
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
