# Agent API

A production-ready, **class-based FastAPI** application managed entirely with [`uv`](https://docs.astral.sh/uv/) — the fast Python package and project manager.

---

## Table of Contents

- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [All Commands](#all-commands)
- [API Reference](#api-reference)
- [Running Tests](#running-tests)
- [Dependency Management](#dependency-management-with-uv)
- [Architecture Notes](#architecture-notes)

---

## Project Structure

```
agent-api/
├── app.py                 # FastAPI application (class-based router)
├── pyproject.toml         # Project metadata, deps, and tool config
├── uv.lock                # Exact locked dependency graph
├── run.sh                 # Convenience task runner
├── sample_request.json    # Ready-to-use curl payload
├── .env.example           # Environment variable reference
├── .gitignore
├── .python-version        # Pinned Python version for uv
├── README.md
└── tests/
    ├── conftest.py        # sys.path bootstrap for pytest
    └── test_app.py        # 22-test suite
```

---

## Prerequisites

| Tool   | Min Version | Install |
|--------|-------------|---------|
| Python | 3.12        | [python.org](https://python.org) |
| uv     | 0.10        | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |

> **uv** manages the virtual environment automatically. You never need to manually run `python -m venv` or `source .venv/bin/activate`.

---

## Quick Start

```bash
# 1. Install all dependencies (runtime + dev)
./run.sh install
# equivalent: uv sync --all-groups

# 2. Start the development server
./run.sh dev
# equivalent: uv run uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

The API is live at **http://localhost:8000**  
Interactive docs at **http://localhost:8000/docs**

---

## All Commands

`run.sh` is the single entrypoint for every common task:

```
Setup
  ./run.sh install       Install all dependencies via uv sync

Server
  ./run.sh dev           Dev server  — hot-reload on :8000
  ./run.sh start         Prod server — 4 workers on :8000

Quality
  ./run.sh test          Run pytest suite
  ./run.sh test-cov      Run pytest with short tracebacks
  ./run.sh lint          Lint with ruff
  ./run.sh format        Auto-format with ruff

Dependency management
  ./run.sh lock          Regenerate uv.lock from pyproject.toml
  ./run.sh update        Upgrade all deps and re-sync
```

Or call `uv run` directly:

```bash
uv run uvicorn app:app --reload                            # dev server
uv run uvicorn app:app --workers 4                         # prod server
uv run --group dev pytest -v                               # all tests
uv run --group dev pytest tests/test_app.py::test_post_returns_200  # single test
```

---

## API Reference

### `POST /`

Accepts a structured agent request and returns a structured agent response.

#### Request Schema

```json
{
  "sessionIdentity": [
    { "type": "sessionReference", "value": "<string>" },
    { "type": "userReference",    "value": "<string>" }
  ],
  "input": {
    "type": "text",
    "content": "User message here"
  },
  "debug": {
    "enable": "true",
    "debugMode": "thoughts"
  },
  "stream": {
    "enable": "false",
    "streamMode": "messages"
  }
}
```

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `sessionIdentity` | array | ✅ | Must contain both `sessionReference` and `userReference` |
| `input.type` | enum | ✅ | `"text"` |
| `input.content` | string | ✅ | User message |
| `debug.debugMode` | enum | ❌ | `"full"` \| `"no"` (default) \| `"thoughts"` |
| `stream.streamMode` | enum | ❌ | `"token"` \| `"messages"` |

#### Response Schema

```json
{
  "messageId": "msg-4a2f1c",
  "output": [
    { "type": "text", "content": "Final answer to: User message here" }
  ],
  "debug": [
    { "type": "thought", "content": "Analyzing the query..." },
    { "type": "thought", "content": "Processing data..." }
  ],
  "sessionInfo": {
    "status": "idle",
    "conversationState": "ACTIVE",
    "userReference": "user-xyz789",
    "sessionReference": "sess-abc123",
    "userId": "a1b2c3d4",
    "sessionId": "e5f6g7h8",
    "runId": "i9j0k1l2",
    "appId": "app-001",
    "output": { "type": "text", "content": "Final answer to: User message here" }
  }
}
```

> `debug` array is only populated when `debugMode` is `"full"` or `"thoughts"`.

#### Test with curl

```bash
curl -X POST http://localhost:8000/ \
  -H "Content-Type: application/json" \
  -d @sample_request.json | jq
```

#### Interactive docs

| URL | Description |
|-----|-------------|
| http://localhost:8000/docs | Swagger UI |
| http://localhost:8000/redoc | ReDoc |
| http://localhost:8000/openapi.json | Raw OpenAPI schema |

---

## Running Tests

```bash
./run.sh test
# or directly:
uv run --group dev pytest -v
```

The suite covers 22 cases across:

- ✅ Happy path — status 200, all fields present and correct
- ✅ Session identity extraction and mapping
- ✅ Debug mode: `full`, `thoughts`, `no`, and omitted
- ✅ Optional `stream` field with both modes
- ✅ Validation errors (422) for every invalid input scenario

---

## Dependency Management with `uv`

| Task | Command |
|------|---------|
| Add a runtime package | `uv add <package>` |
| Add a dev package | `uv add --group dev <package>` |
| Remove a package | `uv remove <package>` |
| Update all packages | `uv lock --upgrade && uv sync --all-groups` |
| List installed packages | `uv pip list` |
| Export requirements.txt | `uv export --no-hashes -o requirements.txt` |

**Why uv?**
- 10–100× faster than pip for installs
- Automatic virtual environment management (`.venv/`)
- `uv.lock` guarantees byte-for-byte reproducible installs across machines
- No need to manually `activate` the venv when using `uv run`

---

## Architecture Notes

The app uses a **class-based router pattern** instead of bare `@app.get()` decorators. The `AgentRouter` class owns all route definitions and handler logic, making it straightforward to add per-router middleware, authentication, or versioning without scattering logic across global decorators.

```python
class AgentRouter:
    def __init__(self, app: FastAPI) -> None:
        self.app = app
        self._register_routes()          # all routes wired at init

    def _register_routes(self) -> None:
        self.app.add_api_route("/", self.handle_agent_request, methods=["POST"])

    async def handle_agent_request(self, payload: AgentRequest) -> AgentResponse:
        ...                              # all business logic lives here
```

All request/response shapes are enforced at the boundary via **Pydantic v2 models** with strict enum validation — invalid payloads are rejected with a structured 422 before reaching handler code.
