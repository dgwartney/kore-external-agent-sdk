"""
Unit tests targeting SDK internals: AgentLogger, RequestLoggingMiddleware,
AgentRouter exception path, and AgentRequest input coercion.
"""
import logging
import unittest.mock as mock

import pytest
from fastapi.testclient import TestClient

from kore_external_agent_sdk.logger import AgentLogger
from app import app, key_store

# Inject a test API key so auth middleware allows requests in these unit tests.
_TEST_KEY = "test-key"
key_store._cache["/agents/echo"] = _TEST_KEY

client = TestClient(app, headers={"X-API-Key": _TEST_KEY})

VALID_PAYLOAD = {
    "sessionIdentity": [
        {"type": "sessionReference", "value": "sess-abc123"},
        {"type": "userReference",    "value": "user-xyz789"},
    ],
    "input": {"type": "text", "content": "Hello agent"},
}


# ── AgentLogger ───────────────────────────────────────────────────────────────

def test_logger_info_appears_in_stderr(capsys):
    logger = AgentLogger(name="test_info", level=logging.INFO)
    logger.info("hello world", key="val")
    captured = capsys.readouterr()
    assert "hello world" in captured.err
    assert "key=val" in captured.err


def test_logger_debug_suppressed_at_info_level(capsys):
    logger = AgentLogger(name="test_debug_suppressed", level=logging.INFO)
    logger.debug("should not appear", secret="x")
    captured = capsys.readouterr()
    assert "should not appear" not in captured.err


def test_logger_debug_appears_at_debug_level(capsys):
    logger = AgentLogger(name="test_debug_visible", level=logging.DEBUG)
    logger.debug("debug message", foo="bar")
    captured = capsys.readouterr()
    assert "debug message" in captured.err
    assert "foo=bar" in captured.err


def test_logger_warning_output(capsys):
    logger = AgentLogger(name="test_warning", level=logging.WARNING)
    logger.warning("watch out", code=42)
    captured = capsys.readouterr()
    assert "watch out" in captured.err
    assert "code=42" in captured.err


def test_logger_error_output(capsys):
    logger = AgentLogger(name="test_error", level=logging.ERROR)
    logger.error("something broke", reason="disk full")
    captured = capsys.readouterr()
    assert "something broke" in captured.err
    assert "reason=disk full" in captured.err


def test_logger_no_extra_kwargs(capsys):
    logger = AgentLogger(name="test_no_extra", level=logging.INFO)
    logger.info("plain message")
    captured = capsys.readouterr()
    assert "plain message" in captured.err
    # No trailing space or spurious k=v
    assert "plain message =" not in captured.err


def test_logger_no_duplicate_handlers():
    # Constructing two instances with the same name must not double-add handlers.
    AgentLogger(name="test_dedup", level=logging.INFO)
    AgentLogger(name="test_dedup", level=logging.INFO)
    underlying = logging.getLogger("test_dedup")
    assert len(underlying.handlers) == 1


# ── RequestLoggingMiddleware ───────────────────────────────────────────────────

def test_middleware_request_without_body(capsys):
    # A GET with no body should NOT log a "Request body" line.
    r = client.get("/docs")
    captured = capsys.readouterr()
    assert "Request body" not in captured.err


def test_middleware_unknown_client_ip():
    # When request.client is None the middleware should log client_ip=unknown.
    # Mock the logger.info method directly (the logging StreamHandler holds a
    # reference to the original sys.stderr created before pytest patches it,
    # so capsys cannot intercept the output).
    from app import logger as app_logger

    with mock.patch.object(app_logger, "info") as mock_info:
        with mock.patch(
            "starlette.requests.Request.client",
            new_callable=mock.PropertyMock,
            return_value=None,
        ):
            client.post("/agents/echo", json=VALID_PAYLOAD)

    # Find the "Request started" call and verify client_ip was "unknown".
    started_calls = [c for c in mock_info.call_args_list if c[0][0] == "Request started"]
    assert started_calls, "Logger.info never called with 'Request started'"
    assert started_calls[0][1]["client_ip"] == "unknown"


# ── AgentRouter exception path ────────────────────────────────────────────────

def test_unexpected_exception_returns_500():
    # Patch uuid.uuid4 inside the router module to raise RuntimeError after
    # sessionIdentity validation passes (the 1st uuid4 call = message_id).
    # Use raise_server_exceptions=False so the TestClient converts the 500
    # into an HTTP response rather than propagating the exception.
    no_raise_client = TestClient(app, raise_server_exceptions=False, headers={"X-API-Key": _TEST_KEY})

    with mock.patch(
        "kore_external_agent_sdk.router.uuid.uuid4",
        side_effect=RuntimeError("boom"),
    ):
        r = no_raise_client.post("/agents/echo", json=VALID_PAYLOAD)

    assert r.status_code == 500


# ── Input coercion ────────────────────────────────────────────────────────────

def test_input_as_array_accepted():
    payload = {
        **VALID_PAYLOAD,
        "input": [{"type": "text", "content": "hi"}],
    }
    r = client.post("/agents/echo", json=payload)
    assert r.status_code == 200
