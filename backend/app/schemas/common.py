from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ApiMeta(BaseModel):
    data_status: str = Field(description="SIMULATED / NOT_GENERATED / OK")
    phase: str
    currency: str = "CNY"
    timezone: str = "Asia/Shanghai"
    generated_at: datetime


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
