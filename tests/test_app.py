"""
Test suite for Agent API.
Run with:  uv run pytest -v
"""
import pytest
from fastapi.testclient import TestClient
from app import app, key_store

# Inject a test API key into the in-process cache so the auth middleware
# allows requests without requiring the real agent_api.db file to exist.
_TEST_KEY = "test-key"
key_store._cache["/agents/echo"] = _TEST_KEY

client = TestClient(app, headers={"X-API-Key": _TEST_KEY})

# ── Shared fixture payload ────────────────────────────────────────────────────

VALID_PAYLOAD = {
    "sessionIdentity": [
        {"type": "sessionReference", "value": "sess-abc123"},
        {"type": "userReference",    "value": "user-xyz789"},
    ],
    "input": {"type": "text", "content": "Hello agent"},
}


# ── Happy path ────────────────────────────────────────────────────────────────

def test_post_returns_200():
    r = client.post("/agents/echo", json=VALID_PAYLOAD)
    assert r.status_code == 200


def test_response_has_all_top_level_fields():
    body = client.post("/agents/echo", json=VALID_PAYLOAD).json()
    for field in ("messageId", "output", "debug", "sessionInfo"):
        assert field in body, f"Missing field: {field}"


def test_message_id_prefix():
    body = client.post("/agents/echo", json=VALID_PAYLOAD).json()
    assert body["messageId"].startswith("msg-")


def test_output_reflects_input_content():
    body = client.post("/agents/echo", json=VALID_PAYLOAD).json()
    assert "Hello agent" in body["output"][0]["content"]


def test_output_type_is_text():
    body = client.post("/agents/echo", json=VALID_PAYLOAD).json()
    assert body["output"][0]["type"] == "text"


def test_session_info_references_match():
    body = client.post("/agents/echo", json=VALID_PAYLOAD).json()
    si = body["sessionInfo"]
    assert si["sessionReference"] == "sess-abc123"
    assert si["userReference"]    == "user-xyz789"


def test_session_info_status_and_state():
    body = client.post("/agents/echo", json=VALID_PAYLOAD).json()
    si = body["sessionInfo"]
    assert si["status"]            == "idle"
    assert si["conversationState"] == "ACTIVE"


def test_session_info_has_generated_ids():
    body = client.post("/agents/echo", json=VALID_PAYLOAD).json()
    si = body["sessionInfo"]
    for field in ("userId", "sessionId", "runId", "appId"):
        assert field in si and si[field], f"Missing or empty field: {field}"


def test_session_info_output_mirrors_output():
    body = client.post("/agents/echo", json=VALID_PAYLOAD).json()
    assert body["sessionInfo"]["output"]["content"] == body["output"][0]["content"]


# ── Debug mode behaviour ──────────────────────────────────────────────────────

def test_debug_empty_when_omitted():
    body = client.post("/agents/echo", json=VALID_PAYLOAD).json()
    assert body["debug"] == []


def test_debug_empty_when_mode_is_no():
    payload = {**VALID_PAYLOAD, "debug": {"enable": "true", "debugMode": "no"}}
    body = client.post("/agents/echo", json=payload).json()
    assert body["debug"] == []


@pytest.mark.parametrize("mode", ["full", "thoughts"])
def test_debug_thoughts_populated(mode):
    payload = {**VALID_PAYLOAD, "debug": {"enable": "true", "debugMode": mode}}
    body = client.post("/agents/echo", json=payload).json()
    assert len(body["debug"]) == 2
    assert all(t["type"] == "thought" for t in body["debug"])


def test_debug_thought_content_values():
    payload = {**VALID_PAYLOAD, "debug": {"debugMode": "thoughts"}}
    body = client.post("/agents/echo", json=payload).json()
    contents = [t["content"] for t in body["debug"]]
    assert "Analyzing the query..." in contents
    assert "Processing data..."    in contents


# ── Optional stream field ─────────────────────────────────────────────────────

@pytest.mark.parametrize("mode", ["tokens", "messages"])
def test_stream_field_accepted(mode):
    payload = {**VALID_PAYLOAD, "stream": {"enable": "true", "streamMode": mode}}
    assert client.post("/agents/echo", json=payload).status_code == 200


# ── Validation errors (422) ───────────────────────────────────────────────────

def test_empty_body_returns_422():
    assert client.post("/agents/echo", json={}).status_code == 422


def test_missing_session_identity_returns_422():
    payload = {k: v for k, v in VALID_PAYLOAD.items() if k != "sessionIdentity"}
    assert client.post("/agents/echo", json=payload).status_code == 422


def test_missing_input_returns_422():
    payload = {k: v for k, v in VALID_PAYLOAD.items() if k != "input"}
    assert client.post("/agents/echo", json=payload).status_code == 422


def test_invalid_input_type_returns_422():
    payload = {**VALID_PAYLOAD, "input": {"type": "audio", "content": "hey"}}
    assert client.post("/agents/echo", json=payload).status_code == 422


def test_invalid_debug_mode_returns_422():
    payload = {**VALID_PAYLOAD, "debug": {"debugMode": "verbose"}}
    assert client.post("/agents/echo", json=payload).status_code == 422


def test_invalid_stream_mode_returns_422():
    payload = {**VALID_PAYLOAD, "stream": {"streamMode": "chunked"}}
    assert client.post("/agents/echo", json=payload).status_code == 422


def test_missing_user_reference_returns_422():
    payload = {
        **VALID_PAYLOAD,
        "sessionIdentity": [{"type": "sessionReference", "value": "sess-only"}],
    }
    assert client.post("/agents/echo", json=payload).status_code == 422


def test_missing_session_reference_returns_422():
    payload = {
        **VALID_PAYLOAD,
        "sessionIdentity": [{"type": "userReference", "value": "user-only"}],
    }
    assert client.post("/agents/echo", json=payload).status_code == 422


def test_invalid_session_identity_type_returns_422():
    payload = {
        **VALID_PAYLOAD,
        "sessionIdentity": [
            {"type": "unknownType", "value": "val"},
            {"type": "userReference", "value": "u"},
        ],
    }
    assert client.post("/agents/echo", json=payload).status_code == 422
