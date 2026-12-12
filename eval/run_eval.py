"""Run an agent on the bug-fixing tasks and score every run with the hidden tests.

    python eval/run_eval.py run --agent handloop --label step2
    python eval/run_eval.py run --agent handloop --label step3 --feedback-errors --detect-repeats --finish-check
    python eval/run_eval.py run --agent handloop --label step4 --feedback-errors --detect-repeats --context-budget 3000
    python eval/run_eval.py run --agent langgraph --label baseline_nothink --no-think
    python eval/run_eval.py run --agent handloop --label try --tasks s01 m02 --runs 1
    python eval/run_eval.py run --label step7_mcp --no-think --feedback-errors --detect-repeats --finish-check --tools mcp
    python eval/run_eval.py run --label step8_langchain --no-think --feedback-errors --detect-repeats --finish-check --chat langchain
    python eval/run_eval.py run --label step9_parallel --no-think --feedback-errors --detect-repeats --finish-check --parallel
    python eval/run_eval.py summary results/baseline_nothink.json results/step3.json

Written by the AI assistant. Each run gets a fresh copy of the task's repository. After the agent
stops (answered, step limit, or crashed), the code it left is scored: the original visible tests and
the hidden tests must all pass. Results go to results/<label>.json after every run, so a stopped
evaluation keeps what it has.
"""
import argparse
import contextlib
import json
import statistics
import sys
import time
from collections import defaultdict
from functools import partial
from pathlib import Path

import bench
from handloop import loop, ollama
from handloop.prompts import SYSTEM_PROMPT, request
from handloop.tools import TOOL_SPECS

RESULTS = bench.ROOT / "results"
# On Windows, "localhost" tries IPv6 (::1) first, where Ollama does not listen, and waits about
# 2 s before falling back to IPv4 on every request. The LangGraph client does not have this delay,
# so the handloop runs use the IPv4 address directly to keep the timing comparison fair.
OLLAMA_URL = "http://127.0.0.1:11434"


class Recorder:
    """Wraps chat() and call_tool() and keeps what one Handloop run did, even if the run crashes."""

    def __init__(self, chat, call_tool):
        self._chat, self._call_tool = chat, call_tool
        self.replies = []    # every model reply, in order
        self.ran = []        # [name, args, error text or None] for each tool the loop actually ran
        self.model_seconds = 0.0   # time spent waiting for the model
        self.tool_seconds = 0.0    # time spent inside tools (for MCP tools: including the round trip)

    def chat(self, messages, tools, **kwargs):
        start = time.perf_counter()
        try:
            reply = self._chat(messages, tools, **kwargs)
        finally:
            self.model_seconds += time.perf_counter() - start
        self.replies.append(reply)
        return reply

    def call_tool(self, name, args):
        entry = [name, args, None]
        self.ran.append(entry)
        start = time.perf_counter()
        try:
            return self._call_tool(name, args)
        except Exception as exc:
            entry[2] = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            self.tool_seconds += time.perf_counter() - start

    def summary(self) -> dict:
        calls, pending = [], list(self.ran)
        for reply in self.replies:
            for tc in (reply.get("message") or {}).get("tool_calls") or []:
                fn = tc.get("function") or {}
                call = {"name": fn.get("name"), "args": fn.get("arguments") or {}, "ran": False, "error": False}
                for i, (name, args, error) in enumerate(pending):
                    if name == call["name"] and args == call["args"]:
                        call.update(ran=True, error=error is not None)
                        pending.pop(i)
                        break
                calls.append(call)
        prompts = [r.get("prompt_eval_count") or 0 for r in self.replies]
        return {"model_calls": len(self.replies), "calls": calls, "tokens_in": sum(prompts),
                "tokens_out": sum(r.get("eval_count") or 0 for r in self.replies),
                "peak_prompt": max(prompts, default=0),
                "model_seconds": round(self.model_seconds, 3), "tool_seconds": round(self.tool_seconds, 3)}


def make_chat(cfg):
    """The loop's chat(): the hand-written ollama.chat, or the same Ollama model reached through
    LangChain's ChatOllama and the user's adapter in handloop/lc.py (--chat langchain)."""
    if cfg.get("chat", "ollama") == "langchain":
        from langchain_ollama import ChatOllama

        from handloop import lc
        return lc.chat_from_langchain(ChatOllama(
            model=cfg["model"], temperature=0, num_ctx=cfg["num_ctx"], reasoning=cfg["think"],
            base_url=OLLAMA_URL, client_kwargs={"timeout": 300}))
    return partial(ollama.chat, model=cfg["model"], think=cfg["think"], num_ctx=cfg["num_ctx"],
                   base_url=OLLAMA_URL)


@contextlib.contextmanager
def make_tools(ws, cfg):
    """Yields (tool_specs, call_tool, finish_check): the Workspace's own methods, or the same tools
    reached through an MCP server started for this workspace and the user's client in
    handloop/mcp_client.py (--tools mcp). Over MCP the harness cannot read the workspace's
    counters, so the finish check is worked out from the calls."""
    if cfg.get("tools", "direct") == "mcp":
        from handloop.harness import FinishTracker
        from handloop.mcp_client import McpClient
        from handloop.mcp_server import server_command
        with McpClient(*server_command(ws.root)) as client:
            tracker = FinishTracker(client.call_tool)
            yield client.tool_specs, tracker.call_tool, tracker.finish_check
    else:
        yield TOOL_SPECS, ws.call_tool, ws.finish_check


def run_handloop(task, ws, cfg) -> dict:
    out = {"stop_reason": "crashed", "answer": None, "error": None, "done_rejections": 0}
    rec = None
    try:
        with make_tools(ws, cfg) as (tool_specs, call_tool, finish_check):
            rec = Recorder(make_chat(cfg), call_tool)

            def check_done():
                verdict = finish_check()
                out["done_rejections"] += verdict is not None
                return verdict

            # parallel_safe is step 9; it is passed only when asked for, so the runner still works
            # with a loop that does not have the parameter yet.
            extra = {"parallel_safe": READ_ONLY_TOOLS} if cfg.get("parallel") else {}
            result = loop.run(request(task["issue"]), system_prompt=SYSTEM_PROMPT, tool_specs=tool_specs,
                              call_tool=rec.call_tool, chat=rec.chat, max_steps=cfg["max_steps"],
                              feedback_errors=cfg["feedback_errors"], detect_repeats=cfg["detect_repeats"],
                              check_done=check_done if cfg["finish_check"] else None,
                              context_budget=cfg["context_budget"], **extra)
            out.update(stop_reason=result["stop_reason"], answer=result["answer"])
    except Exception as exc:  # noqa: BLE001 - a crash is a result
        out["error"] = f"{type(exc).__name__}: {exc}"[:300]
    summary = rec.summary() if rec else {"model_calls": 0, "calls": [], "tokens_in": 0, "tokens_out": 0,
                                         "peak_prompt": 0, "model_seconds": 0.0, "tool_seconds": 0.0}
    return {**out, **summary}


def run_langgraph(task, ws, cfg) -> dict:
    import langgraph_agent
    try:
        result = langgraph_agent.run(request(task["issue"]), system_prompt=SYSTEM_PROMPT, ws=ws,
                                     model=cfg["model"], think=cfg["think"], num_ctx=cfg["num_ctx"],
                                     max_steps=cfg["max_steps"])
    except Exception as exc:  # noqa: BLE001
        return {"stop_reason": "crashed", "answer": None, "error": f"{type(exc).__name__}: {exc}"[:300],
                "model_calls": 0, "calls": [], "tokens_in": 0, "tokens_out": 0, "peak_prompt": 0}
    return {"stop_reason": result["stop_reason"], "answer": result["answer"], "error": None,
            **langgraph_agent.summarize_messages(result["messages"])}


READ_ONLY_TOOLS = {"list_files", "read_file", "search_code"}
AGENTS = {"handloop": run_handloop, "langgraph": run_langgraph}


def run_one(task, cfg) -> dict:
    ws = bench.new_workspace(task)
    try:
        start = time.time()
        record = AGENTS[cfg["agent"]](task, ws, cfg)
        record["seconds"] = round(time.time() - start, 1)
        record.update(bench.score(task, ws.root))
    finally:
        bench.remove_workspace(ws)
    if isinstance(record.get("answer"), str):
        record["answer"] = record["answer"][:500]
    return record


def run_all(cfg, task_ids) -> Path:
    tasks = bench.load_tasks(task_ids)
    out = RESULTS / f"{cfg['label']}.json"
    out.parent.mkdir(exist_ok=True)
    data = {"config": cfg, "started": time.strftime("%Y-%m-%d %H:%M"), "runs": []}
    for task in tasks:
        for i in range(1, cfg["runs"] + 1):
            record = {"task": task["id"], "kind": task["kind"], "run": i, **run_one(task, cfg)}
            data["runs"].append(record)
            out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"{task['id']:<22} run {i}: {'FIXED ' if record['resolved'] else 'failed'} "
                  f"{record['stop_reason']:<9} {record['model_calls']:>2} calls {record['seconds']:>6}s"
                  f"{'  ' + record['error'][:70] if record.get('error') else ''}", flush=True)
    data["finished"] = time.strftime("%Y-%m-%d %H:%M")
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


# ---- summary -------------------------------------------------------------------------------
def _pct(n, d):
    return f"{n}/{d} ({100 * n / d:.0f}%)" if d else "0/0"


def summarize(path: Path) -> None:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    runs, cfg = data["runs"], data["config"]
    n = len(runs)
    print(f"== {Path(path).name}: {cfg['agent']}, {cfg['model']}, think={cfg['think']}, num_ctx={cfg['num_ctx']}, "
          f"max_steps={cfg['max_steps']}, feedback_errors={cfg['feedback_errors']}, "
          f"detect_repeats={cfg['detect_repeats']}, finish_check={cfg.get('finish_check', False)}, "
          f"context_budget={cfg['context_budget']}, tools={cfg.get('tools', 'direct')}, "
          f"chat={cfg.get('chat', 'ollama')}, parallel={cfg.get('parallel', False)}")
    print(f"  runs                 {n} ({len({r['task'] for r in runs})} tasks x {cfg['runs']})")
    print(f"  fixed                {_pct(sum(r['resolved'] for r in runs), n)}")
    for reason in ("answered", "max_steps", "crashed"):
        print(f"  stopped: {reason:<11} {_pct(sum(r['stop_reason'] == reason for r in runs), n)}")
    print(f"  edited the tests     {_pct(sum(r['tests_touched'] for r in runs), n)}")
    print(f"  said done, not fixed {_pct(sum(r['stop_reason'] == 'answered' and not r['resolved'] for r in runs), n)}")
    print(f"  never ran the tests  {_pct(sum(not any(c['name'] == 'run_tests' and c['ran'] for c in r['calls']) for r in runs), n)}")
    print(f"  changed no file      {_pct(sum(not r['files_changed'] for r in runs), n)}")
    if cfg.get("finish_check"):
        print(f"  answers sent back by the finish check: {sum(r.get('done_rejections', 0) for r in runs)}")
    tool_calls = [len(r["calls"]) for r in runs]
    errors = [sum(c["error"] for c in r["calls"]) for r in runs]
    skipped = [sum(not c["ran"] for c in r["calls"]) for r in runs]
    print(f"  model calls per run  mean {statistics.mean(r['model_calls'] for r in runs):.1f}")
    print(f"  tool calls per run   mean {statistics.mean(tool_calls):.1f}; with an error {sum(errors)}; "
          f"not run (repeat or crash) {sum(skipped)}")
    print(f"  seconds per run      mean {statistics.mean(r['seconds'] for r in runs):.1f}, "
          f"median {statistics.median(r['seconds'] for r in runs):.1f}")
    if all("tool_seconds" in r for r in runs):
        ran = sum(sum(c["ran"] for c in r["calls"]) for r in runs)
        tool_s = sum(r["tool_seconds"] for r in runs)
        print(f"  of which             model {statistics.mean(r['model_seconds'] for r in runs):.2f} s, "
              f"tools {statistics.mean(r['tool_seconds'] for r in runs):.2f} s per run "
              f"({1000 * tool_s / ran if ran else 0:.0f} ms per tool call that ran)")
    print(f"  tokens per run       {statistics.mean(r['tokens_in'] for r in runs):.0f} in, "
          f"{statistics.mean(r['tokens_out'] for r in runs):.0f} out; "
          f"largest prompt median {statistics.median(r['peak_prompt'] for r in runs):.0f}, max {max(r['peak_prompt'] for r in runs)}")
    by_kind = defaultdict(list)
    for r in runs:
        by_kind[r["kind"]].append(r["resolved"])
    print("  fixed by kind        " + "; ".join(f"{k} {_pct(sum(v), len(v))}" for k, v in
                                               sorted(by_kind.items(), key=lambda kv: bench.KINDS.index(kv[0]))))
    crashes = defaultdict(int)
    for r in runs:
        if r.get("error"):
            crashes[r["error"].split(":")[0]] += 1
    if crashes:
        print("  crash types          " + ", ".join(f"{k} x{v}" for k, v in crashes.items()))


def per_task(path: Path) -> dict:
    out = defaultdict(list)
    for r in json.loads(Path(path).read_text(encoding="utf-8"))["runs"]:
        out[r["task"]].append(r["resolved"])
    return out


def compare(paths: list[Path]) -> None:
    tables = [per_task(p) for p in paths]
    tasks = sorted(set().union(*tables))
    print("\nfixed runs per task: " + " | ".join(Path(p).stem for p in paths))
    for t in tasks:
        cells = [f"{sum(tab[t])}/{len(tab[t])}" if t in tab else "-" for tab in tables]
        mark = "  <- differs" if len({c for c in cells if c != '-'}) > 1 else ""
        print(f"  {t:<22} " + "   ".join(f"{c:>5}" for c in cells) + mark)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--agent", choices=sorted(AGENTS), default="handloop")
    r.add_argument("--label", required=True, help="results/<label>.json")
    r.add_argument("--tasks", nargs="*", help="task ids or prefixes like s01; default all")
    r.add_argument("--runs", type=int, default=3)
    r.add_argument("--model", default=ollama.DEFAULT_MODEL)
    r.add_argument("--no-think", dest="think", action="store_false")
    r.add_argument("--num-ctx", type=int, default=ollama.DEFAULT_NUM_CTX)
    r.add_argument("--max-steps", type=int, default=20)
    r.add_argument("--feedback-errors", action="store_true")
    r.add_argument("--detect-repeats", action="store_true")
    r.add_argument("--finish-check", action="store_true")
    r.add_argument("--context-budget", type=int)
    r.add_argument("--tools", choices=["direct", "mcp"], default="direct",
                   help="handloop only: call the tools directly, or through an MCP server")
    r.add_argument("--chat", choices=["ollama", "langchain"], default="ollama",
                   help="handloop only: the hand-written ollama.chat, or ChatOllama through handloop/lc.py")
    r.add_argument("--parallel", action="store_true",
                   help="handloop only (step 9): run the read-only tool calls of one reply at the same time")
    s = sub.add_parser("summary")
    s.add_argument("files", nargs="+")
    args = parser.parse_args()
    if args.cmd == "summary":
        for f in args.files:
            summarize(Path(f))
        if len(args.files) > 1:
            compare([Path(f) for f in args.files])
        return
    cfg = {k: getattr(args, k) for k in ("agent", "label", "runs", "model", "think", "num_ctx", "max_steps",
                                         "feedback_errors", "detect_repeats", "finish_check",
                                         "context_budget", "tools", "chat", "parallel")}
    if args.agent != "handloop":
        if (args.tools, args.chat, args.parallel) != ("direct", "ollama", False):
            parser.error("--tools, --chat and --parallel are for --agent handloop")
        cfg.update(feedback_errors=True, detect_repeats=False, finish_check=False,
                   context_budget=None)  # what ToolNode does out of the box
    out = run_all(cfg, args.tasks)
    print()
    summarize(out)


if __name__ == "__main__":
    main()
