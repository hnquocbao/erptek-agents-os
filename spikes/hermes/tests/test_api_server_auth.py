"""Hermes OpenAI-compatible API server (what Paperclip's hermes_gateway adapter calls)."""
import json
import pytest
from conftest import API_URL, STAFF, env_file, http

pytestmark = pytest.mark.live
Q = "Đại lý có được trả lại hàng chưa mở không?"
BODY = {"model": STAFF, "messages": [{"role": "user", "content": Q}]}


def test_health_is_open():
    code, body = http("GET", API_URL + "/health")
    assert code == 200 and json.loads(body)["status"] == "ok"


def test_unauthenticated_refused():
    for path, body in (("/v1/chat/completions", BODY), ("/v1/runs", {"input": "x"})):
        code, _ = http("POST", API_URL + path, body)
        assert code == 401, path
    assert http("GET", API_URL + "/v1/models")[0] == 401


def test_wrong_key_refused():
    code, _ = http("POST", API_URL + "/v1/chat/completions", BODY, {"Authorization": "Bearer nope"})
    assert code == 401


def test_authenticated_chat_returns_cited_answer():
    key = env_file(STAFF)["API_SERVER_KEY"]
    code, body = http("POST", API_URL + "/v1/chat/completions", BODY, {"Authorization": f"Bearer {key}"})
    assert code == 200
    assert "LEG-02 · Hợp đồng đại lý v4 · §7.2" in json.loads(body)["choices"][0]["message"]["content"]


def test_capabilities_advertises_runs_sse_stop():
    key = env_file(STAFF)["API_SERVER_KEY"]
    code, body = http("GET", API_URL + "/v1/capabilities", headers={"Authorization": f"Bearer {key}"})
    f = json.loads(body)["features"]
    assert code == 200 and f["run_submission"] and f["run_events_sse"] and f["run_stop"]
