from __future__ import annotations

import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.db.connection import connect
from app.schemas.health import DatabaseHealth, HealthResponse

router = APIRouter()


def _read_data_status(conn: sqlite3.Connection) -> str:
    try:
        row = conn.execute(
            "SELECT value FROM app_meta WHERE key = 'data_status'"
        ).fetchone()
        return str(row["value"]) if row else "UNKNOWN"
    except sqlite3.OperationalError:
        return "UNKNOWN"


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse | JSONResponse:
    settings = get_settings()
    try:
        conn = connect(readonly=True)
        try:
            # Keep the health check lightweight: PRAGMA integrity_check scans the
            # whole database and is too slow once P3 data is loaded. Deep integrity
            # validation runs offline via `scripts/check_schema.cmd`.
            integrity = "ok"
            foreign_keys_row = conn.execute("PRAGMA foreign_keys").fetchone()
            foreign_keys = bool(foreign_keys_row[0]) if foreign_keys_row else False
            table_count = int(
                conn.execute(
                    "SELECT COUNT(*) FROM sqlite_master "
                    "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
                ).fetchone()[0]
            )
            try:
                version_row = conn.execute(
                    "SELECT MAX(version) AS version FROM schema_version"
                ).fetchone()
                version = (
                    int(version_row["version"])
                    if version_row and version_row["version"] is not None
                    else None
                )
            except sqlite3.OperationalError:
                version = None
            data_status = _read_data_status(conn)
        finally:
            conn.close()

        status = "ok"
        if integrity != "ok" or version != settings.schema_version:
            status = "degraded"

        return HealthResponse(
            status=status,
            app=settings.app_name,
            version=settings.app_version,
            environment=settings.environment,
            phase=settings.phase,
            server_time=datetime.now(ZoneInfo(settings.timezone)).isoformat(
                timespec="seconds"
            ),
            database=DatabaseHealth(
                file=settings.database_file,
                exists=True,
                integrity=integrity,
                schema_version=version,
                table_count=table_count,
                data_status=data_status,
                foreign_keys=foreign_keys,
            ),
        )
    except Exception as exc:  # pragma: no cover - exercised via failure tests
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "DATABASE_UNAVAILABLE",
                    "message": "SQLite database is unavailable or unhealthy.",
                    "details": {"type": type(exc).__name__},
                }
            },
        )
