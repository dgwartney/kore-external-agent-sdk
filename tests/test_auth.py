"""
Tests for ApiKeyMiddleware and ApiKeyStore.
Each test uses a fresh tmp SQLite file and a fresh FastAPI + TestClient to
avoid state leakage between tests.
"""
import logging
import sqlite3
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from examples.echo_agent import EchoAgentHandler
from kore_external_agent_sdk import AgentLogger, AgentRouter, ApiKeyMiddleware, ApiKeyStore

VALID_PAYLOAD = {
    "sessionIdentity": [
        {"type": "sessionReference", "value": "sess-abc123"},
        {"type": "userReference",    "value": "user-xyz789"},
    ],
    "input": {"type": "text", "content": "Hello agent"},
}

AGENT_PATH = "/agents/echo"


def _make_client(key_store: ApiKeyStore) -> TestClient:
    _app = FastAPI()
    _logger = AgentLogger(name="test_auth", level=logging.INFO)
    _router = AgentRouter(_app, _logger)
    _router.register("echo", EchoAgentHandler())
    _app.add_middleware(ApiKeyMiddleware, key_store=key_store, logger=_logger)
    return TestClient(_app)


def _seed_key(db_path: str, path: str, key: str) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO api_keys (path, api_key) VALUES (?, ?)", (path, key)
        )
        conn.commit()


# ── Middleware behaviour ───────────────────────────────────────────────────────

def test_valid_key_returns_200(tmp_path):
    db = str(tmp_path / "keys.db")
    store = ApiKeyStore(db_path=db)
    _seed_key(db, AGENT_PATH, "secret")
    client = _make_client(store)
    r = client.post(AGENT_PATH, json=VALID_PAYLOAD, headers={"X-API-Key": "secret"})
    assert r.status_code == 200


def test_missing_header_returns_401(tmp_path):
    db = str(tmp_path / "keys.db")
    store = ApiKeyStore(db_path=db)
    _seed_key(db, AGENT_PATH, "secret")
    client = _make_client(store)
    r = client.post(AGENT_PATH, json=VALID_PAYLOAD)
    assert r.status_code == 401


def test_wrong_key_returns_401(tmp_path):
    db = str(tmp_path / "keys.db")
    store = ApiKeyStore(db_path=db)
    _seed_key(db, AGENT_PATH, "secret")
    client = _make_client(store)
    r = client.post(AGENT_PATH, json=VALID_PAYLOAD, headers={"X-API-Key": "wrong"})
    assert r.status_code == 401


def test_401_body_has_detail_key(tmp_path):
    db = str(tmp_path / "keys.db")
    store = ApiKeyStore(db_path=db)
    _seed_key(db, AGENT_PATH, "secret")
    client = _make_client(store)
    r = client.post(AGENT_PATH, json=VALID_PAYLOAD, headers={"X-API-Key": "bad"})
    assert r.status_code == 401
    assert "detail" in r.json()


def test_no_key_registered_for_path_returns_401(tmp_path):
    db = str(tmp_path / "keys.db")
    store = ApiKeyStore(db_path=db)
    # no key inserted — path is unknown
    client = _make_client(store)
    r = client.post(AGENT_PATH, json=VALID_PAYLOAD, headers={"X-API-Key": "anything"})
    assert r.status_code == 401


def test_docs_exempt_from_auth(tmp_path):
    db = str(tmp_path / "keys.db")
    store = ApiKeyStore(db_path=db)
    client = _make_client(store)
    r = client.get("/docs")
    # FastAPI returns 200 for /docs regardless of auth
    assert r.status_code == 200


def test_openapi_exempt_from_auth(tmp_path):
    db = str(tmp_path / "keys.db")
    store = ApiKeyStore(db_path=db)
    client = _make_client(store)
    r = client.get("/openapi.json")
    assert r.status_code == 200


# ── Cache behaviour ────────────────────────────────────────────────────────────

def test_cache_populated_on_first_lookup(tmp_path):
    db = str(tmp_path / "keys.db")
    store = ApiKeyStore(db_path=db)
    _seed_key(db, AGENT_PATH, "secret")
    client = _make_client(store)
    client.post(AGENT_PATH, json=VALID_PAYLOAD, headers={"X-API-Key": "secret"})
    assert AGENT_PATH in store._cache


def test_cache_hit_avoids_db(tmp_path):
    db = str(tmp_path / "keys.db")
    store = ApiKeyStore(db_path=db)
    _seed_key(db, AGENT_PATH, "secret")
    client = _make_client(store)

    # First request populates cache
    client.post(AGENT_PATH, json=VALID_PAYLOAD, headers={"X-API-Key": "secret"})

    # Second request should use cache — patch _lookup_sync to verify it is NOT called
    with patch.object(store, "_lookup_sync", wraps=store._lookup_sync) as mock_lookup:
        client.post(AGENT_PATH, json=VALID_PAYLOAD, headers={"X-API-Key": "secret"})
        mock_lookup.assert_not_called()


# ── ApiKeyStore unit tests ─────────────────────────────────────────────────────

def test_key_store_init_creates_table(tmp_path):
    db = str(tmp_path / "keys.db")
    ApiKeyStore(db_path=db)
    with sqlite3.connect(db) as conn:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='api_keys'"
        ).fetchone()
    assert tables is not None


@pytest.mark.asyncio
async def test_key_store_get_key_returns_none_for_unknown_path(tmp_path):
    db = str(tmp_path / "keys.db")
    store = ApiKeyStore(db_path=db)
    result = await store.get_key("/agents/unknown")
    assert result is None


@pytest.mark.asyncio
async def test_key_store_get_key_returns_correct_key(tmp_path):
    db = str(tmp_path / "keys.db")
    store = ApiKeyStore(db_path=db)
    _seed_key(db, "/agents/myagent", "my-secret-key")
    result = await store.get_key("/agents/myagent")
    assert result == "my-secret-key"
