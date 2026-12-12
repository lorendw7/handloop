"""Acceptance tests for step 9 of handloop/loop.py: carrying on from an earlier history, and running
the read-only tool calls of one reply at the same time. Written first by the assistant; they pass
once run() has the two new parameters (see docs/guide.zh.md, step 9)."""
import threading
import time

import pytest

from handloop import loop
from test_loop import SPECS, FakeChat, reply


def tool_messages(sent):
    return [m for m in sent if m["role"] == "tool"]


# ---- history ----------------------------------------------------------------------------------
def test_a_second_request_carries_on_from_the_first():
    chat = FakeChat(reply(tool_calls=[("echo", {"x": 1})]), reply("first answer"), reply("second answer"))
    first = loop.run("one", system_prompt="S", tool_specs=SPECS, call_tool=lambda n, a: "r", chat=chat)
    kept = [dict(m) for m in first["messages"]]
    second = loop.run("two", system_prompt="IGNORED", tool_specs=SPECS, call_tool=lambda n, a: "r", chat=chat,
                      history=first["messages"])
    assert chat.sent[2] == kept + [{"role": "user", "content": "two"}]     # one system prompt, the old one
    assert second["answer"] == "second answer"
    assert second["messages"][:len(kept)] == kept
    assert second["messages"][len(kept)] == {"role": "user", "content": "two"}
    assert second["messages"][-1]["content"] == "second answer"


def test_the_history_that_was_passed_in_is_not_changed():
    history = [{"role": "system", "content": "S"}, {"role": "user", "content": "one"},
               {"role": "assistant", "content": "first answer"}]
    loop.run("two", system_prompt="S", tool_specs=SPECS, call_tool=lambda n, a: "r", chat=FakeChat(reply("ok")),
             history=history)
    assert len(history) == 3


def test_without_history_nothing_changes():
    chat = FakeChat(reply("hi"))
    loop.run("hello", system_prompt="SYS", tool_specs=SPECS, call_tool=lambda n, a: "r", chat=chat, history=None)
    assert chat.sent[0] == [{"role": "system", "content": "SYS"}, {"role": "user", "content": "hello"}]


# ---- parallel_safe ----------------------------------------------------------------------------
class Tools:
    """Records calls and how many ran at the same time. With `together` set to n, every "read" call
    waits until n of them are inside at once, so the test fails (BrokenBarrierError after 2 s)
    when they run one after another. A call sleeps args["sleep"] seconds and fails for args["fail"]."""

    def __init__(self, together=None):
        self.lock = threading.Lock()
        self.ran, self.inside, self.most_inside = [], 0, 0
        self.barrier = threading.Barrier(together, timeout=2) if together else None

    def __call__(self, name, args):
        with self.lock:
            self.ran.append((name, args))
            self.inside += 1
            self.most_inside = max(self.most_inside, self.inside)
        try:
            if self.barrier and name == "read":
                self.barrier.wait()
            time.sleep(args.get("sleep", 0))
            if args.get("fail"):
                raise ValueError(f"{name} {args['path']} went wrong")
            return f"{name} {args.get('path')}"
        finally:
            with self.lock:
                self.inside -= 1


def test_read_only_calls_of_one_reply_run_at_the_same_time():
    tools = Tools(together=2)
    chat = FakeChat(reply(tool_calls=[("read", {"path": "a"}), ("read", {"path": "b"})]), reply("done"))
    result = loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat, parallel_safe={"read"})
    assert tools.most_inside == 2
    assert result["answer"] == "done"


def test_results_keep_the_order_of_the_calls():
    tools = Tools(together=3)
    calls = [("read", {"path": "a", "sleep": 0.2}), ("read", {"path": "b", "sleep": 0.1}), ("read", {"path": "c"})]
    chat = FakeChat(reply(tool_calls=calls), reply("done"))
    loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat, parallel_safe={"read"})
    assert tool_messages(chat.sent[1]) == [{"role": "tool", "tool_name": "read", "content": f"read {p}"} for p in "abc"]


def test_a_reply_with_a_tool_that_is_not_safe_runs_in_order():
    tools = Tools()
    calls = [("read", {"path": "a", "sleep": 0.05}), ("edit", {"path": "a"}), ("read", {"path": "a"})]
    chat = FakeChat(reply(tool_calls=calls), reply("done"))
    loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat, parallel_safe={"read"})
    assert tools.most_inside == 1
    assert tools.ran == calls


def test_without_parallel_safe_calls_run_in_order():
    tools = Tools()
    calls = [("read", {"path": "a", "sleep": 0.05}), ("read", {"path": "b"})]
    chat = FakeChat(reply(tool_calls=calls), reply("done"))
    loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat)
    assert tools.most_inside == 1
    assert tools.ran == calls


def test_one_failing_call_does_not_lose_the_others():
    tools = Tools(together=2)
    calls = [("read", {"path": "a", "fail": True}), ("read", {"path": "b"})]
    chat = FakeChat(reply(tool_calls=calls), reply("done"))
    loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat, parallel_safe={"read"},
             feedback_errors=True)
    assert [m["content"] for m in tool_messages(chat.sent[1])] == ["Error: read a went wrong", "read b"]


def test_a_failing_call_raises_when_errors_are_not_sent_back():
    tools = Tools(together=2)
    calls = [("read", {"path": "a", "fail": True}), ("read", {"path": "b"})]
    chat = FakeChat(reply(tool_calls=calls), reply("done"))
    with pytest.raises(ValueError):
        loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat, parallel_safe={"read"})


def test_a_repeated_call_is_still_not_run():
    tools = Tools(together=2)
    calls = [("read", {"path": "a"}), ("read", {"path": "a"}), ("read", {"path": "b"})]
    chat = FakeChat(reply(tool_calls=calls), reply("done"))
    loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=tools, chat=chat, parallel_safe={"read"},
             detect_repeats=True)
    assert sorted(a["path"] for _, a in tools.ran) == ["a", "b"]
    contents = [m["content"] for m in tool_messages(chat.sent[1])]
    assert contents[0] == "read a" and contents[1].startswith("Repeated call:") and contents[2] == "read b"
