from __future__ import annotations

from pathlib import Path

import pytest
from app.db.connection import connect

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "mist_tea.db"

pytestmark = pytest.mark.data


def _data_status() -> str:
    if not DB_PATH.exists():
        return "MISSING"
    conn = connect(DB_PATH, readonly=True)
    try:
        row = conn.execute(
            "SELECT value FROM app_meta WHERE key = 'data_status'"
        ).fetchone()
        return str(row[0]) if row else "UNKNOWN"
    finally:
        conn.close()


@pytest.fixture()
def db():
    conn = connect(DB_PATH, readonly=True)
    yield conn
    conn.close()


@pytest.mark.skipif(_data_status() != "SIMULATED", reason="P3 data not generated")
def test_counts_match_business_spec(db):
    assert db.execute("SELECT COUNT(*) FROM dim_region").fetchone()[0] == 5
    assert db.execute("SELECT COUNT(*) FROM dim_branch").fetchone()[0] == 11
    assert db.execute("SELECT COUNT(*) FROM dim_store").fetchone()[0] == 100
    assert db.execute("SELECT COUNT(*) FROM dim_product").fetchone()[0] == 50
    assert db.execute("SELECT COUNT(*) FROM dim_customer").fetchone()[0] == 30000
    assert db.execute("SELECT COUNT(*) FROM dim_channel").fetchone()[0] == 3
    assert 20 <= db.execute("SELECT COUNT(*) FROM dim_campaign").fetchone()[0] <= 30
    assert 100_000 <= db.execute("SELECT COUNT(*) FROM fact_orders").fetchone()[0] <= 200_000
    assert 150_000 <= db.execute("SELECT COUNT(*) FROM fact_order_items").fetchone()[0] <= 350_000


@pytest.mark.skipif(_data_status() != "SIMULATED", reason="P3 data not generated")
def test_direct_franchise_split(db):
    rows = {
        r["ownership_type"]: r["n"]
        for r in db.execute(
            "SELECT ownership_type, COUNT(*) AS n FROM dim_store GROUP BY ownership_type"
        )
    }
    assert rows == {"DIRECT": 60, "FRANCHISE": 40}


@pytest.mark.skipif(_data_status() != "SIMULATED", reason="P3 data not generated")
def test_region_and_channel_coverage(db):
    region_rows = db.execute(
        "SELECT region_id, COUNT(*) AS n FROM dim_store GROUP BY region_id ORDER BY region_id"
    ).fetchall()
    assert [r["n"] for r in region_rows] == [20, 20, 20, 20, 20]

    channels = {
        r["channel_id"]
        for r in db.execute("SELECT channel_id FROM dim_channel").fetchall()
    }
    assert channels == {1, 2, 3}


@pytest.mark.skipif(_data_status() != "SIMULATED", reason="P3 data not generated")
def test_data_quality_is_clean(db):
    assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert list(db.execute("PRAGMA foreign_key_check")) == []
    assert db.execute("SELECT COUNT(*) FROM v_data_quality_issues").fetchone()[0] == 0
    assert db.execute(
        "SELECT COUNT(*) FROM fact_orders WHERE order_date_key < '2026-01-01' OR order_date_key > '2026-12-31'"
    ).fetchone()[0] == 0
    assert db.execute(
        "SELECT COUNT(*) FROM fact_orders o JOIN dim_store s ON s.store_id = o.store_id "
        "WHERE s.close_date IS NOT NULL AND o.order_date_key > s.close_date"
    ).fetchone()[0] == 0


@pytest.mark.skipif(_data_status() != "SIMULATED", reason="P3 data not generated")
def test_direct_franchise_revenue_semantics(db):
    rows = db.execute(
        """
        SELECT ownership_type,
               SUM(net_sales_cents) AS net_sales,
               SUM(brand_revenue_cents) AS brand_revenue,
               SUM(franchisee_revenue_cents) AS franchisee_revenue
        FROM fact_orders
        WHERE status IN ('PAID', 'COMPLETED', 'PARTIAL_REFUND', 'REFUNDED')
        GROUP BY ownership_type
        """
    ).fetchall()
    by_type = {r["ownership_type"]: r for r in rows}
    direct = by_type["DIRECT"]
    franchise = by_type["FRANCHISE"]
    assert direct["brand_revenue"] == direct["net_sales"]
    assert direct["franchisee_revenue"] == 0
    assert franchise["brand_revenue"] < franchise["net_sales"]
    assert franchise["franchisee_revenue"] == franchise["net_sales"]


@pytest.mark.skipif(_data_status() != "SIMULATED", reason="P3 data not generated")
def test_monthly_trend_has_12_months(db):
    months = db.execute(
        "SELECT COUNT(DISTINCT order_month_key) AS n FROM fact_orders"
    ).fetchone()[0]
    assert months == 12
