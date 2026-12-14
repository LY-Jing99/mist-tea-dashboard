from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_db
from app.repositories.sales import channel_mix, monthly_trend, ownership_mix, sales_summary
from app.services.filters import parse_filters

router = APIRouter()


@router.get("/overview/kpis")
def overview_kpis(
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    region_id: int | None = Query(default=None),
    branch_id: int | None = Query(default=None),
    store_id: int | None = Query(default=None),
    ownership_type: str | None = Query(default=None),
    channel_id: int | None = Query(default=None),
    product_category: str | None = Query(default=None),
):
    filters = parse_filters(
        start_date, end_date, region_id, branch_id, store_id,
        ownership_type, channel_id, product_category,
    )
    summary = sales_summary(conn, filters)
    trend = monthly_trend(conn, filters)
    mom = None
    if len(trend) >= 2:
        prev = trend[-2]["net_sales"]
        cur = trend[-1]["net_sales"]
        if prev:
            mom = round((cur - prev) / prev, 4)
    return {
        "data": {**summary, "mom": mom},
        "meta": {
            "period": {"start": filters.start.isoformat(), "end": filters.end.isoformat()},
            "filters": {
                "region_id": filters.region_id,
                "branch_id": filters.branch_id,
                "store_id": filters.store_id,
                "ownership_type": filters.ownership_type,
                "channel_id": filters.channel_id,
                "product_category": filters.category,
            },
        },
    }


@router.get("/overview/trend")
def overview_trend(
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    region_id: int | None = Query(default=None),
    branch_id: int | None = Query(default=None),
    store_id: int | None = Query(default=None),
    ownership_type: str | None = Query(default=None),
    channel_id: int | None = Query(default=None),
    product_category: str | None = Query(default=None),
):
    filters = parse_filters(
        start_date, end_date, region_id, branch_id, store_id,
        ownership_type, channel_id, product_category,
    )
    return {"data": monthly_trend(conn, filters)}


@router.get("/overview/mix")
def overview_mix(
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    region_id: int | None = Query(default=None),
    branch_id: int | None = Query(default=None),
    store_id: int | None = Query(default=None),
    ownership_type: str | None = Query(default=None),
    channel_id: int | None = Query(default=None),
    product_category: str | None = Query(default=None),
):
    filters = parse_filters(
        start_date, end_date, region_id, branch_id, store_id,
        ownership_type, channel_id, product_category,
    )
    return {
        "data": {
            "channels": channel_mix(conn, filters),
            "ownership": ownership_mix(conn, filters),
        }
    }
