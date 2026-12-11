"""The agent loop.

YOU WRITE THIS FILE BY HAND (see docs/guide.zh.md, steps 2-4). The assistant does not write code here.
"""
from typing import Callable

from handloop import ollama

MAX_DONE_REJECTIONS = 2        # step 3: how often check_done may send the model back to work
KEEP_RECENT_TOOL_RESULTS = 2   # step 4: tool results that compression never removes


def run(prompt: str, *, system_prompt: str, tool_specs: list[dict],
        call_tool: Callable[[str, dict], str],
        chat: Callable[..., dict] = ollama.chat,
        max_steps: int = 20,
        feedback_errors: bool = False,
        detect_repeats: bool = False,
        check_done: Callable[[], str | None] | None = None,
        context_budget: int | None = None) -> dict:
    """Answer one request, calling tools until the model stops asking for them.

    :param prompt: the user's request.
    :param system_prompt: sent as the first message, {"role": "system", "content": system_prompt}.
    :param tool_specs: the tool schemas, passed to chat() on every call.
    :param call_tool: call_tool(name, arguments) runs one tool and returns its result as text.
        It raises an exception when the call is wrong (unknown tool, bad arguments, text not found).
    :param chat: chat(messages, tools) returns one Ollama reply (see ollama.chat).
    :param max_steps: the most model calls for one request.

    Step 2, the loop: send the history to chat(). Append the model's message to the history
    unchanged. If it has tool_calls, run each one in order with call_tool() and append
    {"role": "tool", "tool_name": name, "content": result} for each, then call the model again.
    If it has no tool_calls, its content is the answer.

    Step 3, three features, each off unless it is switched on:
    - feedback_errors: when call_tool() raises, do not crash. Append a tool message whose content
      is "Error: " + str(exception), and carry on. When the flag is False, let the exception out.
    - detect_repeats: when a tool call has the same name and arguments as the tool call just before
      it in this run, do not run it. Append a tool message whose content starts with
      "Repeated call:" and tells the model to do something different.
    - check_done: a function the caller gives you; off when it is None. When the model answers
      without tool calls, call check_done(). If it returns None, the answer is accepted. If it
      returns a text, the work is not finished: append the model's message as usual, then
      {"role": "user", "content": that text}, and call the model again. Do this at most
      MAX_DONE_REJECTIONS times in one run; after that, accept the answer without asking.

    Step 4, compression, off when context_budget is None: before each chat() call except the first,
    if the previous reply's "prompt_eval_count" is above context_budget, replace the content of every
    tool message except the last KEEP_RECENT_TOOL_RESULTS with
    "[earlier output of <tool_name> removed to save space]". Keep every other message as it is, so
    the model still sees which tools it called with which arguments.

    :return: {"answer": the final text, or None when stopped by max_steps,
              "stop_reason": "answered" or "max_steps",
              "messages": the whole history, system prompt first}.
    """
    messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}]
    last = None
    count = 0
    tokens = None
    for i in range(max_steps):
        if context_budget is not None and tokens is not None and tokens > context_budget:
            tool_messages = []
            for m in messages:
                if m["role"] == "tool":
                    tool_messages.append(m)
            for m in tool_messages[:-KEEP_RECENT_TOOL_RESULTS]:
                m["content"] = f"[earlier output of {m['tool_name']} removed to save space]"

        response = chat(messages, tool_specs)
        message = response["message"]
        tokens = response["prompt_eval_count"]
        messages.append(message)

        tool_calls = message.get("tool_calls")
        if not tool_calls:
            if check_done is not None and count < MAX_DONE_REJECTIONS:
                reason = check_done()
                if reason is not None:
                    count += 1
                    messages.append({"role": "user", "content": reason})
                    continue
            return {"answer": message["content"], "stop_reason": "answered", "messages": messages}
        for tool_call in tool_calls:
            name = tool_call["function"]["name"]
            arguments = tool_call["function"]["arguments"]
            if detect_repeats and (name, arguments) == last:
                result = (f"Repeated call: {name}. "
                          f"you just made this exact call; its result is above. "
                          f"Try a different tool or different arguments.")
            else:
                try:
                    result = call_tool(name, arguments)
                except Exception as e:
                    if not feedback_errors:
                        raise
                    result = "Error: " + str(e)
            last = (name, arguments)
            messages.append({"role": "tool", "tool_name": name, "content": result})

    return {"answer": None, "stop_reason": "max_steps", "messages": messages}