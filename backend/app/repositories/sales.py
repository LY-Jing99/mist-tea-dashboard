from __future__ import annotations

import sqlite3

from app.services.filters import VALID_STATUS_CLAUSE, Filters


def _scope(filters: Filters) -> tuple[str, str, dict]:
    join, where, params = filters.order_scope()
    if filters.category:
        where += (
            " AND EXISTS ("
            "SELECT 1 FROM fact_order_items i "
            "JOIN dim_product p ON p.product_id = i.product_id "
            "WHERE i.order_id = o.order_id AND p.category = :category"
            ")"
        )
        params["category"] = filters.category
    return join, where, params


def sales_summary(conn: sqlite3.Connection, filters: Filters) -> dict:
    join, where, params = _scope(filters)
    row = conn.execute(
        f"""
        SELECT COALESCE(SUM(o.gross_amount_cents),0) AS gross,
               COALESCE(SUM(o.discount_amount_cents),0) AS discount,
               COALESCE(SUM(o.net_sales_cents),0) AS net,
               COUNT(*) AS orders
        FROM fact_orders o {join} WHERE {where}
        """,
        params,
    ).fetchone()
    qty = conn.execute(
        f"""
        SELECT COALESCE(SUM(i.quantity),0)
        FROM fact_orders o {join}
        JOIN fact_order_items i ON i.order_id = o.order_id
        WHERE {where}
        """,
        params,
    ).fetchone()[0]

    net = int(row["net"])
    orders = int(row["orders"])
    aov_cents = round(net / orders) if orders else None
    return {
        "gross_sales_cents": int(row["gross"]),
        "discount_cents": int(row["discount"]),
        "net_sales_cents": net,
        "orders": orders,
        "quantity": int(qty),
        "aov_cents": aov_cents,
        "gross_sales": round(int(row["gross"]) / 100, 2),
        "discount": round(int(row["discount"]) / 100, 2),
        "net_sales": round(net / 100, 2),
        "aov": round(aov_cents / 100, 2) if aov_cents is not None else None,
    }


def monthly_trend(conn: sqlite3.Connection, filters: Filters) -> list[dict]:
    join, where, params = _scope(filters)
    rows = conn.execute(
        f"""
        SELECT o.order_month_key AS month,
               COUNT(*) AS orders,
               COALESCE(SUM(o.net_sales_cents),0) AS net_sales
        FROM fact_orders o {join}
        WHERE {where}
        GROUP BY o.order_month_key
        ORDER BY o.order_month_key
        """,
        params,
    ).fetchall()
    return [
        {
            "month": r["month"],
            "orders": int(r["orders"]),
            "net_sales": round(int(r["net_sales"]) / 100, 2),
        }
        for r in rows
    ]


def channel_mix(conn: sqlite3.Connection, filters: Filters) -> list[dict]:
    join, where, params = _scope(filters)
    rows = conn.execute(
        f"""
        SELECT c.channel_name,
               COUNT(o.order_id) AS orders,
               COALESCE(SUM(o.net_sales_cents),0) AS net_sales
        FROM fact_orders o {join}
        JOIN dim_channel c ON c.channel_id = o.channel_id
        WHERE {where}
        GROUP BY c.channel_id, c.channel_name
        ORDER BY c.channel_id
        """,
        params,
    ).fetchall()
    return [
        {
            "channel_name": r["channel_name"],
            "orders": int(r["orders"]),
            "net_sales": round(int(r["net_sales"]) / 100, 2),
        }
        for r in rows
    ]


def ownership_mix(conn: sqlite3.Connection, filters: Filters) -> list[dict]:
    join, where, params = _scope(filters)
    rows = conn.execute(
        f"""
        SELECT o.ownership_type,
               COUNT(*) AS orders,
               COALESCE(SUM(o.net_sales_cents),0) AS net_sales
        FROM fact_orders o {join}
        WHERE {where}
        GROUP BY o.ownership_type
        ORDER BY o.ownership_type
        """,
        params,
    ).fetchall()
    return [
        {
            "ownership_type": r["ownership_type"],
            "orders": int(r["orders"]),
            "net_sales": round(int(r["net_sales"]) / 100, 2),
        }
        for r in rows
    ]


def region_summary(conn: sqlite3.Connection, filters: Filters) -> list[dict]:
    category_clause = ""
    if filters.category:
        category_clause = (
            "AND EXISTS (SELECT 1 FROM fact_order_items i "
            "JOIN dim_product p ON p.product_id = i.product_id "
            "WHERE i.order_id = o.order_id AND p.category = :category)"
        )
    params = {
        "start": filters.start.isoformat(),
        "end": filters.end.isoformat(),
        "region_id": filters.region_id,
        "branch_id": filters.branch_id,
        "store_id": filters.store_id,
        "ownership_type": filters.ownership_type,
        "category": filters.category,
    }
    rows = conn.execute(
        f"""
        SELECT r.region_id, r.region_name,
               COUNT(DISTINCT s.store_id) AS stores,
               COUNT(DISTINCT CASE WHEN s.ownership_type = 'DIRECT' THEN s.store_id END) AS direct_stores,
               COUNT(DISTINCT CASE WHEN s.ownership_type = 'FRANCHISE' THEN s.store_id END) AS franchise_stores,
               COALESCE(SUM(o.net_sales_cents),0) AS net_sales,
               COUNT(o.order_id) AS orders
        FROM dim_region r
        JOIN dim_store s ON s.region_id = r.region_id
        LEFT JOIN fact_orders o
            ON o.store_id = s.store_id AND {VALID_STATUS_CLAUSE}
            AND o.order_date_key BETWEEN :start AND :end
            {category_clause}
        WHERE 1=1
        {"" if filters.region_id is None else "AND r.region_id = :region_id"}
        {"" if filters.branch_id is None else "AND s.branch_id = :branch_id"}
        {"" if filters.store_id is None else "AND s.store_id = :store_id"}
        {"" if filters.ownership_type is None else "AND s.ownership_type = :ownership_type"}
        GROUP BY r.region_id, r.region_name
        ORDER BY r.region_id
        """,
        params,
    ).fetchall()
    return [
        {
            "region_id": int(r["region_id"]),
            "region_name": r["region_name"],
            "stores": int(r["stores"]),
            "direct_stores": int(r["direct_stores"]),
            "franchise_stores": int(r["franchise_stores"]),
            "orders": int(r["orders"]),
            "net_sales": round(int(r["net_sales"]) / 100, 2),
        }
        for r in rows
    ]
