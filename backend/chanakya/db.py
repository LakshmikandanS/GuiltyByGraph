"""SQLite access. One file, one connection, one lock.

Each module registers its own tables once, at import time::

    from chanakya import db
    db.register("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, ...);")

and then uses ``db.one``, ``db.all``, ``db.run`` and ``db.tx``.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

_schemas: list[str] = []
_lock = threading.RLock()
_conn: sqlite3.Connection | None = None


def default_path() -> str:
    return os.environ.get("CHANAKYA_DB", str(Path(__file__).resolve().parents[1] / "chanakya.db"))


def register(schema: str) -> None:
    with _lock:
        _schemas.append(schema)
        if _conn is not None:
            _conn.executescript(schema)


def connect(path: str | None = None) -> sqlite3.Connection:
    """Open the database. Tests call this with ":memory:"."""
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
        _conn = sqlite3.connect(path or default_path(), check_same_thread=False, isolation_level=None)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA foreign_keys=ON")
        for schema in _schemas:
            _conn.executescript(schema)
        return _conn


def _connection() -> sqlite3.Connection:
    return _conn if _conn is not None else connect()


def all(sql: str, *args: Any) -> list[dict[str, Any]]:  # noqa: A001
    with _lock:
        return [dict(r) for r in _connection().execute(sql, args).fetchall()]


def one(sql: str, *args: Any) -> dict[str, Any] | None:
    with _lock:
        row = _connection().execute(sql, args).fetchone()
        return dict(row) if row else None


def run(sql: str, *args: Any) -> int:
    """Execute a write. Returns the number of changed rows."""
    with _lock:
        return _connection().execute(sql, args).rowcount


@contextmanager
def tx() -> Iterator[None]:
    """All writes inside either happen together or not at all."""
    with _lock:
        c = _connection()
        if c.in_transaction:
            yield
            return
        c.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            c.execute("ROLLBACK")
            raise
        c.execute("COMMIT")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


def now() -> float:
    return time.time()


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def loads(text: str | None, default: Any = None) -> Any:
    return json.loads(text) if text else default
