"""An MCP client over stdio, with the standard library only.

YOU WRITE THIS FILE BY HAND (see docs/guide.zh.md, step 7). The assistant does not write code here.

It starts an MCP server as a child process and talks JSON-RPC 2.0 to it: one JSON object per line,
requests written to the server's stdin, answers read from its stdout. It gives loop.run() the two
things it needs: tool_specs and call_tool(name, arguments).

    with McpClient(*server_command(repo)) as client:       # server_command is in mcp_server.py
        loop.run(..., tool_specs=client.tool_specs, call_tool=client.call_tool)

No `mcp` package here: the point of this step is to see what is on the wire. The server on the
other side (handloop/mcp_server.py, written by the assistant) uses the official SDK, so if your
client works with it, it speaks the real protocol.
"""
import subprocess, json

from handloop.tools import ToolError  # noqa: F401 - call_tool() raises it

PROTOCOL_VERSION = "2025-06-18"


def to_tool_spec(tool: dict) -> dict:
    """One entry of a tools/list result in the shape Ollama takes.

    MCP gives   {"name": ..., "description": ..., "inputSchema": {JSON Schema}}
    Ollama wants {"type": "function", "function": {"name": ..., "description": ..., "parameters": {JSON Schema}}}
    "description" may be missing in MCP; use "" then.
    """
    return {"type": "function",
            "function": {"name": tool.get("name"),
                         "description": tool.get("description", ""),
                         "parameters": tool.get("inputSchema", {}),}}


class McpClient:
    """One MCP server, started over stdio.

    :param command: the program and its arguments, like [sys.executable, "-m", "handloop.mcp_server", "repo"].
    :param cwd: the folder to start it in, or None.

    Attributes the tests read:
        process      the subprocess.Popen object (None before start())
        tool_specs   the server's tools in Ollama's shape, filled by start()
    """

    def __init__(self, command: list[str], cwd: str | None = None):
        self.command, self.cwd = command, cwd
        self.process = None
        self.tool_specs: list[dict] = []
        self.next_id = 0

    def _request(self, method, params):
        self.next_id += 1
        rid = self.next_id
        msg = {
            "jsonrpc": "2.0",
            "id": rid,
            "method": method,
            "params": params,
        }
        msg2 = json.dumps(msg) + "\n"
        self.process.stdin.write(msg2)

        self.process.stdin.flush()
        while True:
            reply = self.process.stdout.readline()
            if reply == "":
                raise RuntimeError("service closed output")
            data = json.loads(reply)
            if data.get("id") != rid:
                continue
            if data.get("error"):
                raise RuntimeError(data.get("error").get("message"))
            return data["result"]

    def _notify(self, method):
        msg_dict = {
            "jsonrpc": "2.0",
            "method": method
        }
        msg = json.dumps(msg_dict) + "\n"
        self.process.stdin.write(msg)
        self.process.stdin.flush()

    def start(self) -> None:
        """Start the server and do the handshake.

        1. Start the process with stdin and stdout as pipes, text mode, encoding "utf-8".
        2. Send the request "initialize" with params
               {"protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                "clientInfo": {"name": "handloop", "version": "0.1"}}
           and read its answer.
        3. Send the notification "notifications/initialized" (no id, no answer). A server may refuse
           every other request until it has received this.
        4. Send the request "tools/list" and fill self.tool_specs from result["tools"].

        A request is  {"jsonrpc": "2.0", "id": <a new number each time>, "method": ..., "params": {...}}
        written as one line and flushed. Its answer is the line with the same "id"; it has either
        "result" or "error". The server may write other lines first (notifications such as log
        messages, which have no "id"): skip them. An answer with "error" raises
        RuntimeError(error["message"]). If the server closes its stdout before the answer comes,
        raise RuntimeError too.
        """
        self.process = subprocess.Popen(self.command,
                                        stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE,
                                        text=True, encoding="utf-8", cwd=self.cwd)
        result = self._request(
            "initialize",  {"protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                "clientInfo": {"name": "handloop", "version": "0.1"}})
        self._notify("notifications/initialized")
        listed = self._request("tools/list", {})
        self.tool_specs = [to_tool_spec(tool) for tool in listed["tools"]]

    def call_tool(self, name: str, arguments: dict) -> str:
        """Run one tool: the request "tools/call" with params {"name": name, "arguments": arguments}.

        The result is {"content": [{"type": "text", "text": ...}, ...], "isError": bool}.
        Join the "text" of the text items with "\\n".
        - isError false or missing: return that text.
        - isError true: the tool ran and failed (file not found, old_text not found, ...). Raise
          ToolError(text): this is the kind of error the model should read and react to.
        - An answer with "error" (a JSON-RPC error): raise RuntimeError, as in start(). This is a
          broken request or a broken server, not something the model can fix.
        """
        result = self._request(
            "tools/call", {"name": name, "arguments": arguments})
        listed = [item["text"] for item in result["content"] if item["type"] == "text"]
        text = "\n".join(listed)
        if result.get("isError"):
            raise ToolError(text)
        return text
    
    def close(self) -> None:
        """Stop the server: close its stdin (an MCP stdio server exits when its input ends), wait a
        few seconds, and kill it if it is still there. Calling close() twice, or before start(),
        must not fail."""
        if self.process is None:
            return
        self.process.stdin.close()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()


    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.close()
