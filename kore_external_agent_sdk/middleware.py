"""
HTTP request/response logging middleware for the Kore.ai external agent SDK.

Provides ``RequestLoggingMiddleware``, a Starlette ``BaseHTTPMiddleware``
subclass that logs each request with a unique request ID, optional body
logging at DEBUG level, and elapsed duration in milliseconds.
"""

import time
import uuid
from collections.abc import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from kore_external_agent_sdk.logger import AgentLogger


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Logs request start/end with duration and attaches request_id to state.

    A unique 8-character hex request ID is generated for every incoming
    request and stored on ``request.state.request_id`` for use by downstream
    handlers.  The full request body is logged at DEBUG level; request start
    and completion are always logged at INFO level.

    Args:
        app: The ASGI application to wrap.
        logger: An ``AgentLogger`` instance used for all log output.
    """

    def __init__(self, app, logger: AgentLogger) -> None:
        """Initialise the middleware with an ASGI app and a logger.

        Args:
            app: The ASGI application to wrap.
            logger: An ``AgentLogger`` instance used for all log output.
        """
        super().__init__(app)
        self._logger = logger

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process a single request, logging start and completion.

        Generates a request ID, logs the request start (and body at DEBUG),
        delegates to the next handler, then logs completion with duration.

        Args:
            request: The incoming Starlette ``Request``.
            call_next: Callable that passes the request to the next middleware
                or route handler and returns a ``Response``.

        Returns:
            The ``Response`` returned by the downstream handler.
        """
        request_id = uuid.uuid4().hex[:8]
        request.state.request_id = request_id

        client_ip = request.client.host if request.client else "unknown"
        self._logger.info(
            "Request started",
            method=request.method,
            url=str(request.url),
            client_ip=client_ip,
            request_id=request_id,
        )

        body = await request.body()
        if body:
            self._logger.debug(
                "Request body",
                request_id=request_id,
                body=body.decode("utf-8", errors="replace"),
            )

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        self._logger.info(
            "Request completed",
            method=request.method,
            url=str(request.url),
            status_code=response.status_code,
            duration_ms=duration_ms,
            request_id=request_id,
        )
        return response
