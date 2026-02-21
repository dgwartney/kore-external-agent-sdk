# kore-external-agent-sdk

A PyPI-compatible SDK and reference FastAPI service for building [Kore.ai](https://kore.ai)-compatible
external agent endpoints.  The package provides a structured logger, per-request logging middleware,
Pydantic v2 request/response models, and a class-based FastAPI router that together implement the
Kore.ai external agent HTTP contract.

---

## Table of Contents

1. [Package Structure](#package-structure)
2. [Prerequisites](#prerequisites)
3. [Installation](#installation)
4. [Quick Start](#quick-start)
5. [All Commands](#all-commands)
6. [Configuration](#configuration)
7. [Logging Configuration](#logging-configuration)
8. [API Reference](#api-reference)
9. [SDK Usage](#sdk-usage)
10. [Running Tests](#running-tests)
11. [Dependency Management](#dependency-management)
12. [Architecture Notes](#architecture-notes)

---

## Package Structure

```
kore_external_agent_sdk/
├── __init__.py       # Public API, __all__
├── enums.py          # DebugMode, StreamMode, InputType, SessionIdentityType
├── models.py         # Pydantic v2 request & response models
├── logger.py         # AgentLogger
├── middleware.py     # RequestLoggingMiddleware
└── router.py         # AgentRouter

app.py                # FastAPI entry point — wires SDK components together
```

---

## Prerequisites

| Tool | Version |
|---|---|
| Python | ≥ 3.12 |
| [uv](https://github.com/astral-sh/uv) | ≥ 0.5 |

> **uv** manages the virtual environment automatically — no need to manually run
> `python -m venv` or `source .venv/bin/activate`.

---

## Installation

### Development (from source)

```bash
git clone <repo-url>
cd agent-api
uv sync --all-groups   # installs runtime + dev dependencies
```

### As a dependency in another project

```bash
uv add kore-external-agent-sdk
```

---

## Quick Start

```bash
./run.sh install   # sync all dependencies
./run.sh dev       # start dev server with hot-reload on :8000
```

Then send a request:

```bash
curl -s -X POST http://localhost:8000/ \
  -H "Content-Type: application/json" \
  -d '{
    "sessionIdentity": [
      {"type": "sessionReference", "value": "sess-abc123"},
      {"type": "userReference",    "value": "user-xyz789"}
    ],
    "input": {"type": "text", "content": "Hello agent"}
  }' | python3 -m json.tool
```

Interactive docs: **http://localhost:8000/docs**

---

## All Commands

| Command | Description |
|---|---|
| `./run.sh install` | Install all dependencies via `uv sync --all-groups` |
| `./run.sh dev` | Start dev server (hot-reload, port 8000) |
| `./run.sh start` | Start prod server (4 workers, port 8000) |
| `./run.sh test` | Run full pytest suite |
| `./run.sh test-cov` | Run tests with coverage reporting (≥ 90% enforced) |
| `./run.sh lint` | Check code with ruff |
| `./run.sh format` | Auto-format code with ruff |
| `./run.sh lock` | Regenerate `uv.lock` from `pyproject.toml` |
| `./run.sh update` | Upgrade all deps and re-sync |

Or call `uv run` directly:

```bash
uv run --group dev pytest -v                                          # all tests
uv run --group dev pytest tests/test_app.py::test_post_returns_200   # single test
```

---

## Configuration

All configuration is read from environment variables (or a `.env` file — see `.env.example`).

| Variable | Default | Description |
|---|---|---|
| `LOG_LEVEL` | `INFO` | Logging verbosity: `DEBUG`, `INFO`, `WARNING`, or `ERROR`. |
| `HOST` | `0.0.0.0` | Interface the server binds to. |
| `PORT` | `8000` | TCP port the server listens on. |
| `WORKERS` | `4` | Number of uvicorn workers (prod mode). |
| `APP_ID` | `app-001` | Application identifier embedded in every response. |

---

## Logging Configuration

The SDK uses `AgentLogger`, a thin wrapper around Python's stdlib `logging` module.

**Log format:**
```
YYYY-MM-DDTHH:MM:SS LEVEL    name  message key1=val1 key2=val2
```

**`LOG_LEVEL` behaviour:**
- `DEBUG` — logs request bodies and internal handler traces in addition to all INFO lines.
- `INFO` (default) — logs request start/completion with method, URL, status, duration, and request ID.
- The lifespan hook in `app.py` re-applies `LOG_LEVEL` after uvicorn's own
  `logging.config.dictConfig()` runs, ensuring the correct level is effective in all worker modes.

**INFO-level example:**
```
2026-02-21T12:00:01 INFO     agent_api Request started method=POST url=http://localhost:8000/ client_ip=127.0.0.1 request_id=a1b2c3d4
2026-02-21T12:00:01 INFO     agent_api Runtime identifiers generated request_id=a1b2c3d4 message_id=msg-4f9e12 ...
2026-02-21T12:00:01 INFO     agent_api Request completed method=POST url=http://localhost:8000/ status_code=200 duration_ms=3.42 request_id=a1b2c3d4
```

**Additional DEBUG line:**
```
2026-02-21T12:00:01 DEBUG    agent_api Request body request_id=a1b2c3d4 body={"sessionIdentity": ...}
```

---

## API Reference

### `POST /`

Receives a Kore.ai external agent request and returns a structured response.

#### Request body

```jsonc
{
  "sessionIdentity": [             // required — must include both entries below
    {"type": "sessionReference", "value": "<session-id>"},
    {"type": "userReference",    "value": "<user-id>"}
  ],
  "input": {                       // single object OR array accepted
    "type": "text",                // only "text" is currently valid
    "content": "Hello agent"
  },
  "debug": {                       // optional
    "enable": true,                // bool or "true"/"false" string
    "debugMode": "full"            // "full" | "no" | "thoughts"  (default: "no")
  },
  "stream": {                      // optional
    "enable": true,
    "streamMode": "messages"       // "token" | "messages"  (default: "messages")
  }
}
```

> Unknown top-level fields (e.g. `metadata`) are silently ignored.

#### Request field reference

| Field | Type | Required | Notes |
|---|---|---|---|
| `sessionIdentity` | array | ✅ | Must contain both `sessionReference` and `userReference` entries |
| `input` | object or array | ✅ | Single `InputPayload` or array; `type` must be `"text"` |
| `debug.debugMode` | enum | ❌ | `"full"` \| `"no"` (default) \| `"thoughts"` |
| `debug.enable` | bool or string | ❌ | Accepted but not required to activate debug output |
| `stream.streamMode` | enum | ❌ | `"token"` \| `"messages"` (default) |

#### Response body

```jsonc
{
  "messageId": "msg-4a2f1c",
  "output": [{"type": "text", "content": "Final answer to: Hello agent"}],
  "debug": [],                     // populated when debugMode is "full" or "thoughts"
  "sessionInfo": {
    "status": "idle",
    "conversationState": "ACTIVE",
    "userReference": "<user-id>",
    "sessionReference": "<session-id>",
    "userId": "a1b2c3d4",
    "sessionId": "e5f6a7b8",
    "runId": "c9d0e1f2",
    "appId": "app-001",
    "output": {"type": "text", "content": "Final answer to: Hello agent"}
  }
}
```

#### Error responses

| Status | Condition |
|---|---|
| `422` | Missing required fields, invalid enum value, or `sessionIdentity` missing either entry |
| `500` | Unexpected server error |

---

## SDK Usage

Import and wire the SDK components into your own FastAPI application:

```python
import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from kore_external_agent_sdk import AgentLogger, AgentRouter, RequestLoggingMiddleware

log_level = getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO)
logger = AgentLogger(name="my_agent", level=log_level)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Re-apply log level after uvicorn startup
    level = getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO)
    logger._logger.setLevel(level)
    logger.info("Ready")
    yield

app = FastAPI(lifespan=lifespan)
app.add_middleware(RequestLoggingMiddleware, logger=logger)
AgentRouter(app, logger)
```

---

## Running Tests

```bash
# Run the full suite
./run.sh test

# Run with coverage (fails if < 90%)
./run.sh test-cov

# Run a single test
uv run --group dev pytest tests/test_app.py::test_post_returns_200
```

Coverage is configured in `pyproject.toml`:

```toml
[tool.coverage.run]
source = ["kore_external_agent_sdk"]
omit   = ["tests/*"]

[tool.coverage.report]
fail_under   = 90
show_missing = true
```

---

## Dependency Management

This project uses [uv](https://github.com/astral-sh/uv) exclusively. Do not use `pip`.

| Task | Command |
|---|---|
| Add a runtime package | `uv add <package>` |
| Add a dev package | `uv add --group dev <package>` |
| Remove a package | `uv remove <package>` |
| Sync all deps | `uv sync --all-groups` |
| Regenerate lock file | `uv lock` |
| Upgrade all deps | `uv lock --upgrade && uv sync --all-groups` |

---

## Architecture Notes

This is a single-file FastAPI service (`app.py`) backed by the `kore_external_agent_sdk` package.

- **`enums.py`** — all typed enum constants (`DebugMode`, `StreamMode`, `InputType`, `SessionIdentityType`)
- **`models.py`** — Pydantic v2 request/response models; `AgentRequest` uses `extra="ignore"` and
  a `field_validator` to coerce a bare input object into a list
- **`logger.py`** — `AgentLogger`: stdlib wrapper, ISO-8601 timestamps, `key=value` extras,
  single-handler-per-name guarantee (safe to construct multiple times)
- **`middleware.py`** — `RequestLoggingMiddleware`: attaches `request_id` to `request.state`,
  logs body at DEBUG, logs start/completion with timing at INFO
- **`router.py`** — `AgentRouter`: registers `POST /` at init time, resolves session identity,
  generates runtime IDs, assembles `AgentResponse`; unexpected exceptions are logged then re-raised
- **`app.py`** — entry point; bootstraps logger, lifespan hook, middleware, and router

**ID generation:** UUIDs truncated to hex prefixes — `messageId` uses 6 chars (`msg-{6}`),
session/user/run IDs use 8 chars.
