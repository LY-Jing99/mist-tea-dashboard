from __future__ import annotations

import sqlite3
from datetime import date, timedelta


def _date_row(day: date) -> tuple:
    weekday = day.isoweekday()
    return (
        day.isoformat(),
        day.year,
        (day.month - 1) // 3 + 1,
        day.month,
        day.day,
        day.strftime("%Y-%m"),
        day.isocalendar().week,
        weekday,
        1 if weekday >= 6 else 0,
        0,
        None,
    )


def seed_dimensions(conn: sqlite3.Connection) -> dict[str, int]:
    """Insert a minimal, valid dimension set for P2 constraint tests."""
    start = date(2026, 1, 1)
    for offset in range(0, 5):
        day = start + timedelta(days=offset)
        conn.execute(
            """
            INSERT OR IGNORE INTO dim_date
            (date_key, year, quarter, month, day, month_key, week_of_year,
             weekday, is_weekend, is_holiday, holiday_name)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            _date_row(day),
        )

    conn.execute(
        """
        INSERT INTO dim_region (region_id, region_code, region_name, manager_name)
        VALUES (1, 'R01', '华东', 'Region Manager')
        """
    )
    conn.execute(
        """
        INSERT INTO dim_branch (branch_id, branch_code, branch_name, region_id)
        VALUES (1, 'B01', '上海分公司', 1)
        """
    )
    conn.execute(
        """
        INSERT INTO dim_store
        (store_id, store_code, store_name, ownership_type, region_id, branch_id,
         city, district, address, store_format, area_sqm, seat_count, open_date,
         status)
        VALUES (1, 'S001', '直营测试店', 'DIRECT', 1, 1, '上海', '静安', '测试路 1 号',
                'MALL', 50.0, 20, '2026-01-01', 'ACTIVE')
        """
    )
    conn.execute(
        """
        INSERT INTO dim_store
        (store_id, store_code, store_name, ownership_type, region_id, branch_id,
         city, district, address, store_format, area_sqm, seat_count, open_date,
         status, franchisee_name, franchise_contract_no,
         franchise_contract_start, royalty_rate, supply_markup_rate,
         initial_fee_cents)
        VALUES (2, 'S002', '加盟测试店', 'FRANCHISE', 1, 1, '上海', '浦东', '测试路 2 号',
                'COMMUNITY', 40.0, 12, '2026-01-01', 'ACTIVE',
                '测试加盟商', 'FC-001', '2026-01-01', 0.06, 0.10, 10000000)
        """
    )
    conn.execute(
        """
        INSERT INTO dim_product
        (product_id, sku, product_name, category, product_type,
         list_price_cents, standard_cost_cents, launch_date, status, season)
        VALUES (1, 'SKU-001', '测试奶茶', '奶茶', 'DRINK', 3000, 1000,
                '2026-01-01', 'ACTIVE', 'ALL')
        """
    )
    conn.execute(
        """
        INSERT INTO dim_channel
        (channel_id, channel_code, channel_name, commission_rate, is_delivery)
        VALUES (1, 'DINE_IN', '堂食', 0, 0), (2, 'DELIVERY', '外卖', 0.20, 1)
        """
    )
    conn.execute(
        """
        INSERT INTO dim_customer
        (customer_id, customer_no, nickname, gender, phone_masked, phone_hash,
         register_date, register_store_id, register_channel_id, member_level,
         points, status)
        VALUES (1, 'C0001', '测试会员', 'F', '138****0001', 'hash-0001',
                '2026-01-01', 1, 1, 'GOLD', 100, 'ACTIVE')
        """
    )
    conn.execute(
        """
        INSERT INTO dim_campaign
        (campaign_id, campaign_code, campaign_name, campaign_type, start_date,
         end_date, budget_cents, cost_bearer, channel_scope, status)
        VALUES (1, 'CP-001', '测试活动', 'COUPON', '2026-01-01', '2026-01-03',
                1000000, 'BRAND', 'ALL', 'ACTIVE')
        """
    )
    conn.commit()
    return {
        "region": 1,
        "branch": 1,
        "direct_store": 1,
        "franchise_store": 2,
        "product": 1,
        "dine_in": 1,
        "delivery": 2,
        "customer": 1,
        "campaign": 1,
    }


def insert_order(
    conn: sqlite3.Connection,
    *,
    order_id: int,
    order_no: str,
    store_id: int = 1,
    ownership_type: str = "DIRECT",
    royalty_rate: float = 0.0,
    status: str = "PAID",
    order_date: str = "2026-01-02",
    customer_id: int | None = 1,
) -> int:
    conn.execute(
        """
        INSERT INTO fact_orders
        (order_id, order_no, store_id, customer_id, channel_id, campaign_id,
         order_date_key, order_ts, ownership_type, royalty_rate_applied, status)
        VALUES (?, ?, ?, ?, 1, 1, ?, ?, ?, ?, ?)
        """,
        (
            order_id,
            order_no,
            store_id,
            customer_id,
            order_date,
            f"{order_date}T12:00:00+08:00",
            ownership_type,
            royalty_rate,
            status,
        ),
    )
    conn.commit()
    return order_id


def add_item(
    conn: sqlite3.Connection,
    *,
    order_item_id: int,
    order_id: int,
    quantity: int = 2,
    unit_price_cents: int = 3000,
    discount_amount_cents: int = 0,
    unit_cost_cents: int = 1000,
    refund_qty: int = 0,
    refund_amount_cents: int = 0,
) -> None:
    conn.execute(
        """
        INSERT INTO fact_order_items
        (order_item_id, order_id, product_id, quantity, unit_price_cents,
         discount_amount_cents, unit_cost_cents, refund_qty, refund_amount_cents)
        VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?)
        """,
        (
            order_item_id,
            order_id,
            quantity,
            unit_price_cents,
            discount_amount_cents,
            unit_cost_cents,
            refund_qty,
            refund_amount_cents,
        ),
    )
    conn.commit()


def add_payment(
    conn: sqlite3.Connection,
    *,
    payment_id: int,
    order_id: int,
    amount_cents: int,
    status: str = "SUCCESS",
    order_date: str = "2026-01-02",
) -> None:
    conn.execute(
        """
        INSERT INTO fact_payments
        (payment_id, order_id, payment_no, payment_method, payment_status,
         amount_cents, paid_at, payment_date_key)
        VALUES (?, ?, ?, 'WECHAT', ?, ?, ?, ?)
        """,
        (
            payment_id,
            order_id,
            f"PAY-{payment_id:08d}",
            status,
            amount_cents,
            f"{order_date}T12:01:00+08:00",
            order_date,
        ),
    )
    conn.commit()


def add_refund(
    conn: sqlite3.Connection,
    *,
    refund_id: int,
    order_id: int,
    payment_id: int | None,
    amount_cents: int,
    status: str = "SUCCESS",
    order_date: str = "2026-01-02",
) -> None:
    conn.execute(
        """
        INSERT INTO fact_refunds
        (refund_id, order_id, payment_id, refund_no, refund_amount_cents,
         refund_reason, refund_status, refunded_at, refund_date_key, cost_bearer)
        VALUES (?, ?, ?, ?, ?, 'CUSTOMER_REQUEST', ?, ?, ?, 'BRAND')
        """,
        (
            refund_id,
            order_id,
            payment_id,
            f"REF-{refund_id:08d}",
            amount_cents,
            status,
            f"{order_date}T12:02:00+08:00",
            order_date,
        ),
    )
    conn.commit()
