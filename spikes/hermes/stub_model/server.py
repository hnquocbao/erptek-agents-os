#!/usr/bin/env python3
"""Deterministic stub for an OpenAI-compatible /v1/chat/completions endpoint.

Purpose: prove Hermes wiring (profiles, MCP tool calls, cron, API server) with
no LLM key. It does NOT test model quality.

Behaviour
- If the last message is a tool result -> final text answer quoting the result.
- Else, if the last user message matches a rule in rules.json and the request
  advertises a tool whose name equals / ends with the rule's tool -> tool_calls.
- Else -> a plain canned text answer.
Every request is appended to STUB_LOG (jsonl) for transcripts.
Stdlib only. Port 8700 by default (STUB_PORT).
"""
import json, os, re, sys, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULES_PATH = Path(os.environ.get("STUB_RULES", HERE / "rules.json"))
LOG_PATH = Path(os.environ.get("STUB_LOG", HERE / "requests.jsonl"))
MODEL_NAME = "erptek-stub-1"


def load_rules():
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict))
    return "" if content is None else str(content)


def find_tool(tools, wanted):
    """Return the advertised tool name matching `wanted` (exact or suffix)."""
    names = [(t.get("function") or {}).get("name", "") for t in (tools or [])]
    for n in names:
        if n == wanted:
            return n
    for n in names:
        if n.endswith(wanted):
            return n
    return None


def decide(body, rules=None):
    """Pure function: request body -> assistant message dict."""
    rules = rules if rules is not None else load_rules()
    msgs = body.get("messages", [])
    last = msgs[-1] if msgs else {}
    if last.get("role") == "tool":
        return {"role": "assistant",
                "content": "Theo kết quả công cụ / According to the tool result:\n" + _text(last.get("content"))}
    user = ""
    for m in reversed(msgs):
        if m.get("role") == "user":
            user = _text(m.get("content"))
            break
    for rule in rules:
        mt = re.search(rule["match"], user, re.IGNORECASE | re.DOTALL)
        if not mt:
            continue
        name = find_tool(body.get("tools"), rule["tool"])
        if not name:
            continue
        args = {}
        for k, v in rule.get("args", {}).items():
            args[k] = (v.replace("{user}", user.strip()).replace("{1}", mt.group(1) if mt.groups() else "")
                       if isinstance(v, str) else v)       # non-string args pass through verbatim
        return {"role": "assistant", "content": None, "tool_calls": [{
            "id": "call_" + uuid.uuid4().hex[:12], "type": "function",
            "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}]}
    return {"role": "assistant", "content": "[stub] no rule matched. Echo: " + user[:200]}


def completion(body, msg):
    fin = "tool_calls" if msg.get("tool_calls") else "stop"
    return {"id": "chatcmpl-" + uuid.uuid4().hex[:12], "object": "chat.completion",
            "created": int(time.time()), "model": body.get("model", MODEL_NAME),
            "choices": [{"index": 0, "message": msg, "finish_reason": fin}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


def stream_chunks(body, msg):
    cid, created, model = "chatcmpl-" + uuid.uuid4().hex[:12], int(time.time()), body.get("model", MODEL_NAME)

    def chunk(delta, fin=None):
        return {"id": cid, "object": "chat.completion.chunk", "created": created, "model": model,
                "choices": [{"index": 0, "delta": delta, "finish_reason": fin}]}
    yield chunk({"role": "assistant"})
    if msg.get("tool_calls"):
        for i, tc in enumerate(msg["tool_calls"]):
            yield chunk({"tool_calls": [{"index": i, "id": tc["id"], "type": "function",
                                         "function": tc["function"]}]})
        yield chunk({}, "tool_calls")
    else:
        yield chunk({"content": msg["content"]})
        yield chunk({}, "stop")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        raw = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path in ("/health", "/v1/health"):
            return self._json(200, {"status": "ok", "model": MODEL_NAME})
        if self.path.rstrip("/") == "/v1/models":
            return self._json(200, {"object": "list", "data": [
                {"id": MODEL_NAME, "object": "model", "owned_by": "erptek-stub", "context_length": 131072}]})
        self._json(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if not self.path.rstrip("/").endswith("/chat/completions"):
            return self._json(404, {"error": "not found"})
        msg = decide(body)
        try:
            with LOG_PATH.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": time.time(), "tools": [(t.get('function') or {}).get('name') for t in body.get('tools') or []],
                                    "messages": body.get("messages", [])[-3:], "reply": msg}, ensure_ascii=False) + "\n")
        except OSError:
            pass
        if body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            for c in stream_chunks(body, msg):
                self.wfile.write(b"data: " + json.dumps(c, ensure_ascii=False).encode() + b"\n\n")
            self.wfile.write(b"data: [DONE]\n\n")
            self.close_connection = True
            return
        self._json(200, completion(body, msg))


def main():
    port = int(os.environ.get("STUB_PORT", "8700"))
    srv = ThreadingHTTPServer((os.environ.get("STUB_HOST", "127.0.0.1"), port), Handler)
    print(f"stub model listening on :{port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
