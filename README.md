# Handloop

A bug-fixing coding agent whose loop is written by hand in Python, without an agent framework,
and measured on 30 small bug-fixing tasks against the same agent built with LangGraph.

Give it a small Python repository and an issue. It lists and reads files, searches the code,
edits a file, runs the tests, and says what it changed. Hidden tests that the agent never sees decide
whether the bug is really fixed.

**Status (2026-12-11):** the tools, the 30 tasks, the scorer and the LangGraph baseline are done.
The loop (`handloop/loop.py`) and the model call (`handloop/ollama.py`) are not written yet, so
there are no Handloop results yet.

## Who wrote what

The user writes the loop and the model call by hand. An AI coding assistant wrote the tools, the
tasks, the scorer, the LangGraph baseline, the tests and the docs. Details: [AGENTS.md](AGENTS.md).

## The agent

| Part | What it is | File |
| --- | --- | --- |
| Model | `qwen3:8b` on a local Ollama server, temperature 0, thinking on, 16k context | `handloop/ollama.py` |
| Loop | model call → run the tool calls → send the results back, until the model answers or hits the step limit | `handloop/loop.py` |
| Loop features (each can be turned off) | tool errors sent back to the model; repeated-call detection; a finish check that sends the model back to work when it says "done" without a passing test run after its last edit; dropping old tool output when the prompt is over a token budget | `handloop/loop.py` (the check itself: `finish_check` in `handloop/tools.py`) |
| Tools | `list_files`, `read_file`, `search_code`, `edit_file` (replace exact text once), `run_tests` | `handloop/tools.py` |
| Sandbox | each run works on a fresh copy of the repository in a temporary folder; paths outside it are refused; tests time out after 60 s | `handloop/tools.py`, `eval/bench.py` |

The LangGraph baseline (`eval/langgraph_agent.py`) uses the same tools, schemas, system prompt,
model and settings. Its loop is a `StateGraph` with a `ToolNode`, which sends tool errors back to the
model by default and has no repeat detection, finish check or compression.

## The evaluation

30 tasks in `tasks/`, each a tiny repository with a bug, an issue text, visible tests, hidden tests
and a reference fix. Four kinds:

| Kind | Tasks | What makes it hard |
| --- | --- | --- |
| `single` | 10 | nothing much: one file, and a visible test shows the bug |
| `no_visible_test` | 7 | the visible tests pass on the bug; only the issue text says what is wrong |
| `multi_file` | 8 | the symptom is in one module, the bug in another |
| `tricky` | 5 | the obvious fix passes the visible tests but breaks a case the hidden tests check |

A run counts as **fixed** when the original visible tests and the hidden tests all pass on the code
the agent left. The visible tests are restored before scoring, so editing a test cannot make a run
pass; it is reported as "edited the tests".

Before any agent is scored, `eval/check_tasks.py` checks every task: the untouched bug must not
score as fixed, the reference fix must, and two non-fixes must not (replacing the visible tests with
one that always passes, and, for `tricky` tasks, a plausible wrong fix). All 30 tasks pass.

A trial run on 2026-12-11 (3 tasks, a reference loop that is not part of this repository) found a
grading mistake: one hidden test of `m01_tax_rate` checked how the tax rates are stored instead of
the prices, and so failed a correct fix that stored them as percentages. It now checks behavior only.

## Results

Only the LangGraph baseline so far. 30 tasks x 3 runs, `qwen3:8b`, temperature 0, 16k context,
step limit 20, RTX 5070 Ti laptop GPU, 2026-12-11. Files: `results/baseline_nothink.json`,
`results/baseline.json`.

| | Thinking off | Thinking on |
| --- | --- | --- |
| Fixed | 36/90 (40%) | THINK_FIXED |
| Said "done" but not fixed | 54/90 (60%) | THINK_DONE_NOT_FIXED |
| Never ran the tests | 81/90 | THINK_NEVER_TESTED |
| Changed no file | 21/90 | THINK_NOFILE |
| Fixed by kind: single / no_visible_test / multi_file / tricky | 12/30, 15/21, 3/24, 6/15 | THINK_KINDS |
| Seconds per run (mean) | 2.9 | THINK_SECONDS |
| Tokens per run (in / out) | 3,477 / 200 | THINK_TOKENS |

What the failures with thinking off look like (54 runs): in 30 the agent edited a file and never
ran the tests afterwards; in 21 it changed no file at all and still said the bug was fixed; in 3 the
visible tests passed and the hidden tests did not. The system prompt tells the agent to run the
tests after a change, and it mostly does not. That is why the loop gets a finish check
(`check_done`): whether the work is done is checked by the program, not taken from the model.

## Run

Needs Ollama with `qwen3:8b`, and Python 3.11 with pytest (plus langgraph and langchain-ollama for
the baseline).

```
python -m pytest                                   # unit tests, no model needed
python eval/check_tasks.py                         # check the 30 tasks
python -m handloop s01                             # watch the agent fix task s01
python eval/run_eval.py run --agent langgraph --label baseline
python eval/run_eval.py run --label step3_all --no-think --feedback-errors --detect-repeats --finish-check
python eval/run_eval.py summary results/baseline_nothink.json results/step3_all.json
```

## Plan

1. Tasks, tools, scorer, LangGraph baseline. (done)
2. The smallest loop: call the model, run the tool calls, send the results back, stop at a step limit.
3. Tool errors sent back to the model; repeated-call detection; the finish check. Ablation: add one at a time.
4. Compression of old tool output under a token budget; measure tokens saved against tasks fixed.
5. Comparison table with the LangGraph version; failure cases explained.

The guide for steps 2-5 (in Chinese) is [docs/guide.zh.md](docs/guide.zh.md).
