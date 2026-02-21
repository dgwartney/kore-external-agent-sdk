import uuid
from enum import Enum
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


# ── Enums ─────────────────────────────────────────────────────────────────────

class DebugMode(str, Enum):
    full = "full"
    no = "no"
    thoughts = "thoughts"


class StreamMode(str, Enum):
    token = "token"
    messages = "messages"


class InputType(str, Enum):
    text = "text"


class SessionIdentityType(str, Enum):
    session_reference = "sessionReference"
    user_reference = "userReference"


# ── Request Models ────────────────────────────────────────────────────────────

class SessionIdentityItem(BaseModel):
    type: SessionIdentityType
    value: str


class InputPayload(BaseModel):
    type: InputType
    content: str


class DebugConfig(BaseModel):
    enable: Optional[str] = None
    debugMode: Optional[DebugMode] = DebugMode.no


class StreamConfig(BaseModel):
    enable: Optional[str] = None
    streamMode: Optional[StreamMode] = StreamMode.messages


class AgentRequest(BaseModel):
    sessionIdentity: list[SessionIdentityItem]
    input: InputPayload
    debug: Optional[DebugConfig] = None
    stream: Optional[StreamConfig] = None


# ── Response Models ───────────────────────────────────────────────────────────

class OutputItem(BaseModel):
    type: str
    content: str


class DebugItem(BaseModel):
    type: str
    content: str


class SessionInfoOutput(BaseModel):
    type: str
    content: str


class SessionInfo(BaseModel):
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
    messageId: str
    output: list[OutputItem]
    debug: list[DebugItem]
    sessionInfo: SessionInfo


# ── Router Class ──────────────────────────────────────────────────────────────

class AgentRouter:
    """
    Class-based router encapsulating all agent endpoint logic.
    Routes are registered onto the FastAPI app instance at __init__ time.
    """

    def __init__(self, app: FastAPI) -> None:
        self.app = app
        self._register_routes()

    def _register_routes(self) -> None:
        self.app.add_api_route(
            "/",
            self.handle_agent_request,
            methods=["POST"],
            response_model=AgentResponse,
            summary="Agent Endpoint",
            description="Receives an agent request and returns a structured agent response.",
            tags=["Agent"],
        )

    async def handle_agent_request(self, payload: AgentRequest) -> AgentResponse:
        # ── Resolve session identity ──────────────────────────────────────────
        session_reference = ""
        user_reference = ""

        for item in payload.sessionIdentity:
            if item.type == SessionIdentityType.session_reference:
                session_reference = item.value
            elif item.type == SessionIdentityType.user_reference:
                user_reference = item.value

        if not session_reference or not user_reference:
            raise HTTPException(
                status_code=422,
                detail=(
                    "sessionIdentity must include both "
                    "'sessionReference' and 'userReference' entries."
                ),
            )

        # ── Generate runtime identifiers ──────────────────────────────────────
        message_id = f"msg-{uuid.uuid4().hex[:6]}"
        session_id = uuid.uuid4().hex[:8]
        user_id    = uuid.uuid4().hex[:8]
        run_id     = uuid.uuid4().hex[:8]
        app_id     = "app-001"

        # ── Build output ──────────────────────────────────────────────────────
        output_content = f"Final answer to: {payload.input.content}"

        # ── Populate debug thoughts based on mode ─────────────────────────────
        debug_mode = payload.debug.debugMode if payload.debug else DebugMode.no
        thoughts: list[DebugItem] = []
        if debug_mode in (DebugMode.full, DebugMode.thoughts):
            thoughts = [
                DebugItem(type="thought", content="Analyzing the query..."),
                DebugItem(type="thought", content="Processing data..."),
            ]

        # ── Assemble response ─────────────────────────────────────────────────
        return AgentResponse(
            messageId=message_id,
            output=[OutputItem(type="text", content=output_content)],
            debug=thoughts,
            sessionInfo=SessionInfo(
                status="idle",
                conversationState="ACTIVE",
                userReference=user_reference,
                sessionReference=session_reference,
                userId=user_id,
                sessionId=session_id,
                runId=run_id,
                appId=app_id,
                output=SessionInfoOutput(type="text", content=output_content),
            ),
        )


# ── Application Bootstrap ─────────────────────────────────────────────────────

app = FastAPI(
    title="Agent API",
    description="Class-based FastAPI agent endpoint, managed with uv.",
    version="1.0.0",
)

AgentRouter(app)  # registers all routes


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
