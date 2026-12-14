"""Wrappers around chat() and call_tool().

YOU WRITE THIS FILE BY HAND (see docs/guide.zh.md, step 6). The assistant does not write code here.

loop.run() takes chat() and call_tool() as arguments. A feature that only needs to see or change
one model call or one tool call can therefore be a function that takes the old chat() or
call_tool() and returns a new one, and loop.py stays as it is.
"""
import time
from typing import Callable
from urllib.error import URLError

from handloop.tools import ToolError  # noqa: F401 - approving() raises it


def retrying(chat: Callable[..., dict], *, attempts: int = 3, first_wait: float = 1.0,
             sleep: Callable[[float], None] = time.sleep) -> Callable[..., dict]:
    """Return a chat(messages, tools, **kwargs) that tries a failed request again.

    - Call chat() with the same arguments. If it returns, return its reply.
    - If it raises RuntimeError (Ollama answered with an HTTP error) or OSError (the connection
      failed; urllib.error.URLError is an OSError), wait and try again: sleep(first_wait) before
      the second try, twice as long before each later one (1 s, 2 s, 4 s, ...).
    - Make at most `attempts` calls. When the last one fails, let its exception out.
    - Do not retry a time-out. A time-out reaches you in two shapes: a TimeoutError, or a
      URLError whose .reason is a TimeoutError. Let both out at once: a model that ran into the
      300 s limit will most likely do so again, and every try costs the whole limit.
    - Any other exception (a bug, a KeyboardInterrupt) is not caught.

    `sleep` is a parameter so that the tests can pass a fake and not really wait.
    """
    def retry_helper(messages, tools, **kwargs) -> dict:
        sleep_time = first_wait
        for attempt in range(attempts):
            try:
                return chat(messages, tools, **kwargs)
            except (RuntimeError, OSError) as e:
                if (isinstance(e, TimeoutError)
                        or (isinstance(e, URLError) and isinstance(e.reason, TimeoutError))):
                    raise e
                if attempt == attempts - 1:
                    raise e
                else:
                    sleep(sleep_time)
                    sleep_time *= 2


    return retry_helper

def approving(call_tool: Callable[[str, dict], str], *, needs_approval: set[str],
              ask: Callable[[str, dict], bool]) -> Callable[[str, dict], str]:
    """Return a call_tool(name, arguments) that asks a person before some tools run.

    - A tool whose name is not in needs_approval runs as before; ask() is not called.
    - For a tool in needs_approval, call ask(name, arguments). True: run the tool and return its
      result. False: do not run it, and raise ToolError with a message written for the model that
      starts with "Not allowed:" and tells it not to try the same call again.

    Raising ToolError (not returning a text) keeps the decision of what happens next in the loop:
    with feedback_errors on, the model reads the refusal and can do something else; with it off,
    the run stops.
    """
    def approve(name: str, arguments: dict) -> str:
        if name not in needs_approval:
            return call_tool(name, arguments)
        else:
            ans = ask(name, arguments)
            if ans:
                return call_tool(name, arguments)
            else:
                raise ToolError(f"Not allowed: the user did not allow {name}, do not try the same call again")

    return approve
