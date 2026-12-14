from __future__ import annotations

import sqlite3
from pathlib import Path

from app.db.check_schema import (
    BUSINESS_TABLES,
    EXPECTED_INDEXES,
    EXPECTED_TRIGGERS,
    EXPECTED_VIEWS,
    check_schema,
)


def connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def test_schema_has_15_business_tables_and_infrastructure_tables(db_path: Path):
    conn = connect(db_path)
    try:
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        assert set(BUSINESS_TABLES) <= tables
        assert len(BUSINESS_TABLES) == 15
        assert {"schema_version", "app_meta"} <= tables
        assert len(tables) == 17
        assert conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0] == 2
    finally:
        conn.close()


def test_views_and_triggers_exist(db_path: Path):
    conn = connect(db_path)
    try:
        views = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'view'")
        }
        triggers = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")
        }
        indexes = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index' AND name NOT LIKE 'sqlite_%'"
            )
        }
        assert set(EXPECTED_VIEWS) <= views
        assert set(EXPECTED_TRIGGERS) <= triggers
        assert set(EXPECTED_INDEXES) <= indexes
    finally:
        conn.close()


def test_foreign_keys_are_declared_and_clean(db_path: Path):
    conn = connect(db_path)
    try:
        for table in (
            "dim_branch",
            "dim_store",
            "dim_product",
            "dim_customer",
            "dim_campaign",
            "fact_orders",
            "fact_order_items",
            "fact_payments",
            "fact_refunds",
            "fact_store_expenses",
            "fact_budget",
            "fact_coupon_usage",
        ):
            assert len(conn.execute(f"PRAGMA foreign_key_list({table})").fetchall()) > 0

        assert list(conn.execute("PRAGMA foreign_key_check")) == []
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        conn.close()


def test_generated_money_columns_exist(db_path: Path):
    conn = connect(db_path)
    try:
        order_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_xinfo(fact_orders)")
            if int(row["hidden"]) in (2, 3)
        }
        item_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_xinfo(fact_order_items)")
            if int(row["hidden"]) in (2, 3)
        }
        assert {
            "order_month_key",
            "is_member_order",
            "net_sales_cents",
            "brand_revenue_cents",
            "franchisee_revenue_cents",
        } <= order_columns
        assert {
            "gross_amount_cents",
            "net_amount_cents",
            "cost_amount_cents",
            "gross_profit_cents",
        } <= item_columns
    finally:
        conn.close()


def test_schema_check_script_reports_ok(db_path: Path):
    report = check_schema(db_path)
    assert report["status"] == "ok"
    assert report["counts"]["business_tables"] == 15
    assert report["counts"]["tables"] == 17
    assert report["counts"]["views"] == 5
    assert report["data_quality_issue_count"] == 0
    assert report["foreign_key_violations"] == []


def test_quality_view_is_empty_on_empty_database(db_path: Path):
    conn = connect(db_path)
    try:
        assert conn.execute("SELECT COUNT(*) FROM v_data_quality_issues").fetchone()[0] == 0
    finally:
        conn.close()
