"""Stub model: pure-logic tests (no server) + live HTTP tests (marked live)."""
import importlib.util, json
from pathlib import Path
import pytest
from conftest import SPIKE, STUB_URL, http

spec = importlib.util.spec_from_file_location("stub_server", SPIKE / "stub_model" / "server.py")
stub = importlib.util.module_from_spec(spec); spec.loader.exec_module(stub)

RULES = json.loads((SPIKE / "stub_model" / "rules.json").read_text(encoding="utf-8"))
TOOLS = [{"type": "function", "function": {"name": "mcp__kb__kb_search", "parameters": {}}},
         {"type": "function", "function": {"name": "terminal", "parameters": {}}}]
Q = "Đại lý có được trả lại hàng chưa mở không?"


def test_tool_call_on_matching_user_message():
    m = stub.decide({"messages": [{"role": "user", "content": Q}], "tools": TOOLS}, RULES)
    tc = m["tool_calls"][0]["function"]
    assert tc["name"] == "mcp__kb__kb_search"          # suffix match on the MCP-prefixed name
    assert json.loads(tc["arguments"])["query"] == Q


def test_final_answer_quotes_tool_result():
    msgs = [{"role": "user", "content": Q}, {"role": "assistant", "content": None, "tool_calls": []},
            {"role": "tool", "content": "ANSWER X\nSource: LEG-02 · §7.2"}]
    m = stub.decide({"messages": msgs, "tools": TOOLS}, RULES)
    assert "tool_calls" not in m and "LEG-02 · §7.2" in m["content"]


def test_no_tool_call_when_tool_not_advertised():
    m = stub.decide({"messages": [{"role": "user", "content": Q}], "tools": []}, RULES)
    assert "tool_calls" not in m and "no rule matched" in m["content"]


def test_env_probe_rule_builds_terminal_command():
    m = stub.decide({"messages": [{"role": "user", "content": "PROBE_ENV MY_VAR"}], "tools": TOOLS}, RULES)
    args = json.loads(m["tool_calls"][0]["function"]["arguments"])
    assert m["tool_calls"][0]["function"]["name"] == "terminal" and "MY_VAR" in args["command"]


def test_cron_prompt_maps_to_fixed_query():
    body = {"messages": [{"role": "user", "content": "[cron preamble ...]\n\nSummarise new KB items"}], "tools": TOOLS}
    m = stub.decide(body, RULES)
    assert json.loads(m["tool_calls"][0]["function"]["arguments"])["query"] == "new items"


def test_stream_chunks_end_with_finish_reason():
    msg = stub.decide({"messages": [{"role": "user", "content": Q}], "tools": TOOLS}, RULES)
    chunks = list(stub.stream_chunks({}, msg))
    assert chunks[-1]["choices"][0]["finish_reason"] == "tool_calls"


@pytest.mark.live
def test_live_models_and_completion():
    code, body = http("GET", STUB_URL + "/v1/models")
    assert code == 200 and json.loads(body)["data"][0]["id"] == stub.MODEL_NAME
    code, body = http("POST", STUB_URL + "/v1/chat/completions",
                      {"model": "x", "messages": [{"role": "user", "content": Q}], "tools": TOOLS})
    ch = json.loads(body)["choices"][0]
    assert ch["finish_reason"] == "tool_calls"
