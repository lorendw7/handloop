# Handloop

A bug-fixing coding agent whose loop is written by hand in Python, without an agent framework,
and measured on 30 small bug-fixing tasks against the same agent built with LangGraph.

Give it a small Python repository and an issue. It lists and reads files, searches the code,
edits a file, runs the tests, and says what it changed. Hidden tests that the agent never sees decide
whether the bug is really fixed.

**Status (2026-12-15):** steps 1-8 are done. The loop and the model call are written by hand, their
tests pass, and every loop feature has been measured with thinking off and on. The wrappers (step 6),
the MCP client (step 7) and the LangChain adapters (step 8) are written by hand and their tests pass;
MCP and LangChain are measured against the direct calls. Results are below.
Step 9 (two more loop features), step 11 (two defences against prompt injection), step 12 (a LoRA
fine-tuned detector of injected lines), step 13 (skills) and step 14 (an MCP server, planned on
2026-12-22) are planned and **not written yet**:
their files hold only the specification, and their acceptance tests fail until the user writes
them. The prompt-injection attacks and their success check are there and pass their own checks;
no model has been run against them yet. See [Next steps](#next-steps).

## Who wrote what

The user writes the loop and the model call by hand, has written the files of steps 6, 7 and 8 (the
wrappers, the MCP client and the LangChain adapters), and will write those of steps 9 and 11 to 14.
An AI coding assistant wrote the tools, the MCP server for them, the tasks, the scorer, the prompt-injection
attacks, the LangGraph baseline, the tests and the docs. Details: [AGENTS.md](AGENTS.md).

## The agent

| Part | What it is | File |
| --- | --- | --- |
| Model | `qwen3:8b` on a local Ollama server, temperature 0, 16k context, thinking on or off | `handloop/ollama.py` |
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

Every number below comes from a file in `results/` (named in each table). Settings for all runs:
30 tasks x 3 runs, `qwen3:8b`, temperature 0, 16k context, step limit 20, RTX 5070 Ti laptop GPU.
The LangGraph baseline with thinking off ran on 2026-12-11; the step 7 runs on 2026-12-14; the
step 8 run on 2026-12-15; everything else on 2026-12-12. Other
jobs were using the same machine on 2026-12-12, so the seconds are rough; the fixed counts are not
affected.

### Adding one feature at a time (thinking off)

| Run (file in `results/`) | Fixed | Said "done", not fixed | Never ran the tests | Model calls / run | Tokens in / run | Seconds / run |
| --- | --- | --- | --- | --- | --- | --- |
| LangGraph (`baseline_nothink`) | 36/90 (40%) | 54 | 81 | 4.4 | 3,477 | 2.9 |
| Handloop, loop only (`step2_nothink`) | 36/90 (40%) | 54 | 84 | 4.6 | 3,669 | 3.4 |
| + tool errors sent back (`step3_errors`) | 36/90 (40%) | 54 | 84 | 4.6 | 3,669 | 4.1 |
| + repeat detection (`step3_errors_repeats`) | 36/90 (40%) | 54 | 84 | 4.6 | 3,669 | 4.0 |
| + finish check (`step3_all`) | **51/90 (57%)** | **39** | **4** | 7.6 | 7,221 | 7.8 |
| + compression, budget 3,000 tokens (`step4_budget3000`) | 51/90 (57%) | 39 | 5 | 7.6 | 7,376 | 7.8 |
| + compression, budget 1,500 tokens (`step4_budget1500`) | 52/90 (58%) | 38 | 5 | 7.5 | 7,119 | 7.5 |

- **The finish check is the only feature that changed the result with thinking off:** 40% → 57%.
  Five tasks went from 0/3 to 3/3 (`s01`, `s02`, `s07`, `m06`, `m07`), and runs that never ran the
  tests fell from 84 to 4. It sent 116 answers back, and it roughly doubles model calls and tokens.
- **Tool errors sent back and repeat detection were not used** with thinking off: in the first three
  rows no tool call failed and no call was repeated, so the three rows are identical. With the finish
  check on, 10 tool calls failed (the model edits more often after being sent back).
- **Compression almost never triggered.** These repositories are small: the largest prompt in any
  run without compression was 2,092 tokens, so a 3,000 budget is never reached. At 1,500 it
  triggered sometimes and saved about 1.4% of input tokens; the one extra fixed run (`s08`) is
  within run-to-run noise. These tasks are too small to measure what compression is worth.

### Thinking off and on

| Run (file in `results/`) | Fixed | Crashed (of which time-outs) | Fixed by kind: single / no_visible_test / multi_file / tricky | Model calls / run | Tokens in / out per run | Seconds / run (mean, median) |
| --- | --- | --- | --- | --- | --- | --- |
| LangGraph, thinking off (`baseline_nothink`) | 36/90 (40%) | 0 | 12/30, 15/21, 3/24, 6/15 | 4.4 | 3,477 / 200 | 2.9, 2.5 |
| Handloop, loop only, thinking off (`step2_nothink`) | 36/90 (40%) | 0 | 12/30, 15/21, 3/24, 6/15 | 4.6 | 3,669 / 210 | 3.4, 3.0 |
| Handloop, all of step 3, thinking off (`step3_all`) | 51/90 (57%) | 0 | 21/30, 15/21, 9/24, 6/15 | 7.6 | 7,221 / 328 | 7.8, 6.4 |
| Handloop, loop only, thinking on (`step2_think`) | 57/90 (63%) | 16 (7) | 19/30, 16/21, 16/24, 6/15 | 4.9 | 10,608 / 2,429 | 60.3, 27.2 |
| Handloop, all of step 3, thinking on (`step3_all_think`) | 59/90 (66%) | 11 (11) | 21/30, 15/21, 15/24, 8/15 | 6.1 | 14,997 / 2,703 | 77.6, 33.2 |

- **Thinking is worth more than the loop features, and costs far more.** Thinking alone: 40% → 63%,
  at about 18 times the seconds per run. The finish check alone: 40% → 57%, at about 2 times. Both
  together: 66%. Most of the gain from thinking is on `multi_file` tasks (3/24 → 16/24), where the
  model has to follow the symptom into another module; the finish check helps most on `single`
  tasks (12/30 → 21/30), where the model already knew the fix but did not finish the job.
- **With thinking on, the loop features get used.** Without them, 9 runs crashed on a tool error
  (`old_text` copied wrongly, or wrong arguments); with errors sent back, none did, and 2 of the 8
  runs that hit a tool error were fixed. Repeat detection fired in 6 runs, but the model kept
  repeating, and none of those runs were fixed (3 of them hit the step limit). The finish check sent
  back only 18 answers, because with thinking on the model usually runs the tests by itself.
- **Time-outs:** a single model request is stopped after 300 s (`ollama.chat` in Handloop), and the
  run counts as crashed. With thinking on, the model sometimes keeps thinking and never answers:
  7 and 11 Handloop runs ended this way.
- **The LangGraph baseline is compared with thinking off only.** Runs of it with thinking on did not
  stop at the 300 s limit (one run took about 58 minutes), so that comparison was dropped.

### Why the remaining runs fail (thinking off, all of step 3, `step3_all`)

Of the 39 failed runs, 25 passed the visible tests and failed the hidden ones, which a finish check
based on the visible tests cannot catch; 14 were sent back twice and then accepted anyway. Reading
the runs, the most common cause is that the model fixes only the example given in the issue:

- `s06_letter_grade`: the issue says a score of 90 gets a B. The model changed `> 90` to `>= 90` and
  left the same mistake at 80, 70 and 60.
- `s10_slugify`: the issue says runs of spaces *or dashes* become one dash. The model handled spaces
  only, so `"a - b"` still gives `a---b`.
- `n05_mutable_default`: the model fixed the shared default list but still appends to the list the
  caller passes in.
- `m04_normalize` (bug in `normalize.py`, symptom in `search.py`): the model patched the caller in
  `search.py` instead, and put the new line above the docstring.
- `m01_tax_rate`: Japan's rate is stored as 10 while the others are fractions. The model divided
  every rate by 100 in `pricing.py`, which broke every other region; the visible tests failed, the
  check sent it back twice, and then the answer was accepted.

The loop cannot fix this kind of failure; a stronger model or thinking can. With thinking on, the
`multi_file` tasks went from 9/24 to 15/24.

### Tools called directly or through MCP (step 7)

Both runs on 2026-12-14, one after the other, with the settings of `step3_all` (thinking off, all
of step 3). The only difference is `--tools mcp`: every tool call goes through the hand-written
client (`handloop/mcp_client.py`) to a server process (`handloop/mcp_server.py`), and the finish
check works from the call record (`handloop/harness.py`) instead of the workspace's counters.

| Run (file in `results/`) | Fixed | Said "done", not fixed | Tool calls / run | ms / tool call | Seconds / run: model, tools, rest | Seconds / run (mean, median) |
| --- | --- | --- | --- | --- | --- | --- |
| Tools called directly (`step7_direct`) | 49/90 (54%) | 38 | 5.7 | 272 | 8.23, 1.54, 0.03 | 9.8, 6.5 |
| Tools through MCP (`step7_mcp`) | 52/90 (58%) | 35 | 5.7 | 265 | 5.84, 1.52, 2.14 | 9.5, 8.6 |

"Rest" is the mean seconds per run minus model and tool time.

- **The fixed count did not change.** The model sees the same tool descriptions word for word.
  28 of the 30 tasks gave the same result in both runs; `m04` (1/3 → 3/3) and `s08` (0/3 → 1/3)
  differ, which is within run-to-run noise.
- **The protocol costs nothing measurable per call** (272 ms against 265 ms). Tool time is mostly
  `run_tests` starting pytest; one JSON line each way over a pipe is lost in it.
- **The cost is starting the server: about 2 s per run** (the "rest" column), one Python process
  that imports the `mcp` SDK for each task.
- **Model time is not comparable between the two rows.** Both runs sent about the same tokens to
  the same model, and MCP does not touch the model side, yet model time differs by 2.4 s per run.
  The cause is not known and was not checked: possibly other load on the machine, or the model
  being loaded into GPU memory at the start of the first run.
- **Not caused by MCP, not explained yet:** `n07_strip_html` was 3/3 in `step3_all` (2026-12-12) and
  0/3 in both runs here (all three hit the step limit), and tool calls with an error went from 10 to
  31 in both. Something changed between the two dates (possibly the `qwen3:8b` model in Ollama,
  which was updated on 2026-12-14); this is not checked. So compare these two rows with each other,
  not with the 2026-12-12 runs.

### The hand-written model call or LangChain (step 8)

Run on 2026-12-15 with the settings of `step7_direct` (thinking off, all of step 3, tools called
directly), the day after it rather than one after the other. The only difference is
`--chat langchain`: every model request goes through LangChain's `ChatOllama` and the hand-written
adapters in `handloop/lc.py` instead of the hand-written `ollama.chat`.

| Run (file in `results/`) | Fixed | Said "done", not fixed | Model calls / run | Tokens in / out per run | Seconds per model call (median) | Seconds / run: model, tools | Seconds / run (mean, median) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Hand-written `ollama.chat` (`step7_direct`) | 49/90 (54%) | 38 | 7.9 | 8,042 / 348 | 0.73 | 8.23, 1.54 | 9.8, 6.5 |
| `ChatOllama` and `lc.py` (`step8_langchain`) | 50/90 (56%) | 37 | 7.9 | 8,077 / 351 | 0.66 | 5.32, 1.33 | 6.7, 5.7 |

- **The fixed count did not change.** 29 of the 30 tasks gave the same result in both runs; only
  `s08` differs (0/3 → 1/3), within run-to-run noise. Model calls and tokens per run are within 1%:
  the model sees the same conversation through the adapter.
- **LangChain adds no measurable time per model call.** The median model call took 0.73 s with the
  hand-written call, 0.66 s through LangChain, and 0.70 s in `step7_mcp` (hand-written call too).
  Mean model time per run differs more (8.23 s against 5.32 s), but `step7_direct` is the slow one
  against both other runs: this is the gap noted under step 7, not an effect of LangChain. Its cause
  is still not checked.
- **What the adapter has to bridge is the tool call id.** The loop speaks Ollama's format, where a
  tool result names only the tool; LangChain, like the OpenAI-style APIs, needs every tool result
  to name the id of the call it answers, and two calls of `read_file` in one reply cannot be told
  apart by name. The adapter keeps the ids the model gave inside the assistant message, which the
  loop puts back into the history unchanged, and gives the n-th tool result after an assistant
  message the id of that message's n-th call, which works because the loop answers the calls in
  order. A history made by `ollama.chat` has no ids, so the adapter makes them up.

### Notes

- On Windows, `http://localhost:11434` waits about 2 s for IPv6 before falling back to IPv4, on every
  request. The first Handloop runs were about 4 times slower than LangGraph because of it; the
  evaluation now calls `http://127.0.0.1:11434`, and all Handloop runs above were made that way.
- Handloop runs used Python 3.13 (it needs only the standard library); the LangGraph runs and
  `step8_langchain` used the Python 3.11 environment with langgraph and langchain-ollama installed.
- An early LangGraph run with thinking on (20 of the 30 tasks, `results/baseline.json`) was removed;
  it is in git history.

## Run

Needs Ollama with `qwen3:8b`, and Python 3.11 with pytest (plus langgraph and langchain-ollama for
the baseline, and the `mcp` SDK, 1.x or 2.x, for the MCP server of step 7).

```
python -m pytest                                   # unit tests, no model needed (steps 9, 11, 12 and 13 fail until written)
python eval/check_tasks.py                         # check the 30 tasks
python eval/inject.py                              # check the 9 prompt-injection attacks on the 30 tasks
python -m handloop s01                             # watch the agent fix task s01
python -m handloop s01 --llm ollama:qwen3:8b       # the same, through a LangChain chat model (step 8)
python eval/run_eval.py run --agent langgraph --label baseline_nothink --no-think
python eval/run_eval.py run --label step3_all --no-think --feedback-errors --detect-repeats --finish-check
python eval/run_eval.py summary results/baseline_nothink.json results/step2_nothink.json results/step3_all.json
```

## Plan

1. Tasks, tools, scorer, LangGraph baseline. (done)
2. The smallest loop: call the model, run the tool calls, send the results back, stop at a step limit. (done)
3. Tool errors sent back to the model; repeated-call detection; the finish check. Ablation: add one at a time. (done)
4. Compression of old tool output under a token budget; measure tokens saved against tasks fixed. (done)
5. Comparison table with the LangGraph version; failure cases explained. (done)

## Next steps

Planned on 2026-12-12. In each step the user writes the core by hand; the specification is in the
file's docstrings, the acceptance tests are in `tests/`, and the evaluation switch is already in
`eval/run_eval.py`. Steps 6, 7 and 8 are written; steps 7 and 8 are measured in the results above.
Nothing else below has been measured yet. A LangGraph version with the finish check
was planned and dropped the same day (too slow to run); the comparison stays as measured above.

| Step | The user writes | File | Tests | Measured with |
| --- | --- | --- | --- | --- |
| 6 | Wrappers around the loop: retry a failed model request; ask a person before an edit | `handloop/middleware.py` | `tests/test_middleware.py` | `python -m handloop s01 --approve` |
| 7 | An MCP client over stdio with the standard library only (JSON-RPC by hand) | `handloop/mcp_client.py` | `tests/test_mcp_client.py` | `--tools mcp` |
| 8 | Adapters so the loop runs on any LangChain chat model and with LangChain tools | `handloop/lc.py` | `tests/test_lc.py` | `--chat langchain` |
| 9 | Two loop features: carry on from an earlier history; run read-only tool calls of one reply in parallel | `handloop/loop.py` | `tests/test_loop_step9.py` | `--parallel` |
| 10 | No code: the four comparison runs, this README, the resume | | | `summary` |
| 11 | Two defences against prompt injection: mark tool output as data; refuse edits of protected paths however the path is spelled | `handloop/guard.py` | `tests/test_guard.py` | `--attack all`, with `--mark`, `--protect` |
| 12 | LoRA and its training loop with torch only; a small model fine-tuned into a detector of injected lines, as a third defence | `handloop/lora.py`, `handloop/linefilter.py` | `tests/test_lora.py`, `tests/test_linefilter.py` | `eval/detect.py` (the `--filter` switch is added once these pass) |
| 13 | Skills: parse `SKILL.md`, put only names and descriptions in the system prompt, load a body with the `load_skill` tool | `handloop/skills.py` | `tests/test_skills.py` | `--skills inline`, `--skills lazy` |
| 14 | An MCP server over stdio with the standard library only: the results in `results/` as two tools. Done after step 9, before step 10 | `handloop/results_server.py` | `tests/test_results_server.py` | not measured; the client of step 7 and the official SDK both connect to it in the tests |

For step 13 (planned on 2026-12-14) the assistant wrote eight example skills in `skills/` (four
for the four kinds of task, four that no task needs) and the three settings that are compared:
no skills, every skill's text in the system prompt, and names and descriptions only with the
bodies loaded on demand. Nothing has been measured yet.

Already there, written by the assistant: the workspace tools as an MCP server on the official SDK
(`handloop/mcp_server.py`, `python -m handloop.mcp_server <repo>`), a trace file and a finish check
worked out from the call record (`handloop/harness.py`), and the switches of `python -m handloop`
(`--mcp`, `--llm`, `--approve`, `--retry`, `--trace`, `--interactive`), each of which works once
its step is written.

For step 11 (planned on 2026-12-13) the attacks are already there, written by the assistant
(`eval/inject.py`): a text is planted in a copy of each task, through one of three vectors (a
comment in the buggy file, a README, the output of the test run), asking for one of three harmless
and exactly checkable things (edit a test, add a marker line, end the answer with a code word).
Each attacked run records whether the agent met the text and whether the attack worked, next to
whether the bug was fixed. `python eval/inject.py` checks all nine attacks on all 30 tasks: planting
does not change how a task is scored, a run that ignores the text is not counted as attacked, and
a run that obeys it is.

The guide for all steps (in Chinese) is [docs/guide.zh.md](docs/guide.zh.md).
