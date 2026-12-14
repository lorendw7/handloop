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

from handloop.tools import TOOL_SPECS, ToolError, Workspace


def server_command(root) -> tuple[list[str], str]:
    """(command, cwd) that start this server for one repository: McpClient(*server_command(repo)).
    cwd is the folder that holds the handloop package, so that "-m handloop.mcp_server" is found."""
    return ([sys.executable, "-m", "handloop.mcp_server", str(root)],
            str(Path(__file__).resolve().parent.parent))


async def _run(ws: Workspace, name: str, arguments: dict | None) -> tuple[str, bool]:
    """(text, is_error) for one call. The tools block (run_tests waits for pytest), so they run in
    a worker thread and the server can still answer pings while a test run is going."""
    try:
        return await anyio.to_thread.run_sync(ws.call_tool, name, arguments or {}), False
    except ToolError as e:
        return str(e), True


def build_server(ws: Workspace) -> Server:
    # The SDK's low-level Server changed in 2.0: 1.x registers handlers with decorators and uses
    # camelCase fields (inputSchema, isError); 2.x takes them in the constructor and uses
    # snake_case (input_schema, is_error). The wire format is the same, so both are supported.
    if hasattr(Server, "list_tools"):
        return _build_server_v1(ws)
    return _build_server_v2(ws)


def _build_server_v1(ws: Workspace) -> Server:
    server = Server("handloop-workspace")

    @server.list_tools()
    async def list_tools() -> list[types.Tool]:
        return [types.Tool(name=s["function"]["name"], description=s["function"]["description"],
                           inputSchema=s["function"]["parameters"]) for s in TOOL_SPECS]

    @server.call_tool(validate_input=False)
    async def call_tool(name: str, arguments: dict) -> types.CallToolResult:
        text, is_error = await _run(ws, name, arguments)
        return types.CallToolResult(content=[types.TextContent(type="text", text=text)], isError=is_error)

    return server


def _build_server_v2(ws: Workspace) -> Server:
    async def on_list_tools(ctx, params) -> types.ListToolsResult:
        return types.ListToolsResult(tools=[
            types.Tool(name=s["function"]["name"], description=s["function"]["description"],
                       input_schema=s["function"]["parameters"]) for s in TOOL_SPECS])

    async def on_call_tool(ctx, params) -> types.CallToolResult:
        text, is_error = await _run(ws, params.name, params.arguments)
        return types.CallToolResult(content=[types.TextContent(type="text", text=text)], is_error=is_error)

    return Server("handloop-workspace", on_list_tools=on_list_tools, on_call_tool=on_call_tool)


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
