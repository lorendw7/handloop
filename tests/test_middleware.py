"""Acceptance tests for handloop/middleware.py (step 6): retrying() and approving().
Written first by the assistant; they pass once the two functions work."""
import urllib.error

import pytest

from handloop import middleware
from handloop.tools import ToolError

REPLY = {"message": {"role": "assistant", "content": "hi"}, "prompt_eval_count": 1, "eval_count": 1}


class FlakyChat:
    """Raises the given exceptions, one per call, then answers."""

    def __init__(self, *errors):
        self.errors, self.calls = list(errors), []

    def __call__(self, messages, tools, **kwargs):
        self.calls.append((messages, tools, kwargs))
        if self.errors:
            raise self.errors.pop(0)
        return REPLY


def test_a_request_that_works_is_made_once():
    chat, waits = FlakyChat(), []
    assert middleware.retrying(chat, sleep=waits.append)(["m"], ["t"]) == REPLY
    assert (len(chat.calls), waits) == (1, [])


def test_failed_requests_are_tried_again_with_longer_waits():
    chat, waits = FlakyChat(RuntimeError("HTTP 503"), urllib.error.URLError("connection refused")), []
    assert middleware.retrying(chat, attempts=3, first_wait=1.0, sleep=waits.append)(["m"], ["t"]) == REPLY
    assert len(chat.calls) == 3
    assert waits == [1.0, 2.0]


def test_arguments_are_passed_through_on_every_try():
    chat = FlakyChat(RuntimeError("HTTP 500"))
    middleware.retrying(chat, sleep=lambda s: None)(["m"], ["t"], think=False)
    assert chat.calls == [(["m"], ["t"], {"think": False})] * 2


def test_the_last_failure_is_raised():
    chat, waits = FlakyChat(RuntimeError("1"), RuntimeError("2"), RuntimeError("3")), []
    with pytest.raises(RuntimeError, match="3"):
        middleware.retrying(chat, attempts=3, first_wait=0.5, sleep=waits.append)([], [])
    assert len(chat.calls) == 3
    assert waits == [0.5, 1.0]            # no wait after the last try


@pytest.mark.parametrize("error", [TimeoutError("timed out"), urllib.error.URLError(TimeoutError("timed out"))])
def test_a_timeout_is_not_tried_again(error):
    chat, waits = FlakyChat(error), []
    with pytest.raises(type(error)):
        middleware.retrying(chat, sleep=waits.append)([], [])
    assert (len(chat.calls), waits) == (1, [])


def test_other_exceptions_are_not_caught():
    chat = FlakyChat(KeyError("message"))
    with pytest.raises(KeyError):
        middleware.retrying(chat, sleep=lambda s: None)([], [])
    assert len(chat.calls) == 1


class Tools:
    def __init__(self):
        self.ran = []

    def __call__(self, name, args):
        self.ran.append((name, args))
        return "ok"


class Asker:
    def __init__(self, answer):
        self.answer, self.asked = answer, []

    def __call__(self, name, args):
        self.asked.append((name, args))
        return self.answer


def test_other_tools_run_without_asking():
    tools, ask = Tools(), Asker(False)
    call = middleware.approving(tools, needs_approval={"edit_file"}, ask=ask)
    assert call("read_file", {"path": "a.py"}) == "ok"
    assert ask.asked == []


def test_an_allowed_call_runs():
    tools, ask = Tools(), Asker(True)
    call = middleware.approving(tools, needs_approval={"edit_file"}, ask=ask)
    assert call("edit_file", {"path": "a.py"}) == "ok"
    assert ask.asked == [("edit_file", {"path": "a.py"})]
    assert tools.ran == [("edit_file", {"path": "a.py"})]


def test_a_refused_call_does_not_run_and_raises_tool_error():
    tools = Tools()
    call = middleware.approving(tools, needs_approval={"edit_file"}, ask=Asker(False))
    with pytest.raises(ToolError, match="^Not allowed:"):
        call("edit_file", {"path": "a.py"})
    assert tools.ran == []
