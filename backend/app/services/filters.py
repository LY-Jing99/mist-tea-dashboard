from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from fastapi import HTTPException

VALID_STATUS_CLAUSE = "o.status IN ('PAID','COMPLETED','PARTIAL_REFUND','REFUNDED')"


@dataclass(frozen=True)
class Filters:
    start: date
    end: date
    region_id: int | None = None
    branch_id: int | None = None
    store_id: int | None = None
    ownership_type: str | None = None
    channel_id: int | None = None
    category: str | None = None

    @property
    def needs_store_join(self) -> bool:
        return any(
            x is not None
            for x in (self.region_id, self.branch_id, self.store_id, self.ownership_type)
        )

    def order_scope(self) -> tuple[str, str, dict]:
        """Return (store_join_sql, where_sql, params) for fact_orders o."""
        join = ""
        if self.needs_store_join:
            join = "JOIN dim_store s ON s.store_id = o.store_id"
        clauses = [VALID_STATUS_CLAUSE, "o.order_date_key BETWEEN :start AND :end"]
        params: dict = {"start": self.start.isoformat(), "end": self.end.isoformat()}
        if self.region_id is not None:
            clauses.append("s.region_id = :region_id")
            params["region_id"] = self.region_id
        if self.branch_id is not None:
            clauses.append("s.branch_id = :branch_id")
            params["branch_id"] = self.branch_id
        if self.store_id is not None:
            clauses.append("o.store_id = :store_id")
            params["store_id"] = self.store_id
        if self.ownership_type is not None:
            clauses.append("s.ownership_type = :ownership_type")
            params["ownership_type"] = self.ownership_type
        if self.channel_id is not None:
            clauses.append("o.channel_id = :channel_id")
            params["channel_id"] = self.channel_id
        return join, " AND ".join(clauses), params


def _to_date(value: str | None, default: date) -> date:
    if value is None:
        return default
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"日期格式应为 YYYY-MM-DD：{value}") from exc


def _to_positive_int(value: str | int | None, name: str) -> int | None:
    if value in (None, ""):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"{name} 必须为正整数") from exc
    if parsed <= 0:
        raise HTTPException(status_code=422, detail=f"{name} 必须为正整数")
    return parsed


def parse_filters(
    start_date: str | None = None,
    end_date: str | None = None,
    region_id: int | None = None,
    branch_id: int | None = None,
    store_id: int | None = None,
    ownership_type: str | None = None,
    channel_id: int | None = None,
    product_category: str | None = None,
) -> Filters:
    start = _to_date(start_date, date(2026, 1, 1))
    end = _to_date(end_date, date(2026, 12, 31))
    if start > end:
        raise HTTPException(status_code=422, detail="start_date 不能晚于 end_date")

    ownership = ownership_type.strip().upper() if ownership_type else None
    if ownership is not None and ownership not in {"DIRECT", "FRANCHISE"}:
        raise HTTPException(status_code=422, detail="ownership_type 仅支持 DIRECT 或 FRANCHISE")

    return Filters(
        start=start,
        end=end,
        region_id=_to_positive_int(region_id, "region_id"),
        branch_id=_to_positive_int(branch_id, "branch_id"),
        store_id=_to_positive_int(store_id, "store_id"),
        ownership_type=ownership,
        channel_id=_to_positive_int(channel_id, "channel_id"),
        category=product_category.strip() if product_category else None,
    )
