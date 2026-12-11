

"""Call the model on the local Ollama server.

YOU WRITE THIS FILE BY HAND (see docs/guide.zh.md, step 2). The assistant does not write code here.
"""

import json
import urllib.request
import urllib.error


DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_MODEL = "qwen3:8b"
DEFAULT_NUM_CTX = 16384


def chat(messages: list[dict], tools: list[dict], *, model: str = DEFAULT_MODEL,
         base_url: str = DEFAULT_BASE_URL, think: bool = True, num_ctx: int = DEFAULT_NUM_CTX,
         timeout: float = 300) -> dict:
    """Send one chat request to Ollama and return its JSON reply as a dict.

    Request: POST {base_url}/api/chat with this JSON body:
        {"model": model, "messages": messages, "tools": tools, "stream": False, "think": think,
         "options": {"temperature": 0, "num_ctx": num_ctx}}
    The LangGraph version is run with the same settings, so the comparison is fair.

    Reply: the parsed JSON, a dict with "message" (role, content, maybe "thinking" and
    "tool_calls"), "prompt_eval_count" (tokens in the prompt) and "eval_count" (tokens generated).

    Raise RuntimeError when the server answers with an HTTP error status.
    """
    body = {"model": model, "messages": messages, "tools": tools, "stream": False, "think": think,
                       "options": {"temperature": 0, "num_ctx": num_ctx}}
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/api/chat",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")
        raise RuntimeError(f"Ollama returned HTTP {e.code}: {detail}") from e


