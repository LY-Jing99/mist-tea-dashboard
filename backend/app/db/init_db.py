from __future__ import annotations

import sqlite3
from pathlib import Path

from app.core.config import get_settings

SCHEMA_FILE = Path(__file__).resolve().parents[1] / "sql" / "schema.sql"


def init_db(db_path: str | Path | None = None) -> Path:
    """Create the P1 foundation schema if it does not exist.

    The full 15-table V1 schema will be added in P2. This function is
    idempotent and safe to run on every application start.
    """
    settings = get_settings()
    path = Path(db_path or settings.db_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    schema_sql = SCHEMA_FILE.read_text(encoding="utf-8")
    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(schema_sql)
        conn.commit()
    finally:
        conn.close()
    return path


def schema_version(db_path: str | Path | None = None) -> int | None:
    path = Path(db_path or get_settings().db_path).resolve()
    if not path.exists():
        return None
    conn = sqlite3.connect(path)
    try:
        row = conn.execute(
            "SELECT MAX(version) AS version FROM schema_version"
        ).fetchone()
        return int(row[0]) if row and row[0] is not None else None
    except sqlite3.OperationalError:
        return None
    finally:
        conn.close()
