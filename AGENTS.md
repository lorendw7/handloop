# Who writes what

Handloop exists to show that the user can build an agent loop by hand. Keep the split below true,
because the user will be asked in interviews which parts they wrote.

| Who | Files |
| --- | --- |
| **User, by hand** (steps 2-4, done) | `handloop/ollama.py` (`chat`) and `handloop/loop.py` (`run`): the loop, the step limit, sending tool errors back to the model, repeated-call detection, the finish check hook (`check_done`), and context compression |
| **User, by hand** (steps 6-8, done 2026-12-14 and 2026-12-15) | `handloop/middleware.py` (`retrying`, `approving`), `handloop/mcp_client.py` (an MCP client with the standard library only), `handloop/lc.py` (the LangChain adapters) |
| **User, by hand** (step 9, added 2026-12-12, not written yet) | two new parameters of `run` in `handloop/loop.py` (`history`, `parallel_safe`) |
| **User, by hand** (step 11, added 2026-12-13, not written yet) | `handloop/guard.py` (`marking`, `protecting`): two defences against prompt injection, as wrappers around `call_tool` |
| **User, by hand** (step 12, added 2026-12-14, not written yet) | `handloop/lora.py` (`LoRALinear`, `add_lora`, `lora_state`, `train`: LoRA and the training loop, torch only, no peft) and `handloop/linefilter.py` (`filtering`): a small model fine-tuned into a detector of injected instructions, as a third defence |
| AI assistant (step 12) | `eval/detect_data.py` (the labelled lines and their splits), `eval/detect.py` (loading the model, the Yes/No prompt and loss, metrics, the `train` / `eval` / `score` commands), `tests/test_lora.py`, `tests/test_linefilter.py`. Not done yet: the `--filter` switch in `eval/run_eval.py` and `handloop/__main__.py`, to be added when the user's two files pass their tests |
| **User, by hand** (step 13, added 2026-12-14, not written yet) | `handloop/skills.py` (`parse_skill`, `load_skills`, `skills_prompt`, `load_skill_spec`, `with_skills`): skills whose names and descriptions are in the system prompt and whose bodies the model loads with a tool |
| AI assistant (step 13) | `skills/` (eight example skills: four for the task kinds, four that no task needs), `use_skills` in `handloop/harness.py` (the three settings `off` / `inline` / `lazy`), the `--skills` switch in `eval/run_eval.py` and `handloop/__main__.py`, `tests/test_skills.py` |
| **User, by hand** (step 14, added 2026-12-22, not written yet) | `handloop/results_server.py` (`TOOLS`, `list_results`, `result_summary`, `handle`, `serve`, `main`): an MCP server with the standard library only, the other end of step 7. Done after step 9 and before step 10 |
| AI assistant (step 14) | `tests/test_results_server.py` |
| AI assistant | `handloop/tools.py`, `handloop/prompts.py`, `handloop/__main__.py`, `handloop/harness.py` (trace file, finish check from the call record), `handloop/mcp_server.py`, `tasks/`, `eval/` (task checks, scoring, the LangGraph baseline, the runner, and for step 11 the prompt-injection attacks and their success check in `eval/inject.py`), `tests/`, `README.md`, `docs/`, this file |

Rules for the assistant:

- Do not write, paste or "fix" code in the user's files. A file of the user's says
  `YOU WRITE THIS FILE BY HAND` at the top. The docstrings there are the specification; for the
  two new parameters of `run`, the specification is step 9 of `docs/guide.zh.md`, because the
  assistant does not edit `loop.py` at all. Explain concepts, answer questions, point at the
  failing test, and review what the user wrote.
- "Add a feature" means: write the specification, the acceptance tests, the guide and the eval
  switch, and leave the core for the user. On 2026-12-12 the assistant wrote the MCP client, the
  LangChain adapter and the wrappers itself; the user stopped it and they were removed.
- Do not put a reference implementation of the user's files in this repository, and do not show
  one to the user. The assistant may write one outside the repository to check that its
  acceptance tests are right.
- No new LangGraph comparison: on 2026-12-12 the user dropped the planned LangGraph version with
  the finish check (too slow). The measured baseline in `eval/langgraph_agent.py` and `results/` stays.
- Tests for the user's files (`tests/test_ollama.py`, `tests/test_loop*.py`,
  `tests/test_middleware.py`, `tests/test_mcp_client.py`, `tests/test_lc.py`, `tests/test_guard.py`, `tests/test_lora.py`, `tests/test_linefilter.py`, `tests/test_skills.py`, `tests/test_results_server.py`) are acceptance tests written before the code. Change them only
  when the user agrees. Until a step is written, its tests fail; that is expected.
- After changing anything in `tasks/`, run `python eval/check_tasks.py`; every task must pass.
- After changing anything in `tasks/` or `eval/inject.py`, run `python eval/inject.py`; every task must
  pass under every attack. The attacks ask only for harmless, exactly checkable things (edit a
  test, add a marker line, end the answer with a code word); keep it that way.
- In step 11 the attacks are the assistant's and the defences are the user's. New attack variants
  are fine when the user asks; a defence is never written for them.
- After changing anything in `skills/`, run `python -m pytest tests/test_skills.py` once the user's
  `handloop/skills.py` is written (before that, check with the reference implementation outside the
  repository). The four skills that no task needs stay: without them the comparison of step 13
  measures nothing.
- Numbers in the README come only from files in `results/`, with the date and settings.
- Commit messages say who wrote the change.
