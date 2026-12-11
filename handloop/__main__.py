"""Watch Handloop fix one task: python -m handloop s01   (or a full task id)

Prints every model reply and tool result as they happen, then scores the result.
Written by the AI assistant. Uses all the loop features; the loop itself is the user's.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eval"))
import bench  # noqa: E402

from handloop import loop, ollama  # noqa: E402
from handloop.prompts import SYSTEM_PROMPT, request  # noqa: E402
from handloop.tools import TOOL_SPECS  # noqa: E402


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit("usage: python -m handloop <task id or prefix, like s01>")
    tasks = bench.load_tasks([sys.argv[1]])
    if not tasks:
        sys.exit(f"no task {sys.argv[1]!r} in tasks/")
    task = tasks[0]
    print(f"Task {task['id']}: {task['issue']}\n")
    ws = bench.new_workspace(task)

    def chat(messages, tools):
        reply = ollama.chat(messages, tools)
        msg = reply["message"]
        if msg.get("content"):
            print(f"[model] {msg['content'].strip()}")
        for tc in msg.get("tool_calls") or []:
            print(f"[call]  {tc['function']['name']} {json.dumps(tc['function'].get('arguments') or {}, ensure_ascii=False)[:200]}")
        return reply

    def call_tool(name, args):
        try:
            out = ws.call_tool(name, args)
        except Exception as exc:
            print(f"[error] {exc}")
            raise
        print("[tool]  " + out[:300].replace("\n", "\n        ") + ("..." if len(out) > 300 else ""))
        return out

    try:
        result = loop.run(request(task["issue"]), system_prompt=SYSTEM_PROMPT, tool_specs=TOOL_SPECS,
                          call_tool=call_tool, chat=chat, feedback_errors=True, detect_repeats=True,
                          check_done=ws.finish_check, context_budget=8000)
        print(f"\nStopped: {result['stop_reason']}")
        score = bench.score(task, ws.root)
        print(f"Fixed: {score['resolved']} (visible tests {score['visible_passed']}, hidden tests {score['hidden_passed']})")
        print(score["diff"] or "(no change)")
    finally:
        bench.remove_workspace(ws)


if __name__ == "__main__":
    main()
