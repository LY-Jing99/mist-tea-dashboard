from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

from app.core.config import get_settings


def _resolve_db_path(db_path: str | Path | None = None) -> Path:
    return Path(db_path or get_settings().db_path).resolve()


def connect(db_path: str | Path | None = None, *, readonly: bool = False) -> sqlite3.Connection:
    """Open a SQLite connection with the project's standard PRAGMAs.

    The API should use ``readonly=True``. The ETL and initialization scripts
    use the default read-write connection.
    """
    path = _resolve_db_path(db_path)
    if readonly:
        if not path.exists():
            raise FileNotFoundError(f"SQLite database does not exist: {path}")
        uri = f"file:{path.as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, check_same_thread=False)

    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    # The host Temp directory can be unwritable (EPERM), which makes SQLite
    # fail with "unable to open database file" on large DELETE/sort operations.
    # Use in-memory temp storage so ETL never depends on the OS temp folder.
    conn.execute("PRAGMA temp_store = MEMORY")
    return conn


def connection_scope(
    db_path: str | Path | None = None, *, readonly: bool = False
) -> Iterator[sqlite3.Connection]:
    conn = connect(db_path, readonly=readonly)
    try:
        yield conn
    finally:
        conn.close()
