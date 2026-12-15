"""Adapters between the hand-written loop and LangChain.

YOU WRITE THIS FILE BY HAND (see docs/guide.zh.md, step 8). The assistant does not write code here.

Two directions, both without touching loop.py:

    chat_from_langchain(model)   any LangChain chat model (ChatOllama, ChatOpenAI and the
                                 OpenAI-compatible services such as DeepSeek or DashScope, ...)
                                 as the loop's chat(messages, tools)
    tools_from_langchain(tools)  any LangChain tools as the loop's (tool_specs, call_tool)

The loop speaks Ollama's /api/chat shapes: messages are dicts, an assistant message carries
"tool_calls" as [{"function": {"name", "arguments": dict}}], and a tool result is
{"role": "tool", "tool_name", "content"} with no call id. Most other APIs want every tool result
to name the id of the call it answers. That difference is what this file has to bridge.
"""
from typing import Callable

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage  # noqa: F401
from langchain_core.utils.function_calling import convert_to_openai_tool

from handloop.tools import ToolError  # noqa: F401 - tools_from_langchain() raises it


def to_langchain(messages: list[dict]) -> list[BaseMessage]:
    """The loop's history as LangChain messages.

    role "system"    -> SystemMessage(content)
    role "user"      -> HumanMessage(content)
    role "assistant" -> AIMessage(content=content or "", tool_calls=[{"name", "args", "id"}, ...])
                        name and args come from tc["function"]["name"] and ["arguments"].
                        id is tc["id"] when the dict has one (from_langchain puts it there);
                        otherwise make one up, different for every call in the history.
    role "tool"      -> ToolMessage(content=content, tool_call_id=..., name=tool_name)
                        tool_call_id: the loop answers the calls of an assistant message in order,
                        so the n-th tool message after an assistant message answers that message's
                        n-th tool call. A tool message with no call left to answer: ValueError.
    any other role   -> ValueError
    """
    out = []
    n = 0
    pending = []
    for m in messages:
        role = m["role"]
        if role == "system":
            out.append(SystemMessage(content=m["content"]))
        elif role == "user":
            out.append(HumanMessage(content=m["content"]))
        elif role == "assistant":
            tc_list = []
            pending = []
            for tc in m.get("tool_calls", []):
                name = tc["function"]["name"]
                args = tc["function"].get("arguments", {})
                id = tc.get("id")
                if id is None:
                    id = str(n)
                    n += 1
                tc_list.append({"name": name, "args": args, "id": id})
                pending.append(id)
            out.append(AIMessage(content=m.get("content") or "", tool_calls=tc_list))
        elif role == "tool":
            if not pending:
                raise ValueError("tool message with no call to answer")
            else:
                call_id = pending.pop(0)
                out.append(ToolMessage(content=m.get("content", ""),
                                       tool_call_id=call_id, name=m.get("tool_name", "")))
        else:
            raise ValueError("Unknown role")

    return out


def from_langchain(reply: AIMessage) -> dict:
    """A LangChain reply in the shape ollama.chat() returns:

        {"message": {"role": "assistant", "content": text,
                     "tool_calls": [{"id": ..., "function": {"name": ..., "arguments": {...}}}, ...]},
         "prompt_eval_count": input tokens, "eval_count": output tokens}

    - text: reply.content is a str for most providers; for some it is a list of blocks, and then
      the text is the "text" of the blocks whose "type" is "text", joined.
    - Leave "tool_calls" out when the reply has none (the loop tests it with .get()).
    - Keep each call's "id" in the dict: the loop appends this message to the history unchanged,
      so to_langchain() finds the id again on the next request.
    - Tokens come from reply.usage_metadata ("input_tokens", "output_tokens"); it can be None.
      Use 0 then: the loop compares prompt_eval_count with a number.
    """
    input_tokens = 0
    output_tokens = 0
    if reply.usage_metadata:
        input_tokens = reply.usage_metadata.get("input_tokens", 0)
        output_tokens = reply.usage_metadata.get("output_tokens", 0)

    if isinstance(reply.content, str):
        text = reply.content
    else:
        texts = []
        for m in reply.content:
            if m["type"] == "text":
                texts.append(m["text"])
        text = "".join(texts)

    return  {"message": {"role": "assistant", "content": text,
                     "tool_calls":
                         [{"id": tc["id"], "function": {"name": tc["name"], "arguments": tc["args"]}} for tc in reply.tool_calls]},
         "prompt_eval_count": input_tokens,
             "eval_count": output_tokens}



def chat_from_langchain(model) -> Callable[[list[dict], list[dict]], dict]:
    """Return the loop's chat(messages, tools) on top of a LangChain chat model.

    chat() binds the tools (model.bind_tools(tools) takes the same JSON schemas Ollama takes; when
    tools is empty, use the model as it is), converts the history with to_langchain(), calls
    .invoke(), and converts the reply with from_langchain().
    """
    def chat(messages: list[dict], tools: list[dict]) -> dict:
        if tools:
            m = model.bind_tools(tools)
        else:
            m = model
        msgs = to_langchain(messages)
        ai_msg = m.invoke(msgs)
        return from_langchain(ai_msg)

    return chat


def tools_from_langchain(tools: list) -> tuple[list[dict], Callable[[str, dict], str]]:
    """LangChain tools as the loop's (tool_specs, call_tool).

    - tool_specs: langchain_core.utils.function_calling.convert_to_openai_tool(tool) for each tool.
    - call_tool(name, arguments): find the tool by its .name and return str(tool.invoke(arguments)).
      An unknown name raises ToolError that lists the tools there are. Whatever exception the tool
      raises becomes ToolError(f"{name} failed: {the exception}"), so the loop treats LangChain
      tools exactly like its own.
    """
    tool_specs = [convert_to_openai_tool(tc) for tc in tools]
    by_name = {t.name : t for t in tools}
    def call_tool(name: str, arguments: dict) -> str:
        if name not in by_name:
            raise ToolError(f"There is no tool {name!r}. The tools are: {', '.join(by_name)}.")
        tool = by_name[name]
        try:
           res =  tool.invoke(arguments)
           return str(res)
        except Exception as e:
            raise ToolError(f"{name} failed: {e}") from e

    return tool_specs, call_tool
