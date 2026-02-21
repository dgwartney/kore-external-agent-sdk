"""
kore-external-agent-sdk
=======================
PyPI-compatible SDK for building Kore.ai-compatible external agent endpoints
on top of FastAPI.

Public API
----------
Enums:       DebugMode, StreamMode, InputType, SessionIdentityType
Models:      AgentRequest, AgentResponse, SessionIdentityItem, InputPayload,
             DebugConfig, StreamConfig, OutputItem, DebugItem,
             SessionInfo, SessionInfoOutput
Logging:     AgentLogger
Middleware:  RequestLoggingMiddleware, ApiKeyMiddleware
Router:      AgentRouter
Handlers:    BaseAgentHandler
"""

from kore_external_agent_sdk.enums import (
    DebugMode,
    InputType,
    SessionIdentityType,
    StreamMode,
)
from kore_external_agent_sdk.key_store import ApiKeyStore
from kore_external_agent_sdk.logger import AgentLogger
from kore_external_agent_sdk.middleware import ApiKeyMiddleware, RequestLoggingMiddleware
from kore_external_agent_sdk.models import (
    AgentRequest,
    AgentResponse,
    DebugConfig,
    DebugItem,
    InputPayload,
    OutputItem,
    SessionIdentityItem,
    SessionInfo,
    SessionInfoOutput,
    StreamConfig,
)
from kore_external_agent_sdk.handler import BaseAgentHandler
from kore_external_agent_sdk.router import AgentRouter

__all__ = [
    # Enums
    "DebugMode",
    "InputType",
    "SessionIdentityType",
    "StreamMode",
    # Request models
    "AgentRequest",
    "DebugConfig",
    "InputPayload",
    "SessionIdentityItem",
    "StreamConfig",
    # Response models
    "AgentResponse",
    "DebugItem",
    "OutputItem",
    "SessionInfo",
    "SessionInfoOutput",
    # Infrastructure
    "AgentLogger",
    "ApiKeyMiddleware",
    "ApiKeyStore",
    "RequestLoggingMiddleware",
    "AgentRouter",
    # Handlers
    "BaseAgentHandler",
]
