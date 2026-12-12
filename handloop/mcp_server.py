"""The workspace tools as an MCP server over stdio.

    python -m handloop.mcp_server path/to/repo

Written by the AI assistant. Any MCP client (the hand-written one in mcp_client.py, Claude Desktop,
Cursor, the LangChain MCP adapters) can start this and get list_files, read_file, search_code,
edit_file and run_tests for that one repository. The schemas are the ones in tools.TOOL_SPECS, so
a model sees exactly the same tools whether they are called directly or through MCP.

The low-level Server is used instead of FastMCP for two reasons: the schemas are passed through
unchanged, and input validation is left to Workspace.call_tool, whose error messages are written
for the model. A ToolError becomes a result with isError set, which is how MCP reports a tool
failure that the model should see (a protocol error is for a broken request instead).
"""
import sys
from pathlib import Path

import anyio
import mcp.types as types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from handloop.tools import TOOL_SPECS, Workspace


def server_command(root) -> tuple[list[str], str]:
    """(command, cwd) that start this server for one repository: McpClient(*server_command(repo)).
    cwd is the folder that holds the handloop package, so that "-m handloop.mcp_server" is found."""
    return ([sys.executable, "-m", "handloop.mcp_server", str(root)],
            str(Path(__file__).resolve().parent.parent))


def build_server(ws: Workspace) -> Server:
    server = Server("handloop-workspace")

    @server.list_tools()
    async def list_tools() -> list[types.Tool]:
        return [types.Tool(name=s["function"]["name"], description=s["function"]["description"],
                           inputSchema=s["function"]["parameters"]) for s in TOOL_SPECS]

    @server.call_tool(validate_input=False)
    async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
        # The tools block (run_tests waits for pytest), so they run in a worker thread and the
        # server can still answer pings while a test run is going.
        text = await anyio.to_thread.run_sync(ws.call_tool, name, arguments or {})
        return [types.TextContent(type="text", text=text)]

    return server


async def serve(root: str) -> None:
    server = build_server(Workspace(root))
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: python -m handloop.mcp_server <repository folder>")
    anyio.run(serve, sys.argv[1])


if __name__ == "__main__":
    main()
