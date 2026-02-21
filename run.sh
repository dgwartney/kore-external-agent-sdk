#!/usr/bin/env bash
# =============================================================================
# run.sh — uv task runner for Agent API
# Usage: ./run.sh <command>
# =============================================================================
set -x
set -euo pipefail

CMD="${1:-help}"

case "$CMD" in

  install)
    echo "▶ Syncing all dependencies (runtime + dev)..."
    uv sync --all-groups
    echo "✓ Done. Virtual environment ready at .venv/"
    ;;

  dev)
    echo "▶ Starting development server with hot-reload..."
    echo "  → http://localhost:8000"
    echo "  → http://localhost:8000/docs  (Swagger UI)"
    export LOG_LEVEL="${LOG_LEVEL:-debug}"
    _LOG_LEVEL=$(echo "$LOG_LEVEL" | tr '[:upper:]' '[:lower:]')
    uv run uvicorn app:app --host 0.0.0.0 --port 8000 --reload --log-level "$_LOG_LEVEL"
    ;;

  start)
    echo "▶ Starting production server (4 workers)..."
    export LOG_LEVEL="${LOG_LEVEL:-info}"
    _LOG_LEVEL=$(echo "$LOG_LEVEL" | tr '[:upper:]' '[:lower:]')
    uv run uvicorn app:app --host 0.0.0.0 --port 8000 --workers 4 --log-level "$_LOG_LEVEL"
    ;;

  test)
    echo "▶ Running test suite..."
    uv run --group dev pytest -v
    ;;

  test-cov)
    echo "▶ Running tests with coverage..."
    uv run --group dev pytest -v --cov=kore_external_agent_sdk \
        --cov-report=term-missing --cov-fail-under=90
    ;;

  lint)
    echo "▶ Linting with ruff..."
    uv run --group dev ruff check .
    ;;

  format)
    echo "▶ Formatting with ruff..."
    uv run --group dev ruff format .
    ;;

  lock)
    echo "▶ Regenerating uv.lock..."
    uv lock
    ;;

  update)
    echo "▶ Upgrading all dependencies..."
    uv lock --upgrade
    uv sync --all-groups
    ;;

  help | *)
    cat << HELP

  Agent API — run.sh command reference

  Setup
    install       Install all dependencies via uv sync

  Server
    dev           Start dev server  (hot-reload, port 8000)
    start         Start prod server (4 workers, port 8000)

  Quality
    test          Run pytest test suite
    test-cov      Run tests with coverage (≥90% enforced)
    lint          Check code with ruff
    format        Auto-format code with ruff

  Dependency management
    lock          Regenerate uv.lock from pyproject.toml
    update        Upgrade all deps and re-sync

  Examples
    ./run.sh install
    ./run.sh dev
    ./run.sh test

HELP
    ;;
esac
