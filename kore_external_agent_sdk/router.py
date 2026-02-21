"""
Class-based FastAPI router for the Kore.ai external agent endpoint.

Provides ``AgentRouter``, which registers all routes onto a FastAPI app
instance at construction time and implements the Kore.ai external agent
request/response contract.
"""

import uuid

from fastapi import FastAPI, HTTPException
from starlette.requests import Request

from kore_external_agent_sdk.enums import DebugMode, SessionIdentityType, StreamMode
from kore_external_agent_sdk.logger import AgentLogger
from kore_external_agent_sdk.models import (
    AgentRequest,
    AgentResponse,
    DebugItem,
    OutputItem,
    SessionInfo,
    SessionInfoOutput,
)


class AgentRouter:
    """
    Class-based router encapsulating all agent endpoint logic.
    Routes are registered onto the FastAPI app instance at __init__ time.

    Args:
        app: The FastAPI application instance to register routes on.
        logger: An ``AgentLogger`` instance used for structured logging.

    Example::

        from fastapi import FastAPI
        from kore_external_agent_sdk import AgentLogger, AgentRouter

        app = FastAPI()
        logger = AgentLogger()
        AgentRouter(app, logger)
    """

    def __init__(self, app: FastAPI, logger: AgentLogger) -> None:
        self.app = app
        self._logger = logger
        self._register_routes()

    def _register_routes(self) -> None:
        """Register all API routes on the FastAPI app.

        Currently registers a single ``POST /`` route mapped to
        ``handle_agent_request``.
        """
        self.app.add_api_route(
            "/",
            self.handle_agent_request,
            methods=["POST"],
            response_model=AgentResponse,
            summary="Agent Endpoint",
            description="Receives an agent request and returns a structured agent response.",
            tags=["Agent"],
        )
        self._logger.debug("Route registered", method="POST", path="/")

    async def handle_agent_request(self, request: Request, payload: AgentRequest) -> AgentResponse:
        """Handle a validated agent request and return a structured response.

        Resolves ``sessionReference`` and ``userReference`` from the
        ``sessionIdentity`` array, generates runtime identifiers, builds
        output and optional debug thoughts, then assembles the full
        ``AgentResponse``.

        Args:
            request: The raw Starlette request (used to read ``request_id``
                from middleware state).
            payload: The validated ``AgentRequest`` parsed from the request body.

        Returns:
            A populated ``AgentResponse`` instance.

        Raises:
            HTTPException: 422 if ``sessionIdentity`` is missing either a
                ``sessionReference`` or a ``userReference`` entry.
        """
        request_id = getattr(request.state, "request_id", "no-middleware")

        try:
            debug_mode_raw = payload.debug.debugMode if payload.debug else DebugMode.no
            stream_mode_raw = payload.stream.streamMode if payload.stream else StreamMode.messages

            self._logger.debug(
                "handle_agent_request entered",
                request_id=request_id,
                identity_count=len(payload.sessionIdentity),
                input_count=len(payload.input),
                debug_mode_raw=debug_mode_raw,
                stream_mode_raw=stream_mode_raw,
            )

            # ── Resolve session identity ──────────────────────────────────────
            session_reference = ""
            user_reference = ""

            for item in payload.sessionIdentity:
                if item.type == SessionIdentityType.session_reference:
                    session_reference = item.value
                elif item.type == SessionIdentityType.user_reference:
                    user_reference = item.value
                self._logger.debug(
                    "Resolved identity item",
                    request_id=request_id,
                    identity_type=item.type,
                    value=item.value,
                )

            if not session_reference or not user_reference:
                self._logger.warning(
                    "Session identity validation failed",
                    request_id=request_id,
                    has_session_reference=bool(session_reference),
                    has_user_reference=bool(user_reference),
                )
                raise HTTPException(
                    status_code=422,
                    detail=(
                        "sessionIdentity must include both "
                        "'sessionReference' and 'userReference' entries."
                    ),
                )

            # ── Generate runtime identifiers ──────────────────────────────────
            message_id = f"msg-{uuid.uuid4().hex[:6]}"
            session_id = uuid.uuid4().hex[:8]
            user_id    = uuid.uuid4().hex[:8]
            run_id     = uuid.uuid4().hex[:8]
            app_id     = "app-001"

            self._logger.info(
                "Runtime identifiers generated",
                request_id=request_id,
                message_id=message_id,
                session_id=session_id,
                user_id=user_id,
                run_id=run_id,
                app_id=app_id,
            )

            # ── Build output ──────────────────────────────────────────────────
            output_content = f"Final answer to: {payload.input[0].content}"

            # ── Populate debug thoughts based on mode ─────────────────────────
            debug_mode = payload.debug.debugMode if payload.debug else DebugMode.no
            thoughts: list[DebugItem] = []
            if debug_mode in (DebugMode.full, DebugMode.thoughts):
                thoughts = [
                    DebugItem(type="thought", content="Analyzing the query..."),
                    DebugItem(type="thought", content="Processing data..."),
                ]

            self._logger.debug(
                "Debug mode resolved",
                request_id=request_id,
                debug_mode=debug_mode,
                thoughts_count=len(thoughts),
            )

            # ── Assemble response ─────────────────────────────────────────────
            self._logger.info(
                "Agent response assembled",
                request_id=request_id,
                message_id=message_id,
                session_reference=session_reference,
                user_reference=user_reference,
                output_length=len(output_content),
                debug_count=len(thoughts),
            )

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

        except HTTPException:
            raise
        except Exception as exc:
            self._logger.error(
                "Unexpected error in handle_agent_request",
                request_id=request_id,
                exc_type=type(exc).__name__,
                exc_message=str(exc),
            )
            raise
