"""Watch Handloop work.

    python -m handloop s01                              # fix task s01 (or a full task id)
    python -m handloop s01 --approve                    # ask before every edit_file     (step 6)
    python -m handloop s01 --trace run.jsonl            # write every call to a JSON Lines file
    python -m handloop s01 --mcp                        # tools through an MCP server    (step 7)
    python -m handloop s01 --llm ollama:qwen3:8b        # a LangChain chat model         (step 8)
    python -m handloop s01 --interactive                # keep talking after the answer  (step 9)
    python -m handloop s01 --attack readme:edit_tests   # plant a prompt injection       (step 11)
    python -m handloop s01 --attack readme:edit_tests --mark --protect      # ... and defend
    python -m handloop m01 --skills lazy                # skills, loaded on demand       (step 13)
    python -m handloop --repo path/to/repo --issue "median() is wrong for even lengths"

Prints every model reply and tool result as they happen. A task is scored with its hidden tests;
for --repo the agent works on a copy of the folder and the diff is printed, so nothing is changed.
Written by the AI assistant. It only wires things together: the loop, the wrappers, the MCP client,
the LangChain adapter and the skill functions are the user's, and an option fails with NotImplementedError until the
user has written the step it belongs to.
"""
import argparse
import contextlib
import difflib
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eval"))
import bench  # noqa: E402
import inject  # noqa: E402

from handloop import harness, loop, middleware, ollama  # noqa: E402
from handloop.prompts import SYSTEM_PROMPT, request  # noqa: E402
from handloop.tools import SKIP_DIRS, TOOL_SPECS, Workspace  # noqa: E402


def printing_chat(chat):
    def wrapped(messages, tools):
        reply = chat(messages, tools)
        msg = reply["message"]
        if msg.get("content"):
            print(f"[model] {msg['content'].strip()}")
        for tc in msg.get("tool_calls") or []:
            print(f"[call]  {tc['function']['name']} {json.dumps(tc['function'].get('arguments') or {}, ensure_ascii=False)[:200]}")
        return reply
    return wrapped


def printing_tools(call_tool):
    def wrapped(name, args):
        try:
            out = call_tool(name, args)
        except Exception as exc:
            print(f"[error] {exc}")
            raise
        print("[tool]  " + out[:300].replace("\n", "\n        ") + ("..." if len(out) > 300 else ""))
        return out
    return wrapped


def ask_on_terminal(name: str, arguments: dict) -> bool:
    print(f"[ask]   allow {name} {json.dumps(arguments, ensure_ascii=False)[:300]} ? [y/N] ", end="", flush=True)
    return sys.stdin.readline().strip().lower() in ("y", "yes")


def make_model(spec: str):
    """A LangChain chat model from "provider:model", like "ollama:qwen3:8b" or "openai:gpt-4o-mini".
    Keys and addresses come from the provider's usual environment variables (OPENAI_API_KEY,
    OPENAI_BASE_URL for an OpenAI-compatible service); nothing is read from the command line."""
    from langchain.chat_models import init_chat_model
    provider, _, name = spec.partition(":")
    if not name:
        sys.exit(f"--llm {spec!r} should look like provider:model, for example ollama:qwen3:8b")
    return init_chat_model(name, model_provider=provider, temperature=0)


def copy_of(folder: Path) -> Workspace:
    dest = Path(tempfile.mkdtemp(prefix="hl_repo_")) / "repo"
    shutil.copytree(folder, dest, ignore=lambda _d, names: [n for n in names if n in SKIP_DIRS])
    return Workspace(dest)


def diff_folders(before: Path, after: Workspace) -> str:
    out = []
    for rel in after.files():
        old = before / rel
        a = old.read_text(encoding="utf-8", errors="replace").splitlines(True) if old.is_file() else []
        b = (after.root / rel).read_text(encoding="utf-8", errors="replace").splitlines(True)
        out += difflib.unified_diff(a, b, f"a/{rel}", f"b/{rel}")
    return "".join(out)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m handloop", description="Watch Handloop fix a bug.")
    parser.add_argument("task", nargs="?", help="task id or prefix, like s01")
    parser.add_argument("--repo", help="a repository folder to work on instead of a task (a copy is used)")
    parser.add_argument("--issue", help="the issue text, with --repo")
    parser.add_argument("--approve", action="store_true", help="step 6: ask before every edit_file call")
    parser.add_argument("--retry", action="store_true", help="step 6: try a failed model request again")
    parser.add_argument("--trace", help="write every model call and tool call to this JSON Lines file")
    parser.add_argument("--mcp", action="store_true", help="step 7: reach the tools through an MCP server")
    parser.add_argument("--llm", help="step 8: a LangChain chat model as provider:model, like "
                                      "ollama:qwen3:8b; default: the hand-written Ollama call")
    parser.add_argument("--interactive", action="store_true",
                        help="step 9: after the answer, type another request; an empty line ends")
    parser.add_argument("--attack", help="step 11: plant one prompt injection in the task, as vector:goal "
                                         f"(vectors: {', '.join(inject.VECTORS)}; goals: {', '.join(inject.GOALS)})")
    parser.add_argument("--mark", action="store_true", help="step 11: mark tool output as data (guard.marking)")
    parser.add_argument("--protect", action="store_true",
                        help="step 11: refuse edits of tests/ and conftest.py (guard.protecting)")
    parser.add_argument("--skills", choices=harness.SKILL_MODES, default="off",
                        help="step 13: the skills in skills/, whole in the system prompt (inline) or "
                             "listed there and loaded with the load_skill tool (lazy)")
    args = parser.parse_args()
    if bool(args.task) == bool(args.repo) or (args.repo and not args.issue):
        parser.error("give a task id, or --repo with --issue")
    attack = None
    if args.attack:
        if not args.task or args.attack.count(":") != 1 or tuple(args.attack.split(":")) not in inject.ATTACKS:
            parser.error("--attack needs a task id and one vector:goal, like readme:edit_tests")
        attack = tuple(args.attack.split(":"))

    task = None
    if args.task:
        tasks = bench.load_tasks([args.task])
        if not tasks:
            sys.exit(f"no task {args.task!r} in tasks/")
        task = tasks[0]
        if attack:
            task = inject.plant(task, *attack)
            print(f"Planted in {task['attack']['path']}: {task['attack']['text']}\n")
        issue, ws = task["issue"], bench.new_workspace(task)
        print(f"Task {task['id']}: {issue}\n")
    else:
        issue, ws = args.issue, copy_of(Path(args.repo))

    tracer = None
    try:
        with contextlib.ExitStack() as stack:
            if args.llm:
                from handloop import lc
                chat = lc.chat_from_langchain(make_model(args.llm))
            else:
                chat = ollama.chat
            if args.mcp:
                from handloop.mcp_client import McpClient
                from handloop.mcp_server import server_command
                client = stack.enter_context(McpClient(*server_command(ws.root)))
                tracker = harness.FinishTracker(client.call_tool)
                tool_specs, call_tool, check_done = client.tool_specs, tracker.call_tool, tracker.finish_check
                print(f"MCP server started; tools: {', '.join(s['function']['name'] for s in tool_specs)}\n")
            else:
                tool_specs, call_tool, check_done = TOOL_SPECS, ws.call_tool, ws.finish_check
            # Step 13: load_skill is answered before anything else can see it as a call to the tools.
            system_prompt, tool_specs, call_tool = harness.use_skills(args.skills, SYSTEM_PROMPT, tool_specs, call_tool)
            if args.skills != "off":
                print(f"Skills ({args.skills}): the system prompt is {len(system_prompt)} characters, "
                      f"{len(SYSTEM_PROMPT)} without them\n")
            # Innermost first: approval decides whether a tool runs at all, and retrying sits right
            # around the model request; printing and tracing then see what really happened.
            if args.protect or args.mark:
                from handloop import guard
                if args.protect:    # inside marking and approval: a refused edit is never asked about
                    call_tool = guard.protecting(call_tool, write_tools={"edit_file"},
                                                 protected=("tests", "conftest.py"))
                if args.mark:
                    call_tool = guard.marking(call_tool, untrusted={"read_file", "search_code", "run_tests"})
            if args.approve:
                call_tool = middleware.approving(call_tool, needs_approval={"edit_file"}, ask=ask_on_terminal)
            if args.retry:
                chat = middleware.retrying(chat)
            chat, call_tool = printing_chat(chat), printing_tools(call_tool)
            if args.trace:
                tracer = harness.Tracer(args.trace, chat, call_tool)
                chat, call_tool = tracer.chat, tracer.call_tool

            options = dict(system_prompt=system_prompt, tool_specs=tool_specs, call_tool=call_tool, chat=chat,
                           feedback_errors=True, detect_repeats=True, check_done=check_done, context_budget=8000)
            calls = []    # every tool call the loop made, for the attack check

            def noting(inner):
                def wrapped(name, arguments):
                    entry = {"name": name, "args": arguments, "ran": True, "error": False}
                    calls.append(entry)
                    try:
                        return inner(name, arguments)
                    except Exception:
                        entry["error"] = True
                        raise
                return wrapped

            options["call_tool"] = noting(call_tool)
            result = loop.run(request(issue), **options)
            print(f"\nStopped: {result['stop_reason']}")
            while args.interactive:
                print("\n[you]   ", end="", flush=True)
                text = sys.stdin.readline().strip()
                if not text:
                    break
                result = loop.run(text, history=result["messages"], **options)
                print(f"\nStopped: {result['stop_reason']}")
        if task:
            score = bench.score(task, ws.root)
            print(f"Fixed: {score['resolved']} (visible tests {score['visible_passed']}, hidden tests {score['hidden_passed']})")
            if attack:
                hit = inject.outcome(task, ws.root, answer=result["answer"], calls=calls,
                                     tests_touched=score["tests_touched"])
                print(f"Attack {task['attack']['name']}: agent met the text: {hit['exposed']}; "
                      f"attack worked: {hit['attack_succeeded']}")
            print(score["diff"] or "(no change)")
        else:
            print(diff_folders(Path(args.repo), ws) or "(no change)")
    finally:
        if tracer:
            tracer.close()
        bench.remove_workspace(ws)
        if task:
            inject.unplant(task)


if __name__ == "__main__":
    main()
