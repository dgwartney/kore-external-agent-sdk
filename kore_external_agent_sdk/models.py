"""
Pydantic v2 request and response models for the Kore.ai external agent contract.

All models use strict enum validation; unknown fields on AgentRequest are
silently ignored via ``ConfigDict(extra="ignore")``.
"""

from typing import Any, Optional, Union

from pydantic import BaseModel, ConfigDict, field_validator

from kore_external_agent_sdk.enums import DebugMode, InputType, SessionIdentityType, StreamMode


# ── Request Models ────────────────────────────────────────────────────────────

class SessionIdentityItem(BaseModel):
    """A single entry in the ``sessionIdentity`` array.

    Each request must contain at least one ``sessionReference`` entry and
    one ``userReference`` entry.

    Attributes:
        type: The role this identity entry plays (session or user).
        value: The opaque reference string for this identity.
    """

    type: SessionIdentityType
    value: str


class InputPayload(BaseModel):
    """A single input item sent by the caller.

    Attributes:
        type: The media type of the content (currently only ``text``).
        content: The raw input text.
    """

    type: InputType
    content: str


class DebugConfig(BaseModel):
    """Optional configuration for debug output in the response.

    Attributes:
        enable: Whether debug output is requested (accepts bool or string).
        debugMode: Granularity of debug output; defaults to ``no``.
    """

    enable: Optional[Union[bool, str]] = None
    debugMode: Optional[DebugMode] = DebugMode.no


class StreamConfig(BaseModel):
    """Optional configuration for streaming behaviour.

    Attributes:
        enable: Whether streaming is requested (accepts bool or string).
        streamMode: Delivery mode for streamed output; defaults to ``messages``.
    """

    enable: Optional[Union[bool, str]] = None
    streamMode: Optional[StreamMode] = StreamMode.messages


class AgentRequest(BaseModel):
    """Top-level request body for the ``POST /`` agent endpoint.

    Unknown fields are silently ignored (``extra="ignore"``).  The ``input``
    field accepts either a single ``InputPayload`` object or an array.

    Attributes:
        sessionIdentity: Must include both a ``sessionReference`` and a
            ``userReference`` entry.
        input: One or more input payloads.
        debug: Optional debug configuration.
        stream: Optional stream configuration.
    """

    model_config = ConfigDict(extra="ignore")

    sessionIdentity: list[SessionIdentityItem]
    input: list[InputPayload]
    debug: Optional[DebugConfig] = None
    stream: Optional[StreamConfig] = None

    @field_validator("input", mode="before")
    @classmethod
    def coerce_input_to_list(cls, v: Any) -> Any:
        """Normalise a bare input object into a single-element list.

        Args:
            v: The raw value from the incoming JSON; either a dict or a list.

        Returns:
            A list containing the original dict, or the original list unchanged.
        """
        if isinstance(v, dict):
            return [v]
        return v


# ── Response Models ───────────────────────────────────────────────────────────

class OutputItem(BaseModel):
    """A single output entry in the agent response.

    Attributes:
        type: Media type of the output (e.g. ``"text"``).
        content: The output text.
    """

    type: str
    content: str


class DebugItem(BaseModel):
    """A single debug trace entry (e.g. a thought) in the agent response.

    Attributes:
        type: Category of the debug entry (e.g. ``"thought"``).
        content: Human-readable debug text.
    """

    type: str
    content: str


class SessionInfoOutput(BaseModel):
    """Mirror of the primary output embedded inside ``SessionInfo``.

    Attributes:
        type: Media type of the output.
        content: The output text.
    """

    type: str
    content: str


class SessionInfo(BaseModel):
    """Session and identity metadata returned alongside the agent output.

    Attributes:
        status: Current session status (e.g. ``"idle"``).
        conversationState: High-level conversation state (e.g. ``"ACTIVE"``).
        userReference: Caller-supplied user reference echoed back.
        sessionReference: Caller-supplied session reference echoed back.
        userId: Server-generated user ID for this interaction.
        sessionId: Server-generated session ID for this interaction.
        runId: Server-generated run ID (optional).
        appId: Application identifier from server configuration.
        output: Mirror of the primary output item.
    """

    status: str
    conversationState: str
    userReference: str
    sessionReference: str
    userId: str
    sessionId: str
    runId: Optional[str] = None
    appId: str
    output: SessionInfoOutput


class AgentResponse(BaseModel):
    """Top-level response body returned by the ``POST /`` agent endpoint.

    Attributes:
        messageId: Unique message identifier (``msg-`` prefix, 6-char hex suffix).
        output: One or more output items containing the agent's answer.
        debug: Zero or more debug/thought trace items.
        sessionInfo: Session metadata for the interaction.
    """

    messageId: str
    output: list[OutputItem]
    debug: list[DebugItem]
    sessionInfo: SessionInfo
