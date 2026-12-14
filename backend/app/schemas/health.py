from __future__ import annotations

from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    file: str
    exists: bool
    integrity: str
    schema_version: int | None
    table_count: int
    data_status: str
    foreign_keys: bool


class HealthResponse(BaseModel):
    status: str = Field(description="ok / degraded / error")
    app: str
    version: str
    environment: str
    phase: str
    server_time: str
    database: DatabaseHealth
