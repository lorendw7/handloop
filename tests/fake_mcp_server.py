"""A tiny MCP-like server for tests/test_mcp_client.py, written by the assistant. It checks what a
real server may not: the order of the handshake, and that the client copes with lines that are not
the answer it is waiting for.

- Every request other than "initialize" gets a JSON-RPC error until "notifications/initialized"
  has arrived.
- Before every answer it writes a log notification (a line with no "id").
- tools/call "echo" returns its text; "fail" returns isError; "boom" answers with a JSON-RPC error;
  "die" exits without answering.
"""
import json
import sys

TOOLS = [{"name": "echo", "description": "Echo.", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}}},
         {"name": "plain", "inputSchema": {"type": "object", "properties": {}}}]


def send(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def main():
    initialized = False
    for line in sys.stdin:
        msg = json.loads(line)
        method, mid = msg.get("method"), msg.get("id")
        if method == "notifications/initialized":
            initialized = True
            continue
        if mid is None:
            continue
        send({"jsonrpc": "2.0", "method": "notifications/message", "params": {"level": "info", "data": "working"}})
        if method == "initialize":
            result = {"protocolVersion": msg["params"]["protocolVersion"], "capabilities": {"tools": {}},
                      "serverInfo": {"name": "fake", "version": "0"}}
        elif not initialized:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32002, "message": "not initialized"}})
            continue
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            name, args = msg["params"]["name"], msg["params"].get("arguments") or {}
            if name == "echo":
                result = {"content": [{"type": "text", "text": args["text"]}, {"type": "text", "text": "second part"}]}
            elif name == "fail":
                result = {"content": [{"type": "text", "text": "it went wrong"}], "isError": True}
            elif name == "die":
                return
            else:
                send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"Unknown tool: {name}"}})
                continue
        else:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "Method not found"}})
            continue
        send({"jsonrpc": "2.0", "id": mid, "result": result})


if __name__ == "__main__":
    main()
