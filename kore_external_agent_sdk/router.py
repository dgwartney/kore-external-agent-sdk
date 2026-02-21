"""
Multi-agent registry router for the Kore.ai external agent SDK.

Provides ``AgentRouter``, which manages a registry of named
``BaseAgentHandler`` instances and registers a ``POST /agents/{name}``
route for each one.
"""

import os
import uuid

from fastapi import FastAPI, HTTPException
from starlette.requests import Request

from kore_external_agent_sdk.enums import DebugMode, SessionIdentityType
from kore_external_agent_sdk.handler import BaseAgentHandler
from kore_external_agent_sdk.logger import AgentLogger
from kore_external_agent_sdk.models import (
    AgentRequest,
    AgentResponse,
    SessionInfo,
    SessionInfoOutput,
)


class AgentRouter:
    """Multi-agent registry that registers ``POST /agents/{name}`` routes.

    Each handler is registered under a unique name.  The router owns all
    infrastructure (session validation, ID generation, debug enforcement,
    error handling) and delegates only output production to the handler.

    Args:
        app:    The FastAPI application instance to register routes on.
        logger: An ``AgentLogger`` instance used for structured logging.

    Example::

        from fastapi import FastAPI
        from kore_external_agent_sdk import AgentLogger, AgentRouter
        from examples.echo_agent import EchoAgentHandler

        app = FastAPI()
        logger = AgentLogger()
        router = AgentRouter(app, logger)
        router.register("echo", EchoAgentHandler())
        # → POST /agents/echo
    """

    def __init__(self, app: FastAPI, logger: AgentLogger) -> None:
        self.app = app
        self._logger = logger
        self._handlers: dict[str, tuple[BaseAgentHandler, str]] = {}

    def register(
        self,
        name: str,
        handler: BaseAgentHandler,
        app_id: str = "",
    ) -> None:
        """Register a handler under *name* and expose ``POST /agents/{name}``.

        Resolves ``app_id`` in priority order: explicit arg → ``APP_ID`` env
        var → ``"app-001"``.  Replaces the handler's construction-time logger
        with one named after *name* at the router's current log level.

        Args:
            name:    URL slug for the agent (e.g. ``"echo"`` → ``/agents/echo``).
            handler: A ``BaseAgentHandler`` instance.
            app_id:  Optional Kore.ai app identifier; falls back to the
                     ``APP_ID`` environment variable or ``"app-001"``.

        Raises:
            TypeError: If *handler* is not a ``BaseAgentHandler`` instance.
        """
        if not isinstance(handler, BaseAgentHandler):
            raise TypeError(
                f"handler must be a BaseAgentHandler instance, "
                f"got {type(handler).__name__!r}"
            )
        resolved_app_id = app_id or os.environ.get("APP_ID", "app-001")

        # Replace the construction-time logger (named after the class) with one
        # named after the registration name at the router's current log level.
        handler.logger = AgentLogger(
            name=name,
            level=self._logger._logger.level,
        )
        self._handlers[name] = (handler, resolved_app_id)

        endpoint = self._make_endpoint(name)
        self.app.add_api_route(
            f"/agents/{name}",
            endpoint,
            methods=["POST"],
            response_model=AgentResponse,
            summary=f"Agent: {name}",
            description=f"Kore.ai external agent endpoint for '{name}'.",
            tags=["Agent"],
        )
        self._logger.debug("Agent route registered", name=name, path=f"/agents/{name}")

    def _make_endpoint(self, name: str):
        """Return a FastAPI endpoint closure bound to *name*.

        Uses a factory to avoid the late-binding pitfall where all closures
        would reference the last value of *name* in a loop.

        Args:
            name: The agent registration name.

        Returns:
            An async callable suitable for ``app.add_api_route``.
        """
        async def endpoint(request: Request, payload: AgentRequest) -> AgentResponse:
            return await self._handle_request(name, request, payload)

        endpoint.__name__ = f"agent_{name.replace('-', '_')}"
        return endpoint

    async def _handle_request(
        self,
        name: str,
        request: Request,
        payload: AgentRequest,
    ) -> AgentResponse:
        """Shared infrastructure for all registered agents.

        Validates session identity, generates runtime IDs, builds a
        pre-populated response, delegates to the handler, enforces debug
        mode, and mirrors ``output[0]`` to ``sessionInfo.output``.

        Args:
            name:    The registered agent name (used to look up handler).
            request: The raw Starlette request.
            payload: The validated ``AgentRequest``.

        Returns:
            A fully assembled ``AgentResponse``.

        Raises:
            HTTPException: 422 if session identity is incomplete.
        """
        handler, app_id = self._handlers[name]
        request_id = getattr(request.state, "request_id", "no-middleware")

        try:
            # 1. Validate session identity
            session_reference, user_reference = "", ""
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

            # 2. Generate runtime IDs
            message_id = f"msg-{uuid.uuid4().hex[:6]}"
            session_id = uuid.uuid4().hex[:8]
            user_id    = uuid.uuid4().hex[:8]
            run_id     = uuid.uuid4().hex[:8]

            # 3. Build pre-populated response (empty output + debug)
            pre_response = AgentResponse(
                messageId=message_id,
                output=[],
                debug=[],
                sessionInfo=SessionInfo(
                    status="idle",
                    conversationState="ACTIVE",
                    userReference=user_reference,
                    sessionReference=session_reference,
                    userId=user_id,
                    sessionId=session_id,
                    runId=run_id,
                    appId=app_id,
                    output=SessionInfoOutput(type="text", content=""),
                ),
            )

            # 4. Delegate to handler
            result = await handler.process(payload, pre_response)

            if not result.output:
                raise ValueError(
                    f"Handler '{name}' process() must set response.output "
                    "to a non-empty list"
                )

            # 5. Enforce debug mode
            debug_mode = payload.debug.debugMode if payload.debug else DebugMode.no
            if debug_mode in (DebugMode.full, DebugMode.thoughts):
                if not result.debug:
                    result.debug = handler.get_debug_thoughts(payload.input[0].content)
            else:
                result.debug = []

            # 6. Mirror output[0] → sessionInfo.output
            result.sessionInfo.output = SessionInfoOutput(
                type=result.output[0].type,
                content=result.output[0].content,
            )

            self._logger.info(
                "Agent response assembled",
                agent=name,
                request_id=request_id,
                message_id=message_id,
            )
            return result

        except HTTPException:
            raise
        except Exception as exc:
            self._logger.error(
                "Unexpected error",
                agent=name,
                request_id=request_id,
                exc_type=type(exc).__name__,
                exc_message=str(exc),
            )
            raise

    def update_log_level(self, level: int) -> None:
        """Update log level for the router and all registered handler loggers.

        Called from the FastAPI lifespan hook after uvicorn's own logging
        configuration runs, ensuring ``LOG_LEVEL`` is applied consistently.

        Args:
            level: A stdlib logging integer level (e.g. ``logging.DEBUG``).
        """
        self._logger._logger.setLevel(level)
        for handler, _ in self._handlers.values():
            handler.logger._logger.setLevel(level)

    async def startup(self) -> None:
        """Call ``on_startup()`` on all registered handlers.

        Invoked from the FastAPI lifespan startup hook.
        """
        for name, (handler, _) in self._handlers.items():
            self._logger.info("Agent starting up", agent_name=name)
            await handler.on_startup()

    async def shutdown(self) -> None:
        """Call ``on_shutdown()`` on all registered handlers.

        Invoked from the FastAPI lifespan shutdown hook.
        """
        for name, (handler, _) in self._handlers.items():
            self._logger.info("Agent shutting down", agent_name=name)
            await handler.on_shutdown()
