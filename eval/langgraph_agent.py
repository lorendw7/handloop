"""The same agent built with LangGraph, as the framework baseline.

Written by the AI assistant. Same tools (the same Workspace methods and the same JSON schemas),
same system prompt, same model and settings as Handloop. The loop is LangGraph's: a StateGraph with
a model node and a ToolNode. ToolNode sends tool errors back to the model by default, and there is
no repeat detection and no compression, so this is "what the framework gives you out of the box".
"""
import sys
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langchain_ollama import ChatOllama
from langgraph.errors import GraphRecursionError
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from handloop.tools import TOOL_SPECS, Workspace  # noqa: E402


def make_tools(ws: Workspace) -> list[StructuredTool]:
    tools = []
    for spec in TOOL_SPECS:
        fn = spec["function"]
        tools.append(StructuredTool.from_function(
            func=getattr(ws, fn["name"]), name=fn["name"], description=fn["description"],
            args_schema=fn["parameters"]))
    return tools


def run(prompt: str, *, system_prompt: str, ws: Workspace, model: str, think: bool, num_ctx: int,
        max_steps: int) -> dict:
    """Returns {"stop_reason", "answer", "messages"}; messages are LangChain message objects."""
    tools = make_tools(ws)
    # Same per-request limit as handloop/ollama.py (300 s), so a model call that never finishes
    # counts as a crash on both sides instead of only one side waiting it out.
    llm = ChatOllama(model=model, temperature=0, num_ctx=num_ctx, reasoning=think,
                     client_kwargs={"timeout": 300}).bind_tools(tools)

    def agent(state: MessagesState):
        return {"messages": [llm.invoke(state["messages"])]}

    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(tools, handle_tool_errors=True))
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", tools_condition)
    graph.add_edge("tools", "agent")
    app = graph.compile()

    start = {"messages": [SystemMessage(system_prompt), HumanMessage(prompt)]}
    last = start
    try:
        # Each step is one model node and one tool node, so 2 * max_steps graph steps.
        for state in app.stream(start, {"recursion_limit": 2 * max_steps}, stream_mode="values"):
            last = state
    except GraphRecursionError:
        return {"stop_reason": "max_steps", "answer": None, "messages": last["messages"]}
    final = last["messages"][-1]
    return {"stop_reason": "answered", "answer": final.content, "messages": last["messages"]}


def summarize_messages(messages: list) -> dict:
    """Model calls, tool calls and tokens, in the same shape the Handloop recorder produces."""
    replies = [m for m in messages if isinstance(m, AIMessage)]
    results = {m.tool_call_id: m for m in messages if isinstance(m, ToolMessage)}
    calls = []
    for m in replies:
        for tc in m.tool_calls:
            result = results.get(tc["id"])
            calls.append({"name": tc["name"], "args": tc["args"], "ran": result is not None,
                          "error": result is not None and result.status == "error"})
    usage = [m.usage_metadata or {} for m in replies]
    return {
        "model_calls": len(replies),
        "calls": calls,
        "tokens_in": sum(u.get("input_tokens", 0) for u in usage),
        "tokens_out": sum(u.get("output_tokens", 0) for u in usage),
        "peak_prompt": max((u.get("input_tokens", 0) for u in usage), default=0),
    }
