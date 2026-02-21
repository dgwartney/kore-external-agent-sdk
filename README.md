# kore-external-agent-sdk

A PyPI-compatible SDK and reference FastAPI service for building [Kore.ai](https://kore.ai)-compatible
external agent endpoints.  The package provides a structured logger, per-request logging middleware,
Pydantic v2 request/response models, a multi-agent FastAPI router, and an abstract
`BaseAgentHandler` class that lets you implement agent logic without touching any
infrastructure code.

---

## Table of Contents

1. [Package Structure](#package-structure)
2. [Prerequisites](#prerequisites)
3. [Installation](#installation)
4. [Quick Start](#quick-start)
5. [All Commands](#all-commands)
6. [Configuration](#configuration)
7. [Authentication](#authentication)
8. [Building Your Own Agent](#building-your-own-agent)
   - [Step 1 — Subclass BaseAgentHandler](#step-1--subclass-baseagenthandler)
   - [Step 2 — Register with AgentRouter](#step-2--register-with-agentrouter)
   - [Step 3 — Lifecycle hooks](#step-3--lifecycle-hooks)
   - [Step 4 — Custom debug thoughts](#step-4--custom-debug-thoughts)
   - [Handler contract reference](#handler-contract-reference)
9. [Logging Configuration](#logging-configuration)
10. [API Reference](#api-reference)
11. [SDK Usage](#sdk-usage)
12. [Running Tests](#running-tests)
13. [Dependency Management](#dependency-management)
14. [Architecture Notes](#architecture-notes)

---

## Package Structure

```
kore_external_agent_sdk/
├── __init__.py       # Public API, __all__
├── enums.py          # DebugMode, StreamMode, InputType, SessionIdentityType
├── models.py         # Pydantic v2 request & response models
├── logger.py         # AgentLogger
├── key_store.py      # ApiKeyStore (SQLite + in-process cache)
├── middleware.py     # RequestLoggingMiddleware, ApiKeyMiddleware
├── handler.py        # BaseAgentHandler abstract class
└── router.py         # AgentRouter (multi-agent registry)

examples/
└── echo_agent.py     # EchoAgentHandler — minimal reference implementation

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

Send a request to the built-in echo agent:

```bash
curl -s -X POST http://localhost:8000/agents/echo \
  -H "Content-Type: application/json" \
  -H "X-API-Key: my-secret-key" \
  -d '{
    "sessionIdentity": [
      {"type": "sessionReference", "value": "sess-abc123"},
      {"type": "userReference",    "value": "user-xyz789"}
    ],
    "input": {"type": "text", "content": "Hello agent"}
  }' | python3 -m json.tool
```

> The `X-API-Key` header is only required when a key is registered for the path
> in the SQLite database.  See [Authentication](#authentication).

Expected response:

```json
{
  "messageId": "msg-4a2f1c",
  "output": [{"type": "text", "content": "Hello agent"}],
  "debug": [],
  "sessionInfo": {
    "status": "idle",
    "conversationState": "ACTIVE",
    "userReference": "user-xyz789",
    "sessionReference": "sess-abc123",
    "userId": "a1b2c3d4",
    "sessionId": "e5f6a7b8",
    "runId": "c9d0e1f2",
    "appId": "app-001",
    "output": {"type": "text", "content": "Hello agent"}
  }
}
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
uv run --group dev pytest -v                                                         # all tests
uv run --group dev pytest tests/test_app.py::test_post_returns_200                  # single test
uv run --group dev pytest tests/ --cov=kore_external_agent_sdk --cov-report=term    # with coverage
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
| `APP_ID` | `app-001` | Application identifier embedded in every response's `sessionInfo.appId`. |
| `DB_PATH` | `agent_api.db` | Path to the SQLite database file for API key storage. |

`APP_ID` resolution priority (highest to lowest):

1. Explicit `app_id` argument passed to `router.register()`
2. `APP_ID` environment variable
3. Hard-coded default `"app-001"`

---

## Authentication

When an API key is registered for an agent path, every request to that path must
include a matching `X-API-Key` header.

### Registering a key

Keys are stored in the SQLite database (`DB_PATH`, default `agent_api.db`):

```bash
sqlite3 agent_api.db \
  "INSERT INTO api_keys VALUES ('/agents/echo', 'my-secret-key');"
```

### Making authenticated requests

```bash
curl -s -X POST http://localhost:8000/agents/echo \
  -H "Content-Type: application/json" \
  -H "X-API-Key: my-secret-key" \
  -d '{"sessionIdentity":[{"type":"sessionReference","value":"s"},{"type":"userReference","value":"u"}],"input":{"type":"text","content":"hi"}}'
```

### Key lookup behaviour

| Condition | Result |
|---|---|
| Header matches registered key | 200 (request proceeds) |
| Header missing or wrong | 401 `{"detail":"Invalid or missing X-API-Key header"}` |
| No key registered for the path | 401 |
| Path is `/docs`, `/redoc`, or `/openapi.json` | Always allowed |

Keys are cached in-process on first lookup. Add a key to the database and restart
the server for it to take effect.

---

## Building Your Own Agent

### Step 1 — Subclass BaseAgentHandler

Create a new file (e.g. `my_agent.py`) and subclass `BaseAgentHandler`.  The only
method you **must** implement is `process()`.  The router handles all infrastructure
(session validation, ID generation, debug enforcement, error handling) — your code
only fills in `response.output`.

```python
from kore_external_agent_sdk import BaseAgentHandler
from kore_external_agent_sdk.models import AgentRequest, AgentResponse, OutputItem

class MyAgent(BaseAgentHandler):
    async def process(
        self, request: AgentRequest, response: AgentResponse
    ) -> AgentResponse:
        # Access the caller's text via request.input[0].content
        user_text = request.input[0].content

        # Build your response — must set at least one OutputItem
        response.output = [
            OutputItem(type="text", content=f"You said: {user_text}")
        ]
        return response
```

`response` arrives **pre-populated** with:

- `messageId` — protocol tracking ID (do not change)
- `sessionInfo` — all IDs already set; `sessionReference` and `userReference` echoed
  from the request
- `output` — empty list (you must populate this)
- `debug` — empty list (optionally populate; the router applies fallback thoughts if empty)

### Step 2 — Register with AgentRouter

Wire your handler into `app.py`:

```python
from my_agent import MyAgent
from kore_external_agent_sdk import AgentLogger, AgentRouter, RequestLoggingMiddleware
from fastapi import FastAPI
import logging, os
from contextlib import asynccontextmanager

logger = AgentLogger(name="agent_api", level=logging.INFO)

@asynccontextmanager
async def lifespan(app: FastAPI):
    level = getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO)
    router.update_log_level(level)
    await router.startup()
    logger.info("Ready")
    yield
    await router.shutdown()

app = FastAPI(lifespan=lifespan)
app.add_middleware(RequestLoggingMiddleware, logger=logger)

router = AgentRouter(app, logger)
router.register("my-agent", MyAgent())
# → POST /agents/my-agent
```

Multiple agents can be registered on the same `app`:

```python
router.register("echo",     EchoAgentHandler())
router.register("my-agent", MyAgent())
router.register("prod",     MyAgent(), app_id="kore-app-xyz")
# → POST /agents/echo
# → POST /agents/my-agent
# → POST /agents/prod  (with a pinned appId)
```

### Step 3 — Lifecycle hooks

Override `on_startup()` and/or `on_shutdown()` for async initialisation and cleanup.
Both have working defaults (they log an INFO message), so overriding is optional.

```python
class MyAgent(BaseAgentHandler):

    async def on_startup(self) -> None:
        self.logger.info("Connecting to database...")
        self.db = await Database.connect(os.environ["DATABASE_URL"])

    async def on_shutdown(self) -> None:
        self.logger.info("Closing database connection...")
        await self.db.disconnect()

    async def process(
        self, request: AgentRequest, response: AgentResponse
    ) -> AgentResponse:
        rows = await self.db.fetch("SELECT answer FROM kb WHERE q = $1",
                                   request.input[0].content)
        response.output = [
            OutputItem(type="text", content=rows[0]["answer"] if rows else "No answer found.")
        ]
        return response
```

`on_startup()` is called by `router.startup()` during FastAPI's lifespan startup event.
`on_shutdown()` is called by `router.shutdown()` during lifespan shutdown.

### Step 4 — Custom debug thoughts

When `debugMode` is `"full"` or `"thoughts"` and your `process()` does not set
`response.debug`, the router calls `get_debug_thoughts()` as a fallback.  Override
it to return agent-specific reasoning traces, or return `[]` to suppress all fallback output.

```python
class MyAgent(BaseAgentHandler):

    def get_debug_thoughts(self, content: str) -> list[DebugItem]:
        return [
            DebugItem(type="thought", content=f"Received query: {content!r}"),
            DebugItem(type="thought", content="Searching knowledge base..."),
            DebugItem(type="thought", content="Ranking results by relevance..."),
        ]
```

Alternatively, populate `response.debug` directly inside `process()` for dynamic,
per-request thought traces:

```python
async def process(
    self, request: AgentRequest, response: AgentResponse
) -> AgentResponse:
    response.debug = [
        DebugItem(type="thought", content=f"Query length: {len(request.input[0].content)}"),
    ]
    response.output = [OutputItem(type="text", content="...")]
    return response
```

### Handler contract reference

The table below documents every field on the pre-populated `response` and what a
handler is expected (or permitted) to do with it.

| Field | Pre-populated value | Handler may change? | Notes |
|---|---|---|---|
| `messageId` | `msg-{uuid6}` | No | Protocol tracking ID — set once by SDK |
| `output` | `[]` | **Must populate** | Primary handler responsibility |
| `debug` | `[]` | Optionally | Router applies `get_debug_thoughts()` fallback if still empty |
| `sessionInfo.userReference` | echoed from request | No | Protocol contract |
| `sessionInfo.sessionReference` | echoed from request | No | Protocol contract |
| `sessionInfo.userId` | `uuid8` | Rarely | Override for stable user-system lookup |
| `sessionInfo.sessionId` | `uuid8` | Rarely | Override for persistent session tracking |
| `sessionInfo.runId` | `uuid8` | Rarely | Override to correlate with an internal trace |
| `sessionInfo.appId` | resolved at `register()` | No | Scoped per registration, not global |
| `sessionInfo.status` | `"idle"` | Yes | Set to `"error"` on failure or `"busy"` for async |
| `sessionInfo.conversationState` | `"ACTIVE"` | Yes | Set to `"COMPLETED"` to signal end of conversation |
| `sessionInfo.output` | empty `""` | No | Router mirrors `output[0]` here automatically |

---

## Logging Configuration

The SDK uses `AgentLogger`, a thin wrapper around Python's stdlib `logging` module.

**Log format:**
```
YYYY-MM-DDTHH:MM:SS LEVEL    name  message key1=val1 key2=val2
```

Each registered agent gets its own named logger (e.g. `echo`, `my-agent`) so
log lines clearly identify which agent produced them.  The router itself logs
under the name passed to `AgentLogger(name=...)` in `app.py` (default: `agent_api`).

**`LOG_LEVEL` behaviour:**

| Level | What is logged |
|---|---|
| `DEBUG` | Request bodies, internal handler traces, route registration events |
| `INFO` (default) | Request start/completion with method, URL, status, duration, request ID |
| `WARNING` | Session identity validation failures |
| `ERROR` | Unexpected exceptions with type and message |

**INFO-level example:**
```
2026-02-21T12:00:01 INFO     agent_api  Request started method=POST url=http://localhost:8000/agents/echo client_ip=127.0.0.1 request_id=a1b2c3d4
2026-02-21T12:00:01 INFO     echo       Agent starting up agent_name=echo
2026-02-21T12:00:01 INFO     echo       Agent response assembled agent=echo request_id=a1b2c3d4 message_id=msg-4f9e12
2026-02-21T12:00:01 INFO     agent_api  Request completed method=POST url=http://localhost:8000/agents/echo status_code=200 duration_ms=3.42 request_id=a1b2c3d4
```

**Additional DEBUG line:**
```
2026-02-21T12:00:01 DEBUG    agent_api  Request body request_id=a1b2c3d4 body={"sessionIdentity": ...}
2026-02-21T12:00:01 DEBUG    agent_api  Agent route registered name=echo path=/agents/echo
```

The lifespan hook calls `router.update_log_level(level)` which propagates the resolved
`LOG_LEVEL` to the router logger and every registered handler logger in one call,
ensuring the correct level is effective in all worker modes.

---

## API Reference

### `POST /agents/{name}`

Receives a Kore.ai external agent request and returns a structured response.
`{name}` matches the string passed to `router.register(name, handler)`.

The built-in server ships with one registered agent: `POST /agents/echo`.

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
    "streamMode": "messages"       // "tokens" | "messages"  (default: "messages")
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
| `stream.streamMode` | enum | ❌ | `"tokens"` \| `"messages"` (default) |

#### Response body

```jsonc
{
  "messageId": "msg-4a2f1c",
  "output": [{"type": "text", "content": "Hello agent"}],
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
    "output": {"type": "text", "content": "Hello agent"}
  }
}
```

#### Debug response example

With `"debugMode": "full"` or `"thoughts"`:

```jsonc
{
  "messageId": "msg-4a2f1c",
  "output": [{"type": "text", "content": "Hello agent"}],
  "debug": [
    {"type": "thought", "content": "Analyzing the query..."},
    {"type": "thought", "content": "Processing data..."}
  ],
  "sessionInfo": { "..." }
}
```

#### Error responses

| Status | Condition |
|---|---|
| `422` | Missing required fields, invalid enum value, or `sessionIdentity` missing either entry |
| `500` | Unexpected server error |

---

## SDK Usage

### Minimal wiring (no handler customisation)

```python
import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from examples.echo_agent import EchoAgentHandler
from kore_external_agent_sdk import AgentLogger, AgentRouter, RequestLoggingMiddleware

log_level = getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO)
logger = AgentLogger(name="my_app", level=log_level)

@asynccontextmanager
async def lifespan(app: FastAPI):
    level = getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO)
    router.update_log_level(level)
    await router.startup()
    logger.info("Ready")
    yield
    await router.shutdown()

app = FastAPI(lifespan=lifespan)
app.add_middleware(RequestLoggingMiddleware, logger=logger)

router = AgentRouter(app, logger)
router.register("echo", EchoAgentHandler())
# → POST /agents/echo
```

### Using AgentLogger standalone

```python
import logging
from kore_external_agent_sdk import AgentLogger

logger = AgentLogger(name="my_service", level=logging.DEBUG)
logger.info("Server started", host="0.0.0.0", port=8000)
# → 2026-02-21T12:00:00 INFO     my_service Server started host=0.0.0.0 port=8000

logger.debug("Request details", path="/agents/echo", body_size=128)
logger.warning("Slow response", duration_ms=1200, threshold_ms=1000)
logger.error("Connection failed", host="db.internal", reason="timeout")
```

Multiple `AgentLogger` instances with the same name share a single underlying
`logging.Logger` handler — no duplicate output.

---

## Running Tests

```bash
# Run the full suite
./run.sh test

# Run with coverage (fails if < 90%)
./run.sh test-cov

# Run a single test
uv run --group dev pytest tests/test_app.py::test_post_returns_200

# Run only handler unit tests
uv run --group dev pytest tests/test_handler.py -v
```

Test files:

| File | What it covers |
|---|---|
| `tests/test_app.py` | End-to-end happy path, validation errors, debug modes, stream field |
| `tests/test_sdk.py` | `AgentLogger`, `RequestLoggingMiddleware`, exception path, input coercion |
| `tests/test_handler.py` | `BaseAgentHandler` contract, `EchoAgentHandler`, `AgentRouter` lifecycle, multi-agent integration |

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

- **`enums.py`** — all typed enum constants (`DebugMode`, `StreamMode`, `InputType`, `SessionIdentityType`)
- **`models.py`** — Pydantic v2 request/response models; `AgentRequest` uses `extra="ignore"` and
  a `field_validator` to coerce a bare input object into a list
- **`logger.py`** — `AgentLogger`: stdlib wrapper, ISO-8601 timestamps, `key=value` extras,
  single-handler-per-name guarantee (safe to construct multiple times with the same name)
- **`middleware.py`** — `RequestLoggingMiddleware`: attaches `request_id` to `request.state`,
  logs body at DEBUG, logs start/completion with timing at INFO; `ApiKeyMiddleware`: validates
  `X-API-Key` header against `ApiKeyStore`, rejects unknown paths with 401
- **`key_store.py`** — `ApiKeyStore`: SQLite-backed per-path key lookup with in-process dict cache
- **`handler.py`** — `BaseAgentHandler`: abstract base class; subclasses implement `process()` and
  optionally `on_startup()`, `on_shutdown()`, `get_debug_thoughts()`; a per-instance logger is
  created at construction time named after the concrete subclass
- **`router.py`** — `AgentRouter`: multi-agent registry; `register(name, handler)` stores the
  handler, resolves `app_id`, replaces the handler's logger with one named after `name`, and
  registers `POST /agents/{name}`; all infrastructure runs in `_handle_request()` before and after
  delegating to `handler.process()`
- **`examples/echo_agent.py`** — `EchoAgentHandler`: the simplest possible `BaseAgentHandler`
  implementation; use as a copy-paste starting point
- **`app.py`** — entry point; bootstraps logger, lifespan hook (calls `router.startup()` /
  `router.shutdown()` and re-applies `LOG_LEVEL`), middleware, and registers the echo agent

**ID generation:** UUIDs truncated to hex prefixes — `messageId` uses 6 chars (`msg-{6}`),
session/user/run IDs use 8 chars.

**Import graph (no circular imports):**
```
models.py, logger.py, enums.py   ← no intra-SDK deps
key_store.py                     ← stdlib only (asyncio, sqlite3)
handler.py                       ← models.py, logger.py
middleware.py                    ← key_store.py, logger.py, starlette
router.py                        ← handler.py, enums.py, logger.py, models.py
__init__.py                      ← all SDK modules
examples/echo_agent.py           ← kore_external_agent_sdk
app.py                           ← kore_external_agent_sdk, examples.echo_agent
```
