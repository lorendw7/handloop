"""Acceptance tests for step 4 of handloop/loop.py: compressing old tool results when the
prompt gets too long. Written first by the assistant; they pass once compression works."""
from handloop import loop
from test_loop import SPECS, FakeChat, reply


def run_four_tools(prompt_tokens, budget):
    """Four replies that each call one tool, with the given prompt sizes, then an answer."""
    replies = [reply(tool_calls=[(f"t{i}", {"i": i})], prompt_tokens=p) for i, p in enumerate(prompt_tokens, 1)]
    chat = FakeChat(*replies, reply("done"))
    result = loop.run("go", system_prompt="S", tool_specs=SPECS, call_tool=lambda n, a: f"output of {n}",
                      chat=chat, context_budget=budget)
    return chat, result


def tool_contents(sent):
    return [m["content"] for m in sent if m["role"] == "tool"]


def test_old_results_removed_when_over_budget():
    chat, result = run_four_tools([100, 100, 100, 1000], budget=500)
    assert tool_contents(chat.sent[3]) == ["output of t1", "output of t2", "output of t3"]
    assert tool_contents(chat.sent[4]) == [
        "[earlier output of t1 removed to save space]",
        "[earlier output of t2 removed to save space]",
        "output of t3",
        "output of t4",
    ]
    assert result["answer"] == "done"


def test_everything_else_is_kept():
    chat, _ = run_four_tools([100, 100, 100, 1000], budget=500)
    before, after = chat.sent[3], chat.sent[4]
    assert after[:2] == before[:2]  # system prompt and request
    calls = [m for m in after if m["role"] == "assistant"]
    assert [m["tool_calls"][0]["function"]["name"] for m in calls] == ["t1", "t2", "t3", "t4"]
    assert len(after) == len(before) + 2


def test_nothing_removed_under_budget():
    chat, _ = run_four_tools([100, 100, 100, 400], budget=500)
    assert tool_contents(chat.sent[4]) == [f"output of t{i}" for i in range(1, 5)]


def test_nothing_removed_without_a_budget():
    chat, _ = run_four_tools([9999] * 4, budget=None)
    assert tool_contents(chat.sent[4]) == [f"output of t{i}" for i in range(1, 5)]


def test_removed_results_stay_removed():
    chat, _ = run_four_tools([100, 1000, 100, 100], budget=500)
    # Over budget after the 2nd reply: nothing to remove yet (only 2 results). Then under budget.
    assert tool_contents(chat.sent[4]) == [f"output of t{i}" for i in range(1, 5)]
    chat, _ = run_four_tools([100, 100, 1000, 100], budget=500)
    assert tool_contents(chat.sent[4])[0] == "[earlier output of t1 removed to save space]"
