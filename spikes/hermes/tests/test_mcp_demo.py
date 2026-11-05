"""kb_search MCP demo: logic tests + a real stdio JSON-RPC round trip (needs the `mcp` package)."""
import importlib.util, json, subprocess, sys
import pytest
from conftest import SPIKE, HERMES_VENV

SERVER = SPIKE / "mcp_demo" / "server.py"
Q = "Đại lý có được trả lại hàng chưa mở không?"
CITE = "LEG-02 · Hợp đồng đại lý v4 · §7.2"


def _py():
    p = HERMES_VENV / "bin" / "python"
    return str(p) if p.exists() else sys.executable


def test_logic_import_free():
    # logic lives in plain functions; load module only if `mcp` is importable in this interpreter
    pytest.importorskip("mcp")
    spec = importlib.util.spec_from_file_location("kb_demo", SERVER)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    r = m.search(Q)
    assert r["found"] and r["source"] == CITE
    assert m.search("unopened goods return?")["source"] == CITE      # English key
    assert not m.search("thời tiết hôm nay")["found"]


def _rpc(proc, obj):
    proc.stdin.write(json.dumps(obj) + "\n"); proc.stdin.flush()


def _read(proc, want_id):
    while True:
        line = proc.stdout.readline()
        assert line, "server closed stdout: " + proc.stderr.read()
        msg = json.loads(line)
        if msg.get("id") == want_id:
            return msg


def test_stdio_round_trip():
    proc = subprocess.Popen([_py(), str(SERVER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        _rpc(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}})
        _read(proc, 1)
        _rpc(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        _rpc(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tools = _read(proc, 2)["result"]["tools"]
        assert [t["name"] for t in tools] == ["kb_search"]
        _rpc(proc, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                    "params": {"name": "kb_search", "arguments": {"query": Q}}})
        text = _read(proc, 3)["result"]["content"][0]["text"]
        assert CITE in text
    finally:
        proc.kill()
