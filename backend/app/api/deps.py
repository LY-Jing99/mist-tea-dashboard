from __future__ import annotations

import sqlite3
from collections.abc import Iterator

from app.db.connection import connect


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: read-only database connection."""
    conn = connect(readonly=True)
    try:
        yield conn
    finally:
        conn.close()
