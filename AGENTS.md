# Who writes what

Handloop exists to show that the user can build an agent loop by hand. Keep the split below true,
because the user will be asked in interviews which parts they wrote.

| Who | Files |
| --- | --- |
| **User, by hand** | `handloop/ollama.py` (`chat`) and `handloop/loop.py` (`run`): the loop, the step limit, sending tool errors back to the model, repeated-call detection, the finish check hook (`check_done`), and context compression |
| AI assistant | `handloop/tools.py`, `handloop/prompts.py`, `handloop/__main__.py`, `tasks/`, `eval/` (task checks, scoring, the LangGraph baseline, the runner), `tests/`, `README.md`, `docs/`, this file |

Rules for the assistant:

- Do not write, paste or "fix" code in `handloop/ollama.py` or `handloop/loop.py`. The docstrings
  there are the specification. Explain concepts, answer questions, point at the failing test, and
  review what the user wrote.
- Tests for the user's files (`tests/test_ollama.py`, `tests/test_loop*.py`) are acceptance tests
  written before the code. Change them only when the user agrees.
- After changing anything in `tasks/`, run `python eval/check_tasks.py`; every task must pass.
- Numbers in the README come only from files in `results/`, with the date and settings.
- Commit messages say who wrote the change.
