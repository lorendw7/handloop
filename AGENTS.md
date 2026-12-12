# Who writes what

Handloop exists to show that the user can build an agent loop by hand. Keep the split below true,
because the user will be asked in interviews which parts they wrote.

| Who | Files |
| --- | --- |
| **User, by hand** (steps 2-4, done) | `handloop/ollama.py` (`chat`) and `handloop/loop.py` (`run`): the loop, the step limit, sending tool errors back to the model, repeated-call detection, the finish check hook (`check_done`), and context compression |
| **User, by hand** (steps 6-9, added 2026-12-12, not written yet) | `handloop/middleware.py` (`retrying`, `approving`), `handloop/mcp_client.py` (an MCP client with the standard library only), `handloop/lc.py` (the LangChain adapters), two new parameters of `run` in `handloop/loop.py` (`history`, `parallel_safe`) |
| AI assistant | `handloop/tools.py`, `handloop/prompts.py`, `handloop/__main__.py`, `handloop/harness.py` (trace file, finish check from the call record), `handloop/mcp_server.py`, `tasks/`, `eval/` (task checks, scoring, the LangGraph baseline, the runner), `tests/`, `README.md`, `docs/`, this file |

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
  `tests/test_middleware.py`, `tests/test_mcp_client.py`, `tests/test_lc.py`) are acceptance tests written before the code. Change them only
  when the user agrees. Until a step is written, its tests fail; that is expected.
- After changing anything in `tasks/`, run `python eval/check_tasks.py`; every task must pass.
- Numbers in the README come only from files in `results/`, with the date and settings.
- Commit messages say who wrote the change.
