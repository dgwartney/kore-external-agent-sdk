"""SQLite-backed API key store with in-process cache for ApiKeyMiddleware."""
import asyncio
import sqlite3


class ApiKeyStore:
    """Looks up per-path API keys from SQLite with an in-process dict cache.

    The database is initialised (table created if absent) at construction time.
    The first lookup for a given path queries SQLite and stores the result
    (including ``None`` for unknown paths) in the cache for the remainder of
    the process lifetime.  Subsequent lookups are served from the cache only.

    Schema (single table, created automatically)::

        CREATE TABLE IF NOT EXISTS api_keys (
            path    TEXT PRIMARY KEY,
            api_key TEXT NOT NULL
        );

    Operator provisioning example::

        sqlite3 agent_api.db "INSERT INTO api_keys VALUES ('/agents/echo', 'my-secret');"

    Args:
        db_path: Filesystem path to the SQLite database file.
            Created automatically if it does not exist.
    """

    def __init__(self, db_path: str = "agent_api.db") -> None:
        self._db_path = db_path
        self._cache: dict[str, str | None] = {}
        self._init_db()

    def _init_db(self) -> None:
        """Create the api_keys table if it does not already exist."""
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS api_keys (
                    path    TEXT PRIMARY KEY,
                    api_key TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _lookup_sync(self, path: str) -> str | None:
        """Synchronous DB lookup — called via asyncio.to_thread from async code."""
        with sqlite3.connect(self._db_path) as conn:
            row = conn.execute(
                "SELECT api_key FROM api_keys WHERE path = ?", (path,)
            ).fetchone()
        key = row[0] if row else None
        self._cache[path] = key   # cache hit or "no entry" sentinel
        return key

    async def get_key(self, path: str) -> str | None:
        """Return the API key registered for *path*, or ``None`` if none exists.

        Checks the in-process cache first.  On a cache miss the SQLite query
        runs in a thread pool (``asyncio.to_thread``) to avoid blocking the
        event loop.  The result is cached for the process lifetime regardless
        of whether a key was found.

        Args:
            path: The URL path to look up (e.g. ``"/agents/echo"``).

        Returns:
            The registered key string, or ``None`` if no key is registered.
        """
        if path in self._cache:
            return self._cache[path]
        return await asyncio.to_thread(self._lookup_sync, path)
