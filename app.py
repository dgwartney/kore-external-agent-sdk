"""
FastAPI entry point for the Kore.ai external agent API.

Wires together ``AgentLogger``, ``RequestLoggingMiddleware``, and
``AgentRouter`` from ``kore_external_agent_sdk`` into a runnable ASGI
application.  The ``LOG_LEVEL`` environment variable is re-applied inside
the lifespan hook to ensure it takes effect after uvicorn's own logging
configuration runs.
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from examples.echo_agent import EchoAgentHandler
from kore_external_agent_sdk import (
    AgentLogger,
    AgentRouter,
    ApiKeyMiddleware,
    ApiKeyStore,
    RequestLoggingMiddleware,
)

# ── Bootstrap ─────────────────────────────────────────────────────────────────

_log_level_name = os.environ.get("LOG_LEVEL", "INFO").upper()
_log_level = getattr(logging, _log_level_name, logging.INFO)
_db_path = os.environ.get("DB_PATH", "agent_api.db")

logger = AgentLogger(name="agent_api", level=_log_level)
key_store = ApiKeyStore(db_path=_db_path)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Re-read and re-apply LOG_LEVEL here so it takes effect after uvicorn's
    # own logging.config.dictConfig() call, which runs before the app is fully
    # started and can interfere with logger state in multi-worker mode.
    level_name = os.environ.get("LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    # update_log_level sets the level on the router logger AND all handler
    # loggers in one call.
    router.update_log_level(level)
    await router.startup()
    logger.info("Application ready", log_level=level_name)
    yield
    await router.shutdown()


app = FastAPI(
    title="Agent API",
    description="Class-based FastAPI agent endpoint, managed with uv.",
    version="1.2.0",
    lifespan=lifespan,
)

app.add_middleware(ApiKeyMiddleware, key_store=key_store, logger=logger)  # inner
app.add_middleware(RequestLoggingMiddleware, logger=logger)                # outer

router = AgentRouter(app, logger)
router.register("echo", EchoAgentHandler())
# → POST /agents/echo   (sessionInfo.appId resolved from APP_ID env var, default "app-001")

logger.info("Application startup complete", log_level=_log_level_name)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
