# Changelog

All notable changes to this project will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.2.0] - 2026-02-21

### Added
- `ApiKeyStore` — SQLite-backed per-path API key store with in-process dict cache
- `ApiKeyMiddleware` — enforces `X-API-Key` header; unregistered paths denied by default
- `DB_PATH` environment variable controls SQLite file location (default `agent_api.db`)
- `/docs`, `/redoc`, `/openapi.json` always exempt from key check

## [1.1.0] - 2026-02-21

### Added
- `BaseAgentHandler` abstract class with `process()`, `get_debug_thoughts()`,
  `on_startup()`, `on_shutdown()`, and per-instance `self.logger`
- `examples/echo_agent.py` — `EchoAgentHandler` reference implementation
- `AgentRouter` redesigned as multi-agent registry: `register(name, handler, app_id="")`
- Agent endpoints at `POST /agents/{name}` (was `POST /`)
- `router.startup()` / `router.shutdown()` for coordinated lifecycle management
- `router.update_log_level(level)` propagates level to all handler loggers
- `APP_ID` environment variable honoured in `AgentRouter.register()` app_id resolution

### Breaking Changes
- Endpoint moved from `POST /` to `POST /agents/echo`

## [1.0.0] - 2026-02-21

### Added
- Initial release as `kore-external-agent-sdk` PyPI package
- `AgentLogger` — stdlib-backed structured logger with ISO-8601 format and `key=value` extras
- `RequestLoggingMiddleware` — per-request ID generation, body logging at DEBUG, timing
- `AgentRouter` — class-based FastAPI router for the Kore.ai external agent contract
- Pydantic v2 models: `AgentRequest`, `AgentResponse`, and all supporting types
- Enums: `DebugMode`, `StreamMode`, `InputType`, `SessionIdentityType`
- Full docstrings on all public modules, classes, and methods
- 90%+ test coverage enforced via `pytest-cov`
- `LOG_LEVEL` environment variable support; lifespan hook re-applies level after uvicorn startup
- `input` field accepts both single-object and array form via Pydantic validator
- `debug.enable` / `stream.enable` accept both bool and string values
- Unknown request fields (e.g. `metadata`) silently ignored via `ConfigDict(extra="ignore")`

[Unreleased]: https://github.com/your-org/kore-external-agent-sdk/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/your-org/kore-external-agent-sdk/releases/tag/v1.0.0
