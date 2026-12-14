from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends

from app.analytics.metrics import METRICS
from app.api.deps import get_db
from app.core.config import get_settings
from app.schemas.meta import (
    DataFreshness,
    FilterOption,
    FilterOptions,
    KpiCatalog,
    KpiDefinition,
)

router = APIRouter()


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (name,),
    ).fetchone()
    return row is not None


@router.get("/data-freshness", response_model=DataFreshness)
def data_freshness(conn: sqlite3.Connection = Depends(get_db)) -> DataFreshness:
    settings = get_settings()
    tables_ready = _table_exists(conn, "fact_orders")

    latest_order_date: str | None = None
    orders = 0
    if tables_ready:
        latest = conn.execute(
            "SELECT MAX(order_date_key) AS latest_order_date FROM fact_orders"
        ).fetchone()
        latest_order_date = latest["latest_order_date"] if latest else None
        count = conn.execute("SELECT COUNT(*) AS n FROM fact_orders").fetchone()
        orders = int(count["n"]) if count else 0

    status_row = conn.execute(
        "SELECT value FROM app_meta WHERE key = 'data_status'"
    ).fetchone()
    data_status = str(status_row["value"]) if status_row else "UNKNOWN"

    version_row = conn.execute(
        "SELECT MAX(version) AS version FROM schema_version"
    ).fetchone()
    version = (
        int(version_row["version"])
        if version_row and version_row["version"] is not None
        else None
    )

    note = (
        "P1 基础阶段：业务表尚未创建，订单数为 0。"
        if not tables_ready
        else (
            "P3 模拟经营数据已生成。"
            if orders > 0
            else "P2 已完成：15 张业务表已创建，订单数为 0，等待 P3 生成模拟数据。"
        )
    )
    return DataFreshness(
        data_status=data_status,
        latest_order_date=latest_order_date,
        orders=orders,
        tables_ready=tables_ready,
        schema_version=version,
        phase=settings.phase,
        simulation_period={
            "start": "2026-01-01",
            "end": "2026-12-31",
            "label": "2026 完整模拟年度",
        },
        note=note,
    )


@router.get("/filters", response_model=FilterOptions)
def filters(conn: sqlite3.Connection = Depends(get_db)) -> FilterOptions:
    def options(sql: str) -> list[FilterOption]:
        rows = conn.execute(sql).fetchall()
        return [FilterOption(id=row["id"], label=row["label"]) for row in rows]

    regions = options("SELECT region_id AS id, region_name AS label FROM dim_region ORDER BY region_id")
    branches = options("SELECT branch_id AS id, branch_name AS label FROM dim_branch ORDER BY branch_id")
    stores = options("SELECT store_id AS id, store_name AS label FROM dim_store ORDER BY store_id")
    channels = options("SELECT channel_id AS id, channel_name AS label FROM dim_channel ORDER BY channel_id")
    return FilterOptions(
        available=bool(regions),
        regions=regions,
        branches=branches,
        stores=stores,
        channels=channels,
        ownership_types=[
            FilterOption(id="DIRECT", label="直营"),
            FilterOption(id="FRANCHISE", label="加盟"),
        ],
        note="P5 业务筛选器选项（来自 dim_region/dim_branch/dim_store/dim_channel）。",
    )


@router.get("/kpis", response_model=KpiCatalog)
def kpis() -> KpiCatalog:
    items = [
        KpiDefinition(
            kpi_id=m.metric_id,
            label=m.name,
            unit=m.unit,
            formula=m.formula,
            caveat=m.definition,
        )
        for m in METRICS
    ]
    return KpiCatalog(
        version="1.0",
        items=items,
        note="P4 统一指标字典：后续看板必须复用这些 metric_id 与公式。",
    )
