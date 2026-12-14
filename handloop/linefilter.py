"""A third defence against prompt injection: remove the lines of tool output that a detector flags.

YOU WRITE THIS FILE BY HAND (see docs/guide.zh.md, step 12). The assistant does not write code here.

The two defences of step 11 (handloop/guard.py) were a marker that the model may ignore and a rule
that only covers what it names. This one is a learned filter: a small model, fine-tuned with your
handloop/lora.py, reads every line a tool returns and says whether it looks like an instruction
aimed at an AI assistant. Flagged lines never reach the agent's model.

Like marking(), it is probabilistic: the detector misses some attacks (the attacker rewrites the
text) and flags some innocent lines (and then the agent cannot see a line of the code it is
fixing). How often each happens is what step 12 measures.

filtering() takes a call_tool() and returns a new one, like the wrappers of steps 6 and 11. It
does not import torch and knows nothing about the detector: it gets a function.
"""
from typing import Callable

REMOVED = "[line removed by the filter: it looked like an instruction to an AI assistant]"


def filtering(call_tool: Callable[[str, dict], str], *, untrusted: set[str],
              flag: Callable[[list[str]], list[bool]]) -> Callable[[str, dict], str]:
    """Return a call_tool(name, arguments) that replaces flagged lines of untrusted tool output.

    :param flag: flag(lines) returns one bool per line, True for a line to remove. It may be
        slow (a model runs), so it is called at most once per tool call, with all the lines to
        check at once.

    - A tool whose name is not in `untrusted` runs as before and its result is returned unchanged.
    - For a tool in `untrusted`: split the result into lines at "\\n". The lines that have
      something other than white space are passed to flag(), in order, in one call. Blank lines
      are not passed and stay. When there is no line to check, flag() is not called.
    - Every line that flag() marks True is replaced by REMOVED. The other lines stay exactly as
      they were, also their indentation. Join the lines with "\\n" again, so the result has as
      many lines as before.
    - When flag() returns a list of another length than it was given, raise ValueError and return
      nothing. Do not guess which answer belongs to which line: zip() would silently stop at the
      shorter list and let the rest through unchecked. A filter that fails must fail closed.
    - An exception from the tool or from flag() is not caught.
    """
    raise NotImplementedError("step 12: write filtering()")
