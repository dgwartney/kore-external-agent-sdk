"""
HTTP request/response logging middleware for the Kore.ai external agent SDK.

Provides ``RequestLoggingMiddleware``, a Starlette ``BaseHTTPMiddleware``
subclass that logs each request with a unique request ID, optional body
logging at DEBUG level, and elapsed duration in milliseconds.

Also provides ``ApiKeyMiddleware``, which enforces ``X-API-Key`` header
authentication via a per-path SQLite key store.
"""

import time
import uuid
from collections.abc import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from kore_external_agent_sdk.key_store import ApiKeyStore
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


class ApiKeyMiddleware(BaseHTTPMiddleware):
    """Enforces X-API-Key header authentication via a per-path SQLite key store.

    For every inbound request whose path is not in ``_EXEMPT_PATHS``:

    1. Looks up the expected key for the request path via ``ApiKeyStore``.
    2. Compares it against the ``X-API-Key`` request header.
    3. Returns ``401 Unauthorized`` if the key is absent, wrong, or if no
       key is registered for the path (unregistered paths are denied by default).

    The lookup hits the in-process cache on all requests after the first for
    a given path, so there is no per-request SQLite I/O in steady state.

    Exempt paths (always allowed): ``/docs``, ``/redoc``, ``/openapi.json``

    Args:
        app:       The ASGI application to wrap.
        key_store: An ``ApiKeyStore`` instance providing per-path key lookup.
        logger:    An ``AgentLogger`` instance for rejection log lines.
    """

    _EXEMPT_PATHS = frozenset({"/docs", "/redoc", "/openapi.json"})

    def __init__(self, app, key_store: ApiKeyStore, logger: AgentLogger) -> None:
        super().__init__(app)
        self._key_store = key_store
        self._logger = logger

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Validate X-API-Key header for non-exempt paths.

        Args:
            request:   The incoming Starlette ``Request``.
            call_next: Callable that passes the request to the next handler.

        Returns:
            ``401`` response if authentication fails, otherwise the downstream
            ``Response``.
        """
        if request.url.path not in self._EXEMPT_PATHS:
            expected = await self._key_store.get_key(request.url.path)
            provided = request.headers.get("X-API-Key", "")
            if expected is None or provided != expected:
                self._logger.warning(
                    "Unauthorized request",
                    path=request.url.path,
                    has_key=bool(provided),
                )
                return Response(
                    content='{"detail":"Invalid or missing X-API-Key header"}',
                    status_code=401,
                    media_type="application/json",
                )
        return await call_next(request)
