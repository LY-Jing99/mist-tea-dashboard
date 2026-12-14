from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from app.analytics.metrics import (
    VALID_CLAUSE,
    channel_metrics,
    compute_all,
    finance_metrics,
    member_metrics,
    product_metrics,
    sales_metrics,
    store_metrics,
)
from app.db.connection import connect

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "mist_tea.db"
START = date(2026, 1, 1)
END = date(2026, 12, 31)

pytestmark = pytest.mark.data


def _status() -> str:
    if not DB_PATH.exists():
        return "MISSING"
    conn = connect(DB_PATH, readonly=True)
    try:
        row = conn.execute("SELECT value FROM app_meta WHERE key = 'data_status'").fetchone()
        return str(row[0]) if row else "UNKNOWN"
    finally:
        conn.close()


@pytest.fixture()
def db():
    conn = connect(DB_PATH, readonly=True)
    yield conn
    conn.close()


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_sales_metrics_match_raw_sql(db):
    raw = db.execute(
        f"""
        SELECT COALESCE(SUM(gross_amount_cents),0), COALESCE(SUM(discount_amount_cents),0),
               COALESCE(SUM(net_sales_cents),0), COUNT(*)
        FROM fact_orders o
        WHERE {VALID_CLAUSE} AND o.order_date_key BETWEEN '2026-01-01' AND '2026-12-31'
        """
    ).fetchone()
    result = sales_metrics(db, START, END)
    assert result["gross_sales_cents"] == int(raw[0])
    assert result["discount_cents"] == int(raw[1])
    assert result["net_sales_cents"] == int(raw[2])
    assert result["orders"] == int(raw[3])
    assert result["aov_cents"] == round(int(raw[2]) / int(raw[3]))


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_cancelled_and_payment_failed_are_excluded(db):
    excluded = db.execute(
        "SELECT COUNT(*) FROM fact_orders WHERE status IN ('CANCELLED','PAYMENT_FAILED')"
    ).fetchone()[0]
    included = sales_metrics(db, START, END)["orders"]
    total = db.execute("SELECT COUNT(*) FROM fact_orders").fetchone()[0]
    assert excluded > 0
    assert included == total - excluded


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_direct_and_franchise_revenue_semantics(db):
    row = db.execute(
        f"""
        SELECT ownership_type,
               SUM(net_sales_cents) AS net,
               SUM(brand_revenue_cents) AS brand,
               SUM(franchisee_revenue_cents) AS franchisee
        FROM fact_orders o
        WHERE {VALID_CLAUSE}
        GROUP BY ownership_type
        """
    ).fetchall()
    by = {r["ownership_type"]: r for r in row}
    assert by["DIRECT"]["brand"] == by["DIRECT"]["net"]
    assert by["DIRECT"]["franchisee"] == 0
    assert 0 < by["FRANCHISE"]["brand"] < by["FRANCHISE"]["net"]
    assert by["FRANCHISE"]["franchisee"] == by["FRANCHISE"]["net"]


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_channel_commission_matches_orders(db):
    expected = db.execute(
        f"SELECT COALESCE(SUM(platform_commission_cents),0) FROM fact_orders o "
        f"WHERE o.channel_id = 3 AND {VALID_CLAUSE}"
    ).fetchone()[0]
    channels = {c["channel_id"]: c for c in channel_metrics(db, START, END)["channels"]}
    assert channels[3]["commission_cents"] == int(expected)


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_finance_gross_profit_and_budget_variance(db):
    fin = finance_metrics(db, START, END)
    brand_revenue = db.execute(
        f"SELECT COALESCE(SUM(brand_revenue_cents),0) FROM fact_orders o WHERE {VALID_CLAUSE}"
    ).fetchone()[0]
    direct_cogs = db.execute(
        f"""
        SELECT COALESCE(SUM(i.cost_amount_cents * (i.quantity - i.refund_qty) / i.quantity),0)
        FROM fact_orders o JOIN dim_store s ON s.store_id = o.store_id
        JOIN fact_order_items i ON i.order_id = o.order_id
        WHERE {VALID_CLAUSE} AND s.ownership_type = 'DIRECT'
        """
    ).fetchone()[0]
    assert fin["gross_profit_cents"] == int(brand_revenue) - int(direct_cogs)

    net = db.execute(
        f"SELECT COALESCE(SUM(net_sales_cents),0) FROM fact_orders o WHERE {VALID_CLAUSE}"
    ).fetchone()[0]
    budget = db.execute(
        "SELECT COALESCE(SUM(budget_amount_cents),0) FROM fact_budget "
        "WHERE budget_type = 'REVENUE' AND budget_scope IN ('DIRECT_STORE','FRANCHISE_STORE')"
    ).fetchone()[0]
    assert fin["budget_variance_cents"] == int(net) - int(budget)


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_product_net_sales_reconcile_to_orders(db):
    products = product_metrics(db, START, END)
    product_net = sum(p["net_sales_cents"] for p in products["products"])
    order_net = db.execute(
        f"SELECT COALESCE(SUM(net_sales_cents),0) FROM fact_orders o WHERE {VALID_CLAUSE}"
    ).fetchone()[0]
    assert product_net == int(order_net)


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_store_metrics_have_100_stores(db):
    stores = store_metrics(db, START, END)["stores"]
    assert len(stores) == 100


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_member_new_and_repeat_metrics(db):
    result = member_metrics(db, START, END)
    new_raw = db.execute(
        "SELECT COUNT(*) FROM dim_customer WHERE register_date BETWEEN '2026-01-01' AND '2026-12-31'"
    ).fetchone()[0]
    assert result["new_members"] == int(new_raw)
    assert 0 <= result["repeat_rate"] <= 1
    assert 0 <= result["coupon_redemption"] <= 1


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_compute_all_has_every_category(db):
    report = compute_all(db, START, END)
    assert set(report) >= {
        "sales",
        "products",
        "product_mix",
        "stores",
        "store_labor_rate",
        "channels",
        "finance",
        "members",
    }
