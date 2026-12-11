"""Acceptance tests for handloop/ollama.py (step 2). A fake Ollama server on a free local port
answers instead of the real one."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from handloop import ollama

REPLY = {"message": {"role": "assistant", "content": "hi"}, "prompt_eval_count": 7, "eval_count": 3}
SPEC = {"type": "function", "function": {"name": "echo", "description": "Echo.", "parameters": {}}}


@pytest.fixture
def server():
    state = {"status": 200, "path": None, "body": None}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state["path"] = self.path
            state["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            data = json.dumps(REPLY if state["status"] == 200 else {"error": "boom"}).encode()
            self.send_response(state["status"])
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    state["url"] = f"http://127.0.0.1:{httpd.server_port}"
    yield state
    httpd.shutdown()


def test_posts_to_api_chat_with_the_shared_settings(server):
    messages = [{"role": "user", "content": "hi"}]
    ollama.chat(messages, [SPEC], model="m", base_url=server["url"])
    body = server["body"]
    assert server["path"] == "/api/chat"
    assert body["model"] == "m"
    assert body["messages"] == messages
    assert body["tools"] == [SPEC]
    assert body["stream"] is False
    assert body["think"] is True
    assert body["options"] == {"temperature": 0, "num_ctx": 16384}


def test_think_and_context_can_be_changed(server):
    ollama.chat([], [], base_url=server["url"], think=False, num_ctx=4096)
    assert server["body"]["think"] is False
    assert server["body"]["options"]["num_ctx"] == 4096


def test_returns_the_parsed_reply(server):
    assert ollama.chat([], [], base_url=server["url"]) == REPLY


def test_http_error_raises(server):
    server["status"] = 500
    with pytest.raises(RuntimeError) as caught:
        ollama.chat([], [], base_url=server["url"])
    assert not isinstance(caught.value, NotImplementedError)  # a subclass of RuntimeError
