from __future__ import annotations

import sqlite3
from pathlib import Path

from p2_helpers import add_item, add_payment, add_refund, insert_order, seed_dimensions


def open_seeded(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    seed_dimensions(conn)
    return conn


def order_row(conn: sqlite3.Connection, order_id: int) -> sqlite3.Row:
    return conn.execute(
        "SELECT * FROM fact_orders WHERE order_id = ?", (order_id,)
    ).fetchone()


def test_order_item_trigger_syncs_header_and_generated_amounts(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=1, order_no="O-DIRECT")
        add_item(
            conn,
            order_item_id=1,
            order_id=1,
            quantity=2,
            unit_price_cents=3000,
            discount_amount_cents=1000,
            unit_cost_cents=1000,
        )
        row = order_row(conn, 1)
        assert row["gross_amount_cents"] == 6000
        assert row["discount_amount_cents"] == 1000
        assert row["net_amount_cents"] == 5000
        assert row["item_count"] == 1
        assert row["total_qty"] == 2
        assert row["net_sales_cents"] == 5000
        assert row["brand_revenue_cents"] == 5000
        assert row["franchisee_revenue_cents"] == 0

        item = conn.execute(
            "SELECT * FROM fact_order_items WHERE order_item_id = 1"
        ).fetchone()
        assert item["gross_amount_cents"] == 6000
        assert item["net_amount_cents"] == 5000
        assert item["cost_amount_cents"] == 2000
        assert item["gross_profit_cents"] == 3000
    finally:
        conn.close()


def test_payment_and_refund_triggers_update_header(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=2, order_no="O-REFUND")
        add_item(conn, order_item_id=2, order_id=2, quantity=2, unit_price_cents=3000)
        add_payment(conn, payment_id=1, order_id=2, amount_cents=6000)

        row = order_row(conn, 2)
        assert row["paid_amount_cents"] == 6000

        add_refund(conn, refund_id=1, order_id=2, payment_id=1, amount_cents=2000)
        row = order_row(conn, 2)
        assert row["refund_amount_cents"] == 2000
        assert row["net_sales_cents"] == 4000
        assert row["brand_revenue_cents"] == 4000

        conn.execute(
            "UPDATE fact_orders SET status = 'PARTIAL_REFUND' WHERE order_id = 2"
        )
        conn.commit()
        row = order_row(conn, 2)
        assert row["status"] == "PARTIAL_REFUND"
        assert row["net_sales_cents"] == 4000

        add_refund(conn, refund_id=2, order_id=2, payment_id=1, amount_cents=4000)
        conn.execute("UPDATE fact_orders SET status = 'REFUNDED' WHERE order_id = 2")
        conn.commit()
        row = order_row(conn, 2)
        assert row["refund_amount_cents"] == 6000
        assert row["net_sales_cents"] == 0
        assert row["brand_revenue_cents"] == 0
    finally:
        conn.close()


def test_failed_payment_is_not_counted(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=3, order_no="O-FAIL")
        add_item(conn, order_item_id=3, order_id=3, quantity=1, unit_price_cents=5000)
        add_payment(
            conn,
            payment_id=2,
            order_id=3,
            amount_cents=5000,
            status="FAILED",
        )
        assert order_row(conn, 3)["paid_amount_cents"] == 0

        add_payment(conn, payment_id=3, order_id=3, amount_cents=5000)
        assert order_row(conn, 3)["paid_amount_cents"] == 5000
    finally:
        conn.close()


def test_franchise_brand_revenue_is_royalty_only(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(
            conn,
            order_id=4,
            order_no="O-FRANCHISE",
            store_id=2,
            ownership_type="FRANCHISE",
            royalty_rate=0.06,
        )
        add_item(
            conn,
            order_item_id=4,
            order_id=4,
            quantity=1,
            unit_price_cents=3000,
            unit_cost_cents=1000,
        )
        add_payment(conn, payment_id=4, order_id=4, amount_cents=3000)
        row = order_row(conn, 4)
        assert row["net_sales_cents"] == 3000
        assert row["brand_revenue_cents"] == 180
        assert row["franchisee_revenue_cents"] == 3000
    finally:
        conn.close()


def test_item_update_and_delete_resync_header(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=5, order_no="O-SYNC")
        add_item(conn, order_item_id=5, order_id=5, quantity=1, unit_price_cents=2000)
        assert order_row(conn, 5)["net_amount_cents"] == 2000

        conn.execute(
            "UPDATE fact_order_items SET quantity = 3 WHERE order_item_id = 5"
        )
        conn.commit()
        assert order_row(conn, 5)["net_amount_cents"] == 6000
        assert order_row(conn, 5)["total_qty"] == 3

        conn.execute("DELETE FROM fact_order_items WHERE order_item_id = 5")
        conn.commit()
        row = order_row(conn, 5)
        assert row["gross_amount_cents"] == 0
        assert row["net_amount_cents"] == 0
        assert row["item_count"] == 0
        assert row["total_qty"] == 0
    finally:
        conn.close()


def test_quality_view_is_clean_after_valid_transactions(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=6, order_no="O-CLEAN")
        add_item(conn, order_item_id=6, order_id=6, quantity=2, unit_price_cents=3000)
        add_payment(conn, payment_id=5, order_id=6, amount_cents=6000)
        add_refund(conn, refund_id=3, order_id=6, payment_id=5, amount_cents=1000)
        conn.execute(
            "UPDATE fact_order_items SET refund_qty = 1, refund_amount_cents = 1000 "
            "WHERE order_item_id = 6"
        )
        conn.execute(
            "UPDATE fact_orders SET status = 'PARTIAL_REFUND' WHERE order_id = 6"
        )
        conn.commit()

        assert conn.execute("SELECT COUNT(*) FROM v_data_quality_issues").fetchone()[0] == 0
        financials = conn.execute(
            "SELECT * FROM v_order_financials WHERE order_id = 6"
        ).fetchone()
        assert financials["paid_diff_cents"] == 0
        assert financials["refund_diff_cents"] == 0
    finally:
        conn.close()
