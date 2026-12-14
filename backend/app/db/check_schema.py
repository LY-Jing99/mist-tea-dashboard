from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from app.db.connection import connect

BUSINESS_TABLES = [
    "dim_date",
    "dim_region",
    "dim_branch",
    "dim_store",
    "dim_product",
    "dim_channel",
    "dim_customer",
    "dim_campaign",
    "fact_orders",
    "fact_order_items",
    "fact_payments",
    "fact_refunds",
    "fact_store_expenses",
    "fact_budget",
    "fact_coupon_usage",
]
INFRA_TABLES = ["schema_version", "app_meta"]
EXPECTED_TABLES = INFRA_TABLES + BUSINESS_TABLES

EXPECTED_VIEWS = [
    "v_order_item_summary",
    "v_order_payment_summary",
    "v_order_refund_summary",
    "v_order_financials",
    "v_data_quality_issues",
]

EXPECTED_TRIGGERS = [
    "trg_order_items_ai",
    "trg_order_items_au",
    "trg_order_items_ad",
    "trg_payments_ai",
    "trg_payments_au",
    "trg_payments_ad",
    "trg_refunds_ai",
    "trg_refunds_au",
    "trg_refunds_ad",
    "trg_orders_store_open_bi",
    "trg_orders_store_open_bu",
    "trg_orders_ownership_bi",
    "trg_orders_ownership_bu",
    "trg_order_items_order_id_immutable",
    "trg_payments_order_id_immutable",
    "trg_refunds_order_id_immutable",
]

EXPECTED_INDEXES = [
    "idx_dim_store_region",
    "idx_dim_store_branch",
    "idx_dim_store_ownership",
    "idx_dim_customer_register_date",
    "idx_dim_customer_level",
    "idx_dim_customer_store",
    "idx_dim_campaign_dates",
    "idx_orders_store_date",
    "idx_orders_date_store_status",
    "idx_orders_customer_date",
    "idx_orders_channel_date",
    "idx_orders_campaign",
    "idx_orders_status",
    "idx_orders_month",
    "idx_order_items_order",
    "idx_order_items_product",
    "idx_payments_order",
    "idx_payments_date",
    "idx_payments_status",
    "idx_refunds_order",
    "idx_refunds_date",
    "idx_refunds_status",
    "idx_expenses_store_month",
    "idx_expenses_type",
    "idx_expenses_scope",
    "idx_budget_store_month",
    "ux_budget_grain",
    "idx_coupon_campaign",
    "idx_coupon_customer",
    "idx_coupon_order",
    "idx_coupon_status",
    "idx_coupon_used_date",
]

TABLES_EXPECTED_TO_HAVE_FKS = [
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
]


def _object_names(conn: sqlite3.Connection, object_type: str) -> set[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = ? AND name NOT LIKE 'sqlite_%'",
        (object_type,),
    ).fetchall()
    return {str(row["name"]) for row in rows}


def _generated_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_xinfo({table})").fetchall()
    return {str(row["name"]) for row in rows if int(row["hidden"]) in (2, 3)}


def check_schema(db_path: str | Path | None = None) -> dict:
    conn = connect(db_path, readonly=True)
    try:
        integrity = str(conn.execute("PRAGMA integrity_check").fetchone()[0])
        fk_violations = [
            dict(row) for row in conn.execute("PRAGMA foreign_key_check").fetchall()
        ]
        tables = _object_names(conn, "table")
        views = _object_names(conn, "view")
        triggers = _object_names(conn, "trigger")
        indexes = _object_names(conn, "index")

        version_row = conn.execute(
            "SELECT MAX(version) AS version FROM schema_version"
        ).fetchone()
        version = int(version_row["version"]) if version_row else None

        missing_tables = sorted(set(EXPECTED_TABLES) - tables)
        missing_views = sorted(set(EXPECTED_VIEWS) - views)
        missing_triggers = sorted(set(EXPECTED_TRIGGERS) - triggers)
        missing_indexes = sorted(set(EXPECTED_INDEXES) - indexes)

        fk_counts: dict[str, int] = {}
        for table in TABLES_EXPECTED_TO_HAVE_FKS:
            count = len(conn.execute(f"PRAGMA foreign_key_list({table})").fetchall())
            fk_counts[table] = count
        tables_without_fk = sorted(
            table for table, count in fk_counts.items() if count == 0
        )

        order_generated = _generated_columns(conn, "fact_orders")
        item_generated = _generated_columns(conn, "fact_order_items")
        expected_order_generated = {
            "order_month_key",
            "is_member_order",
            "net_sales_cents",
            "brand_revenue_cents",
            "franchisee_revenue_cents",
        }
        expected_item_generated = {
            "gross_amount_cents",
            "net_amount_cents",
            "cost_amount_cents",
            "gross_profit_cents",
        }
        missing_order_generated = sorted(expected_order_generated - order_generated)
        missing_item_generated = sorted(expected_item_generated - item_generated)

        quality_issue_count = int(
            conn.execute("SELECT COUNT(*) FROM v_data_quality_issues").fetchone()[0]
        )
        data_status_row = conn.execute(
            "SELECT value FROM app_meta WHERE key = 'data_status'"
        ).fetchone()
        data_status = str(data_status_row["value"]) if data_status_row else "UNKNOWN"

        checks = {
            "integrity_ok": integrity == "ok",
            "schema_version_2": version == 2,
            "all_tables_present": not missing_tables,
            "all_views_present": not missing_views,
            "all_triggers_present": not missing_triggers,
            "all_indexes_present": not missing_indexes,
            "all_expected_fks_present": not tables_without_fk,
            "generated_columns_present": not missing_order_generated
            and not missing_item_generated,
            "foreign_key_check_clean": not fk_violations,
            "data_quality_views_clean": quality_issue_count == 0,
        }
        status = "ok" if all(checks.values()) else "error"

        return {
            "status": status,
            "database": str(Path(db_path).resolve()) if db_path else "configured",
            "schema_version": version,
            "data_status": data_status,
            "integrity": integrity,
            "counts": {
                "tables": len(tables),
                "business_tables": len(set(BUSINESS_TABLES) & tables),
                "views": len(views),
                "triggers": len(triggers),
                "indexes": len(indexes),
            },
            "missing": {
                "tables": missing_tables,
                "views": missing_views,
                "triggers": missing_triggers,
                "indexes": missing_indexes,
                "foreign_keys": tables_without_fk,
                "order_generated_columns": missing_order_generated,
                "item_generated_columns": missing_item_generated,
            },
            "foreign_key_violations": fk_violations,
            "data_quality_issue_count": quality_issue_count,
            "checks": checks,
        }
    finally:
        conn.close()


if __name__ == "__main__":
    report = check_schema()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["status"] == "ok" else 1)
