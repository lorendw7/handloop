"""A small MCP server over stdio, with the standard library only: the evaluation results as tools.

    python -m handloop.results_server results

YOU WRITE THIS FILE BY HAND (see docs/guide.zh.md, step 14). The assistant does not write code here.

This is the other end of step 7. mcp_client.py writes requests and reads answers; this file reads
requests and writes answers, in the same format: JSON-RPC 2.0, one JSON object per line. Any MCP
client can start it and ask "which runs are there?" and "how many tasks did step7_mcp fix?".

No `mcp` package here. (handloop/mcp_server.py, written by the assistant, is the version that uses
the official SDK.)
"""
import sys  # noqa: F401 - main() uses it
from pathlib import Path

from handloop.tools import ToolError  # noqa: F401 - result_summary() raises it, handle() catches it

PROTOCOL_VERSION = "2025-06-18"

# The JSON-RPC error codes this server uses.
PARSE_ERROR = -32700        # the line is not JSON
METHOD_NOT_FOUND = -32601   # a request for a method this server does not have
INVALID_PARAMS = -32602     # tools/call for a tool that does not exist
INTERNAL_ERROR = -32603     # a tool broke in a way nobody planned for

# Step 14: the two tools, in MCP's shape: {"name": ..., "description": ..., "inputSchema": {JSON Schema}}.
#   list_results     no parameters
#   result_summary   one required parameter, "name", a string
# The descriptions are yours to write. They are what a model reads when it chooses a tool.
TOOLS: list[dict] = []


# ---- the tools ------------------------------------------------------------------------------
def list_results(folder: Path) -> str:
    """The names of the .json files in `folder`, without ".json", sorted, one per line.
    Other files (such as .log) are left out. "No results." when there are none."""
    raise NotImplementedError("step 14: write list_results()")


def result_summary(folder: Path, name: str) -> str:
    """One line about one result file:

        step7_mcp: fixed 52/90, model qwen3:8b, started 2026-12-14 20:44

    The file is JSON (UTF-8). The numbers are how many entries of "runs" have "resolved" true, and
    how many entries there are; the model is config["model"]; the start is "started".

    `name` comes from a model, so it can be anything. Accept only a name that list_results() would
    list; for any other, raise ToolError with a message that contains the name and lists the names
    that exist. This also keeps "../secret" from reading a file outside the folder.
    """
    raise NotImplementedError("step 14: write result_summary()")


# ---- the protocol ---------------------------------------------------------------------------
def handle(message: dict, folder: Path) -> dict | None:
    """Answer one message. No reading or writing of streams here, so it can be tested on its own.

    A message without the key "id" is a notification: return None, whatever its method is. (An id
    of 0 is an id: the official SDK starts counting there.)

    Every other message gets {"jsonrpc": "2.0", "id": <the same id>, ...} with either "result" or
    "error", never both:

    - "initialize": result {"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {}},
      "serverInfo": {"name": "handloop-results", "version": "0.1"}}. Give PROTOCOL_VERSION even when
      the client asked for another version: a server answers with a version it supports, and the
      client decides whether it can live with that.
    - "ping": result {}.
    - "tools/list": result {"tools": TOOLS}.
    - "tools/call": run the tool params["name"] with params["arguments"] (which may be missing: {}).
        * It worked: result {"content": [{"type": "text", "text": ...}], "isError": False}.
        * It raised ToolError: the same shape, with the message as the text and "isError": True.
        * "name" is missing from the arguments of result_summary: isError too, with a text that says
          which argument is missing. The model wrote the arguments, so the model can fix them.
        * There is no such tool: error {"code": INVALID_PARAMS, "message": "Unknown tool: <name>"}.
        * Any other exception (a result file that is half written, say): error with code
          INTERNAL_ERROR and the exception as the message. The server must not die of it.
    - Any other method: error {"code": METHOD_NOT_FOUND, "message": "Method not found: <method>"}.
    """
    raise NotImplementedError("step 14: write handle()")


def serve(folder: Path, stdin, stdout) -> None:
    """Read messages from stdin until it ends, one per line, and write each answer to stdout as one
    line, flushed at once. (Without the flush the client waits for an answer that is still in a
    buffer.) Then return: end of input is how a client stops a stdio server.

    - Skip blank lines.
    - When handle() returns None, write nothing.
    - A line that is not JSON: answer with "id": None and error {"code": PARSE_ERROR, "message": ...},
      and carry on with the next line.
    """
    raise NotImplementedError("step 14: write serve()")


def main() -> None:
    """Serve the folder given on the command line, with the real sys.stdin and sys.stdout.

    MCP is UTF-8. On Windows, Python opens the two pipes in the system's code page instead, so
    switch both to "utf-8" first (see reconfigure() of io.TextIOWrapper).
    With no folder, or more than one argument, stop with a usage message: sys.exit("usage: ...").

    Nothing but protocol messages may go to stdout. To debug, print to sys.stderr.
    """
    raise NotImplementedError("step 14: write main()")


if __name__ == "__main__":
    main()
