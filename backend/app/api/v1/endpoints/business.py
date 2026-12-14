from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query

from app.analytics.metrics import finance_metrics
from app.api.deps import get_db
from app.repositories.business import branches as repo_branches
from app.repositories.business import budgets as repo_budgets
from app.repositories.business import channels as repo_channels
from app.repositories.business import customers as repo_customers
from app.repositories.business import marketing as repo_marketing
from app.repositories.business import products as repo_products
from app.repositories.business import store_detail as repo_store_detail
from app.repositories.business import stores as repo_stores
from app.services.filters import parse_filters

router = APIRouter()


def _filters(
    start_date, end_date, region_id, branch_id, store_id,
    ownership_type, channel_id, product_category,
):
    return parse_filters(
        start_date, end_date, region_id, branch_id, store_id,
        ownership_type, channel_id, product_category,
    )


@router.get("/branches")
def branches(
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    region_id: int | None = Query(default=None),
    ownership_type: str | None = Query(default=None),
):
    filters = parse_filters(start_date, end_date, region_id, None, None, ownership_type, None, None)
    return {"data": repo_branches(conn, filters)}


@router.get("/stores")
def stores(
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    region_id: int | None = Query(default=None),
    branch_id: int | None = Query(default=None),
    store_id: int | None = Query(default=None),
    ownership_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort: str = Query(default="-net_sales"),
):
    filters = _filters(start_date, end_date, region_id, branch_id, store_id, ownership_type, None, None)
    return {"data": repo_stores(conn, filters, page, page_size, sort)}


@router.get("/stores/{store_id}")
def store_detail(
    store_id: int,
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
):
    filters = parse_filters(start_date, end_date, None, None, None, None, None, None)
    row = repo_store_detail(conn, store_id, filters)
    if row is None:
        raise HTTPException(status_code=404, detail=f"门店 {store_id} 不存在")
    return {"data": row}


@router.get("/products")
def products(
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    region_id: int | None = Query(default=None),
    branch_id: int | None = Query(default=None),
    store_id: int | None = Query(default=None),
    ownership_type: str | None = Query(default=None),
    channel_id: int | None = Query(default=None),
    product_category: str | None = Query(default=None),
    sort: str = Query(default="-net_sales"),
):
    filters = _filters(start_date, end_date, region_id, branch_id, store_id, ownership_type, channel_id, product_category)
    return {"data": repo_products(conn, filters, sort)}


@router.get("/channels")
def channels(
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    region_id: int | None = Query(default=None),
    branch_id: int | None = Query(default=None),
    store_id: int | None = Query(default=None),
    ownership_type: str | None = Query(default=None),
    product_category: str | None = Query(default=None),
):
    filters = _filters(start_date, end_date, region_id, branch_id, store_id, ownership_type, None, product_category)
    return {"data": repo_channels(conn, filters)}


@router.get("/customers")
def customers(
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
    filters = _filters(start_date, end_date, region_id, branch_id, store_id, ownership_type, channel_id, product_category)
    return {"data": repo_customers(conn, filters)}


@router.get("/marketing")
def marketing(
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    region_id: int | None = Query(default=None),
    branch_id: int | None = Query(default=None),
    store_id: int | None = Query(default=None),
    ownership_type: str | None = Query(default=None),
):
    filters = _filters(start_date, end_date, region_id, branch_id, store_id, ownership_type, None, None)
    return {"data": repo_marketing(conn, filters)}


@router.get("/finance")
def finance(
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
):
    filters = parse_filters(start_date, end_date, None, None, None, None, None, None)
    return {"data": finance_metrics(conn, filters.start, filters.end)}


@router.get("/budgets")
def budgets(
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    region_id: int | None = Query(default=None),
    branch_id: int | None = Query(default=None),
    store_id: int | None = Query(default=None),
    ownership_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    filters = _filters(start_date, end_date, region_id, branch_id, store_id, ownership_type, None, None)
    return {"data": repo_budgets(conn, filters, page, page_size)}
