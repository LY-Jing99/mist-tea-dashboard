from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_db
from app.repositories.sales import region_summary
from app.services.filters import parse_filters

router = APIRouter()


@router.get("/regions")
def regions(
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
    return {"data": region_summary(conn, filters)}


@router.get("/regions/{region_id}")
def region_detail(
    region_id: int,
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    ownership_type: str | None = Query(default=None),
    channel_id: int | None = Query(default=None),
    product_category: str | None = Query(default=None),
):
    filters = parse_filters(
        start_date, end_date, region_id, None, None,
        ownership_type, channel_id, product_category,
    )
    rows = region_summary(conn, filters)
    if not rows:
        raise HTTPException(status_code=404, detail=f"区域 {region_id} 不存在")
    return {"data": rows[0]}
