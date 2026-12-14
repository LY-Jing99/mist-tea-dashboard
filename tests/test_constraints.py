from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from p2_helpers import (
    add_item,
    add_payment,
    add_refund,
    insert_order,
    seed_dimensions,
)


def open_seeded(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    seed_dimensions(conn)
    return conn


def test_direct_store_cannot_have_franchise_fields(db_path: Path):
    conn = open_seeded(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO dim_store
                (store_id, store_code, store_name, ownership_type, region_id,
                 branch_id, city, store_format, area_sqm, open_date, status,
                 franchisee_name)
                VALUES (99, 'S099', '非法直营店', 'DIRECT', 1, 1, '上海',
                        'MALL', 30.0, '2026-01-01', 'ACTIVE', '不应存在')
                """
            )
    finally:
        conn.close()


def test_franchise_store_requires_franchise_terms(db_path: Path):
    conn = open_seeded(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO dim_store
                (store_id, store_code, store_name, ownership_type, region_id,
                 branch_id, city, store_format, area_sqm, open_date, status,
                 royalty_rate)
                VALUES (98, 'S098', '非法加盟店', 'FRANCHISE', 1, 1, '上海',
                        'MALL', 30.0, '2026-01-01', 'ACTIVE', 0.0)
                """
            )
    finally:
        conn.close()


def test_closed_store_requires_close_date(db_path: Path):
    conn = open_seeded(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE dim_store SET status = 'CLOSED' WHERE store_id = 1"
            )
    finally:
        conn.close()


def test_order_ownership_must_match_store(db_path: Path):
    conn = open_seeded(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            insert_order(
                conn,
                order_id=1,
                order_no="O-MISMATCH",
                store_id=2,
                ownership_type="DIRECT",
                royalty_rate=0.0,
            )
    finally:
        conn.close()


def test_order_cannot_be_after_store_close_date(db_path: Path):
    conn = open_seeded(db_path)
    try:
        conn.execute(
            """
            UPDATE dim_store
            SET status = 'CLOSED', close_date = '2026-01-01'
            WHERE store_id = 1
            """
        )
        conn.commit()
        with pytest.raises(sqlite3.IntegrityError):
            insert_order(
                conn,
                order_id=2,
                order_no="O-AFTER-CLOSE",
                store_id=1,
                order_date="2026-01-02",
            )
    finally:
        conn.close()


def test_order_header_net_amount_must_reconcile(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=3, order_no="O-NET")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE fact_orders SET net_amount_cents = 1 WHERE order_id = 3"
            )
    finally:
        conn.close()


def test_order_item_quantity_must_be_positive(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=4, order_no="O-QTY")
        with pytest.raises(sqlite3.IntegrityError):
            add_item(conn, order_item_id=1, order_id=4, quantity=0)
    finally:
        conn.close()


def test_order_item_discount_cannot_exceed_gross(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=5, order_no="O-DISC")
        with pytest.raises(sqlite3.IntegrityError):
            add_item(
                conn,
                order_item_id=2,
                order_id=5,
                quantity=2,
                unit_price_cents=3000,
                discount_amount_cents=7000,
            )
    finally:
        conn.close()


def test_order_item_refund_qty_cannot_exceed_quantity(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=6, order_no="O-REFQTY")
        with pytest.raises(sqlite3.IntegrityError):
            add_item(
                conn,
                order_item_id=3,
                order_id=6,
                quantity=2,
                refund_qty=3,
            )
    finally:
        conn.close()


def test_payment_amount_cannot_be_negative(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=7, order_no="O-PAY")
        add_item(conn, order_item_id=4, order_id=7)
        with pytest.raises(sqlite3.IntegrityError):
            add_payment(conn, payment_id=1, order_id=7, amount_cents=-1)
    finally:
        conn.close()


def test_refund_cannot_exceed_paid_amount(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=8, order_no="O-REF")
        add_item(conn, order_item_id=5, order_id=8)
        add_payment(conn, payment_id=2, order_id=8, amount_cents=5000)
        with pytest.raises(sqlite3.IntegrityError):
            add_refund(conn, refund_id=1, order_id=8, payment_id=2, amount_cents=6000)
    finally:
        conn.close()


def test_used_coupon_requires_order_and_used_at(db_path: Path):
    conn = open_seeded(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO fact_coupon_usage
                (usage_id, coupon_code, campaign_id, customer_id, issued_at,
                 issued_date_key, status)
                VALUES (1, 'CPN-001', 1, 1, '2026-01-01T10:00:00+08:00',
                        '2026-01-01', 'USED')
                """
            )
    finally:
        conn.close()


def test_budget_scope_requires_or_forbids_store(db_path: Path):
    conn = open_seeded(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO fact_budget
                (budget_id, store_id, month_key, budget_type, budget_scope,
                 budget_amount_cents)
                VALUES (1, NULL, '2026-01', 'REVENUE', 'DIRECT_STORE', 100000)
                """
            )
    finally:
        conn.close()


def test_expense_scope_and_bearer_must_match(db_path: Path):
    conn = open_seeded(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO fact_store_expenses
                (expense_id, store_id, month_key, expense_type, expense_scope,
                 cost_bearer, amount_cents)
                VALUES (1, 1, '2026-01', 'RENT', 'FRANCHISE_SUPPORT', 'BRAND', 100)
                """
            )
    finally:
        conn.close()


def test_order_foreign_key_cannot_be_orphan(db_path: Path):
    conn = open_seeded(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO fact_orders
                (order_id, order_no, store_id, channel_id, order_date_key,
                 order_ts, ownership_type, status)
                VALUES (10, 'O-ORPHAN', 999, 1, '2026-01-02',
                        '2026-01-02T12:00:00+08:00', 'DIRECT', 'PAID')
                """
            )
    finally:
        conn.close()


def test_invalid_order_status_is_rejected(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=11, order_no="O-STATUS")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE fact_orders SET status = 'UNKNOWN' WHERE order_id = 11"
            )
    finally:
        conn.close()


def test_refunded_status_requires_zero_net_sales(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=12, order_no="O-REFUNDED")
        add_item(conn, order_item_id=6, order_id=12)
        add_payment(conn, payment_id=3, order_id=12, amount_cents=5000)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE fact_orders SET status = 'REFUNDED' WHERE order_id = 12"
            )
    finally:
        conn.close()


def test_payment_failed_cannot_have_successful_payment(db_path: Path):
    conn = open_seeded(db_path)
    try:
        insert_order(conn, order_id=13, order_no="O-FAILED")
        add_item(conn, order_item_id=7, order_id=13)
        add_payment(conn, payment_id=4, order_id=13, amount_cents=5000)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE fact_orders SET status = 'PAYMENT_FAILED' WHERE order_id = 13"
            )
    finally:
        conn.close()
