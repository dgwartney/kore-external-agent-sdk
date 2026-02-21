"""
Unit and integration tests for BaseAgentHandler and the multi-agent AgentRouter.
"""
import logging
import unittest.mock as mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from examples.echo_agent import EchoAgentHandler
from kore_external_agent_sdk import AgentLogger, AgentRouter, BaseAgentHandler
from kore_external_agent_sdk.models import (
    AgentRequest,
    AgentResponse,
    OutputItem,
    SessionInfo,
    SessionInfoOutput,
)

# ── Shared test fixtures ───────────────────────────────────────────────────────

VALID_PAYLOAD = {
    "sessionIdentity": [
        {"type": "sessionReference", "value": "sess-abc123"},
        {"type": "userReference",    "value": "user-xyz789"},
    ],
    "input": {"type": "text", "content": "Hello agent"},
}


def _make_pre_response() -> AgentResponse:
    """Return a minimal pre-populated AgentResponse for unit tests."""
    return AgentResponse(
        messageId="msg-abc123",
        output=[],
        debug=[],
        sessionInfo=SessionInfo(
            status="idle",
            conversationState="ACTIVE",
            userReference="user-xyz789",
            sessionReference="sess-abc123",
            userId="uid00001",
            sessionId="sid00001",
            runId="run00001",
            appId="app-001",
            output=SessionInfoOutput(type="text", content=""),
        ),
    )


def _make_agent_request() -> AgentRequest:
    """Return a minimal AgentRequest for unit tests."""
    return AgentRequest(**VALID_PAYLOAD)


# ── BaseAgentHandler abstract contract ────────────────────────────────────────

def test_base_agent_handler_is_abstract():
    """Instantiating BaseAgentHandler directly must raise TypeError."""
    with pytest.raises(TypeError):
        BaseAgentHandler()  # type: ignore[abstract]


def test_handler_has_logger_at_construction():
    """The handler must have a logger attribute set before register() is called."""
    handler = EchoAgentHandler()
    assert hasattr(handler, "logger")
    assert handler.logger is not None


def test_handler_logger_named_after_class():
    """The construction-time logger name equals the concrete subclass name."""
    handler = EchoAgentHandler()
    assert handler.logger._logger.name == "EchoAgentHandler"


# ── EchoAgentHandler.process ──────────────────────────────────────────────────

async def test_echo_handler_process_returns_content():
    """process() sets output to the input content."""
    handler = EchoAgentHandler()
    request = _make_agent_request()
    response = _make_pre_response()
    result = await handler.process(request, response)
    assert result.output[0].content == "Hello agent"


async def test_echo_handler_process_empty_string():
    """process() handles empty string input without error."""
    handler = EchoAgentHandler()
    payload = {
        "sessionIdentity": [
            {"type": "sessionReference", "value": "s"},
            {"type": "userReference",    "value": "u"},
        ],
        "input": {"type": "text", "content": ""},
    }
    request = AgentRequest(**payload)
    response = _make_pre_response()
    result = await handler.process(request, response)
    assert result.output[0].content == ""


# ── get_debug_thoughts ────────────────────────────────────────────────────────

def test_echo_handler_get_debug_thoughts_returns_list():
    """get_debug_thoughts() returns a non-empty list."""
    handler = EchoAgentHandler()
    thoughts = handler.get_debug_thoughts("some content")
    assert isinstance(thoughts, list)
    assert len(thoughts) > 0


def test_echo_handler_get_debug_thoughts_default_content():
    """Default thoughts contain the two expected strings."""
    handler = EchoAgentHandler()
    thoughts = handler.get_debug_thoughts("query")
    contents = [t.content for t in thoughts]
    assert "Analyzing the query..." in contents
    assert "Processing data..." in contents


def test_echo_handler_get_debug_thoughts_all_type_thought():
    """All returned DebugItems have type == 'thought'."""
    handler = EchoAgentHandler()
    thoughts = handler.get_debug_thoughts("x")
    assert all(t.type == "thought" for t in thoughts)


# ── on_startup / on_shutdown ──────────────────────────────────────────────────

async def test_echo_handler_on_startup_logs_class_name():
    """Default on_startup logs an INFO message containing the class name."""
    handler = EchoAgentHandler()
    with mock.patch.object(handler.logger, "info") as mock_info:
        await handler.on_startup()
    mock_info.assert_called_once()
    assert "EchoAgentHandler" in mock_info.call_args[0][0]


async def test_echo_handler_on_shutdown_logs_class_name():
    """Default on_shutdown logs an INFO message containing the class name."""
    handler = EchoAgentHandler()
    with mock.patch.object(handler.logger, "info") as mock_info:
        await handler.on_shutdown()
    mock_info.assert_called_once()
    assert "EchoAgentHandler" in mock_info.call_args[0][0]


# ── AgentRouter.register ──────────────────────────────────────────────────────

def test_router_register_raises_type_error_for_non_handler():
    """register() must raise TypeError when passed a non-handler object."""
    app = FastAPI()
    logger = AgentLogger(name="test_router_type_error", level=logging.INFO)
    router = AgentRouter(app, logger)
    with pytest.raises(TypeError, match="BaseAgentHandler"):
        router.register("bad", object())  # type: ignore[arg-type]


def test_router_register_replaces_handler_logger():
    """After register(), the handler's logger is named after the registration name."""
    app = FastAPI()
    logger = AgentLogger(name="test_router_logger", level=logging.INFO)
    router = AgentRouter(app, logger)
    handler = EchoAgentHandler()
    assert handler.logger._logger.name == "EchoAgentHandler"
    router.register("myagent", handler)
    assert handler.logger._logger.name == "myagent"


# ── startup / shutdown delegation ────────────────────────────────────────────

async def test_router_startup_calls_handler_on_startup():
    """startup() calls on_startup() on each registered handler."""
    app = FastAPI()
    logger = AgentLogger(name="test_startup", level=logging.INFO)
    router = AgentRouter(app, logger)
    handler = EchoAgentHandler()
    router.register("echo", handler)

    with mock.patch.object(handler, "on_startup", wraps=handler.on_startup) as mock_startup:
        await router.startup()
        mock_startup.assert_called_once()


async def test_router_shutdown_calls_handler_on_shutdown():
    """shutdown() calls on_shutdown() on each registered handler."""
    app = FastAPI()
    logger = AgentLogger(name="test_shutdown", level=logging.INFO)
    router = AgentRouter(app, logger)
    handler = EchoAgentHandler()
    router.register("echo", handler)

    with mock.patch.object(handler, "on_shutdown", wraps=handler.on_shutdown) as mock_shutdown:
        await router.shutdown()
        mock_shutdown.assert_called_once()


# ── Integration tests ─────────────────────────────────────────────────────────

@pytest.fixture
def echo_client():
    """Fresh FastAPI app + TestClient with a single echo agent registered."""
    _app = FastAPI()
    _logger = AgentLogger(name="test_echo_integration", level=logging.INFO)
    _router = AgentRouter(_app, _logger)
    _router.register("echo", EchoAgentHandler())
    return TestClient(_app)


def test_integration_post_returns_200(echo_client):
    """POST /agents/echo returns 200 for a valid payload."""
    r = echo_client.post("/agents/echo", json=VALID_PAYLOAD)
    assert r.status_code == 200


def test_integration_output_echoes_input(echo_client):
    """The echo agent returns the exact input content in output[0].content."""
    r = echo_client.post("/agents/echo", json=VALID_PAYLOAD)
    assert r.json()["output"][0]["content"] == "Hello agent"


def test_integration_multiple_agents_on_same_app():
    """Two different agents can be registered on the same FastAPI app."""

    class UpperAgent(BaseAgentHandler):
        async def process(
            self, request: AgentRequest, response: AgentResponse
        ) -> AgentResponse:
            response.output = [
                OutputItem(type="text", content=request.input[0].content.upper())
            ]
            return response

    _app = FastAPI()
    _logger = AgentLogger(name="test_multi", level=logging.INFO)
    _router = AgentRouter(_app, _logger)
    _router.register("echo", EchoAgentHandler())
    _router.register("upper", UpperAgent())
    c = TestClient(_app)

    echo_r = c.post("/agents/echo", json=VALID_PAYLOAD)
    upper_r = c.post("/agents/upper", json=VALID_PAYLOAD)

    assert echo_r.status_code == 200
    assert upper_r.status_code == 200
    assert echo_r.json()["output"][0]["content"] == "Hello agent"
    assert upper_r.json()["output"][0]["content"] == "HELLO AGENT"
