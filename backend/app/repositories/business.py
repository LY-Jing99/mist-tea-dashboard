from __future__ import annotations

import sqlite3

from app.services.filters import VALID_STATUS_CLAUSE, Filters

STORE_SORTS = {
    "store_id": "s.store_id",
    "store_name": "s.store_name",
    "orders": "orders",
    "net_sales": "net_sales",
    "aov": "aov",
}
PRODUCT_SORTS = {
    "product_id": "p.product_id",
    "product_name": "p.product_name",
    "net_sales": "net_sales",
    "gross_margin": "gross_margin",
    "net_qty": "net_qty",
}


def _order_join_where(filters: Filters) -> tuple[str, str, dict]:
    join, where, params = filters.order_scope()
    if filters.category:
        where += (
            " AND EXISTS (SELECT 1 FROM fact_order_items i "
            "JOIN dim_product p ON p.product_id = i.product_id "
            "WHERE i.order_id = o.order_id AND p.category = :category)"
        )
        params["category"] = filters.category
    return join, where, params


def branches(conn: sqlite3.Connection, filters: Filters) -> list[dict]:
    params = {
        "start": filters.start.isoformat(),
        "end": filters.end.isoformat(),
        "region_id": filters.region_id,
        "ownership_type": filters.ownership_type,
    }
    rows = conn.execute(
        f"""
        SELECT b.branch_id, b.branch_name, r.region_name,
               COUNT(DISTINCT s.store_id) AS stores,
               COALESCE(SUM(o.net_sales_cents),0) AS net_sales,
               COUNT(o.order_id) AS orders
        FROM dim_branch b
        JOIN dim_region r ON r.region_id = b.region_id
        JOIN dim_store s ON s.branch_id = b.branch_id
        LEFT JOIN fact_orders o
            ON o.store_id = s.store_id AND {VALID_STATUS_CLAUSE}
            AND o.order_date_key BETWEEN :start AND :end
        WHERE 1=1
        {"" if filters.region_id is None else "AND b.region_id = :region_id"}
        {"" if filters.ownership_type is None else "AND s.ownership_type = :ownership_type"}
        GROUP BY b.branch_id, b.branch_name, r.region_name
        ORDER BY b.branch_id
        """,
        params,
    ).fetchall()
    return [
        {
            "branch_id": int(r["branch_id"]),
            "branch_name": r["branch_name"],
            "region_name": r["region_name"],
            "stores": int(r["stores"]),
            "orders": int(r["orders"]),
            "net_sales": round(int(r["net_sales"]) / 100, 2),
        }
        for r in rows
    ]


def stores(
    conn: sqlite3.Connection,
    filters: Filters,
    page: int,
    page_size: int,
    sort: str,
) -> dict:
    where = ["1=1"]
    params: dict = {}
    if filters.region_id is not None:
        where.append("s.region_id = :region_id")
        params["region_id"] = filters.region_id
    if filters.branch_id is not None:
        where.append("s.branch_id = :branch_id")
        params["branch_id"] = filters.branch_id
    if filters.store_id is not None:
        where.append("s.store_id = :store_id")
        params["store_id"] = filters.store_id
    if filters.ownership_type is not None:
        where.append("s.ownership_type = :ownership_type")
        params["ownership_type"] = filters.ownership_type
    where_sql = " AND ".join(where)

    total = conn.execute(
        f"SELECT COUNT(*) FROM dim_store s WHERE {where_sql}", params
    ).fetchone()[0]

    sort_key = sort.lstrip("-")
    sort_col = STORE_SORTS.get(sort_key, "net_sales")
    direction = "DESC" if sort.startswith("-") else "ASC"

    rows = conn.execute(
        f"""
        SELECT s.store_id, s.store_name, s.ownership_type, s.city,
               r.region_name, b.branch_name,
               COALESCE(a.orders,0) AS orders,
               COALESCE(a.net_sales,0) AS net_sales
        FROM dim_store s
        JOIN dim_region r ON r.region_id = s.region_id
        JOIN dim_branch b ON b.branch_id = s.branch_id
        LEFT JOIN (
            SELECT o.store_id, COUNT(*) AS orders, SUM(o.net_sales_cents) AS net_sales
            FROM fact_orders o
            WHERE {VALID_STATUS_CLAUSE} AND o.order_date_key BETWEEN :start AND :end
            GROUP BY o.store_id
        ) a ON a.store_id = s.store_id
        WHERE {where_sql}
        ORDER BY {sort_col} {direction}
        LIMIT :limit OFFSET :offset
        """,
        {**params, "start": filters.start.isoformat(), "end": filters.end.isoformat(),
         "limit": page_size, "offset": (page - 1) * page_size},
    ).fetchall()
    items = []
    for r in rows:
        orders = int(r["orders"])
        net = int(r["net_sales"])
        items.append(
            {
                "store_id": int(r["store_id"]),
                "store_name": r["store_name"],
                "ownership_type": r["ownership_type"],
                "city": r["city"],
                "region_name": r["region_name"],
                "branch_name": r["branch_name"],
                "orders": orders,
                "net_sales": round(net / 100, 2),
                "aov": round(net / orders / 100, 2) if orders else None,
            }
        )
    return {"items": items, "total": int(total), "page": page, "page_size": page_size}


def store_detail(conn: sqlite3.Connection, store_id: int, filters: Filters) -> dict | None:
    row = conn.execute(
        f"""
        SELECT s.store_id, s.store_name, s.ownership_type, s.city, s.district,
               s.store_format, s.area_sqm, s.open_date, s.close_date, s.status,
               r.region_name, b.branch_name,
               COALESCE(a.orders,0) AS orders, COALESCE(a.net_sales,0) AS net_sales
        FROM dim_store s
        JOIN dim_region r ON r.region_id = s.region_id
        JOIN dim_branch b ON b.branch_id = s.branch_id
        LEFT JOIN (
            SELECT o.store_id, COUNT(*) AS orders, SUM(o.net_sales_cents) AS net_sales
            FROM fact_orders o
            WHERE {VALID_STATUS_CLAUSE} AND o.order_date_key BETWEEN :start AND :end
            GROUP BY o.store_id
        ) a ON a.store_id = s.store_id
        WHERE s.store_id = :store_id
        """,
        {"store_id": store_id, "start": filters.start.isoformat(), "end": filters.end.isoformat()},
    ).fetchone()
    if row is None:
        return None
    orders = int(row["orders"])
    net = int(row["net_sales"])
    return {
        "store_id": int(row["store_id"]),
        "store_name": row["store_name"],
        "ownership_type": row["ownership_type"],
        "city": row["city"],
        "district": row["district"],
        "store_format": row["store_format"],
        "area_sqm": row["area_sqm"],
        "open_date": row["open_date"],
        "close_date": row["close_date"],
        "status": row["status"],
        "region_name": row["region_name"],
        "branch_name": row["branch_name"],
        "orders": orders,
        "net_sales": round(net / 100, 2),
        "aov": round(net / orders / 100, 2) if orders else None,
    }


def products(conn: sqlite3.Connection, filters: Filters, sort: str) -> list[dict]:
    join, where, params = _order_join_where(filters)
    sort_key = sort.lstrip("-")
    sort_col = PRODUCT_SORTS.get(sort_key, "net_sales")
    direction = "DESC" if sort.startswith("-") else "ASC"
    rows = conn.execute(
        f"""
        SELECT p.product_id, p.product_name, p.category, p.product_type,
               SUM(i.quantity - i.refund_qty) AS net_qty,
               SUM(i.net_amount_cents - i.refund_amount_cents) AS net_sales,
               SUM(i.cost_amount_cents * (i.quantity - i.refund_qty) / i.quantity) AS net_cogs
        FROM fact_orders o {join}
        JOIN fact_order_items i ON i.order_id = o.order_id
        JOIN dim_product p ON p.product_id = i.product_id
        WHERE {where}
        GROUP BY p.product_id, p.product_name, p.category, p.product_type
        ORDER BY {sort_col} {direction}
        """,
        params,
    ).fetchall()
    total = sum(int(r["net_sales"]) for r in rows)
    return [
        {
            "product_id": int(r["product_id"]),
            "product_name": r["product_name"],
            "category": r["category"],
            "product_type": r["product_type"],
            "net_qty": int(r["net_qty"]),
            "net_sales": round(int(r["net_sales"]) / 100, 2),
            "gross_profit": round((int(r["net_sales"]) - int(r["net_cogs"])) / 100, 2),
            "gross_margin": round(
                (int(r["net_sales"]) - int(r["net_cogs"])) / int(r["net_sales"]), 4
            ) if r["net_sales"] else None,
            "share": round(int(r["net_sales"]) / total, 4) if total else None,
        }
        for r in rows
    ]


def channels(conn: sqlite3.Connection, filters: Filters) -> list[dict]:
    join, where, params = _order_join_where(filters)
    rows = conn.execute(
        f"""
        SELECT c.channel_id, c.channel_name, c.channel_code,
               COUNT(o.order_id) AS orders,
               COALESCE(SUM(o.net_sales_cents),0) AS net_sales,
               COALESCE(SUM(o.platform_commission_cents),0) AS commission
        FROM fact_orders o {join}
        JOIN dim_channel c ON c.channel_id = o.channel_id
        WHERE {where}
        GROUP BY c.channel_id, c.channel_name, c.channel_code
        ORDER BY c.channel_id
        """,
        params,
    ).fetchall()
    cogs_rows = conn.execute(
        f"""
        SELECT o.channel_id,
               SUM(i.cost_amount_cents * (i.quantity - i.refund_qty) / i.quantity) AS cogs
        FROM fact_orders o {join}
        JOIN fact_order_items i ON i.order_id = o.order_id
        WHERE {where}
        GROUP BY o.channel_id
        """,
        params,
    ).fetchall()
    cogs = {r["channel_id"]: int(r["cogs"]) for r in cogs_rows}
    out = []
    for r in rows:
        net = int(r["net_sales"])
        commission = int(r["commission"])
        cost = cogs.get(int(r["channel_id"]), 0)
        out.append(
            {
                "channel_id": int(r["channel_id"]),
                "channel_name": r["channel_name"],
                "channel_code": r["channel_code"],
                "orders": int(r["orders"]),
                "net_sales": round(net / 100, 2),
                "commission": round(commission / 100, 2),
                "profit": round((net - cost - commission) / 100, 2),
            }
        )
    return out


def customers(conn: sqlite3.Connection, filters: Filters) -> dict:
    join, where, params = _order_join_where(filters)
    new_members = conn.execute(
        "SELECT COUNT(*) FROM dim_customer WHERE register_date BETWEEN :start AND :end",
        {"start": filters.start.isoformat(), "end": filters.end.isoformat()},
    ).fetchone()[0]
    row = conn.execute(
        f"""
        SELECT COALESCE(SUM(o.net_sales_cents),0) AS member_sales
        FROM fact_orders o {join}
        WHERE {where} AND o.customer_id IS NOT NULL
        """,
        params,
    ).fetchone()
    repeat = conn.execute(
        f"""
        WITH active AS (
            SELECT o.customer_id, COUNT(*) AS orders
            FROM fact_orders o {join}
            WHERE {where} AND o.customer_id IS NOT NULL
            GROUP BY o.customer_id
        )
        SELECT COUNT(*) AS active,
               SUM(CASE WHEN orders >= 2 THEN 1 ELSE 0 END) AS repeat_members
        FROM active
        """,
        params,
    ).fetchone()
    active = int(repeat["active"])
    repeat_members = int(repeat["repeat_members"] or 0)
    return {
        "new_members": int(new_members),
        "member_sales": round(int(row["member_sales"]) / 100, 2),
        "active_members": active,
        "repeat_members": repeat_members,
        "repeat_rate": round(repeat_members / active, 4) if active else None,
    }


def marketing(conn: sqlite3.Connection, filters: Filters) -> dict:
    join, where, params = _order_join_where(filters)
    rows = conn.execute(
        f"""
        SELECT c.campaign_id, c.campaign_name, c.campaign_type, c.cost_bearer,
               COUNT(o.order_id) AS orders,
               COALESCE(SUM(o.net_sales_cents),0) AS net_sales,
               COALESCE(SUM(o.discount_amount_cents),0) AS discount
        FROM dim_campaign c
        LEFT JOIN fact_orders o
            ON o.campaign_id = c.campaign_id AND {VALID_STATUS_CLAUSE}
            AND o.order_date_key BETWEEN :start AND :end
        {join}
        GROUP BY c.campaign_id, c.campaign_name, c.campaign_type, c.cost_bearer
        ORDER BY net_sales DESC
        """,
        params,
    ).fetchall()
    coupon = conn.execute(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN status='USED' THEN 1 ELSE 0 END) AS used FROM fact_coupon_usage"
    ).fetchone()
    total = int(coupon["total"])
    used = int(coupon["used"] or 0)
    return {
        "campaigns": [
            {
                "campaign_id": int(r["campaign_id"]),
                "campaign_name": r["campaign_name"],
                "campaign_type": r["campaign_type"],
                "cost_bearer": r["cost_bearer"],
                "orders": int(r["orders"]),
                "net_sales": round(int(r["net_sales"]) / 100, 2),
                "discount": round(int(r["discount"]) / 100, 2),
            }
            for r in rows
        ],
        "coupon_redemption": round(used / total, 4) if total else None,
    }


def budgets(conn: sqlite3.Connection, filters: Filters, page: int, page_size: int) -> dict:
    # Budget vs actual revenue by store/month, store scope only.
    where = ["b.budget_type = 'REVENUE'", "b.budget_scope IN ('DIRECT_STORE','FRANCHISE_STORE')"]
    params: dict = {}
    if filters.region_id is not None:
        where.append("s.region_id = :region_id")
        params["region_id"] = filters.region_id
    if filters.branch_id is not None:
        where.append("s.branch_id = :branch_id")
        params["branch_id"] = filters.branch_id
    if filters.store_id is not None:
        where.append("b.store_id = :store_id")
        params["store_id"] = filters.store_id
    if filters.ownership_type is not None:
        where.append("s.ownership_type = :ownership_type")
        params["ownership_type"] = filters.ownership_type
    where_sql = " AND ".join(where)

    total = conn.execute(
        f"""
        SELECT COUNT(*) FROM fact_budget b
        JOIN dim_store s ON s.store_id = b.store_id
        WHERE {where_sql}
        """,
        params,
    ).fetchone()[0]

    rows = conn.execute(
        f"""
        SELECT b.store_id, s.store_name, s.ownership_type, b.month_key,
               b.budget_amount_cents,
               COALESCE(a.net_sales, 0) AS actual_cents
        FROM fact_budget b
        JOIN dim_store s ON s.store_id = b.store_id
        LEFT JOIN (
            SELECT o.store_id, o.order_month_key, SUM(o.net_sales_cents) AS net_sales
            FROM fact_orders o
            WHERE {VALID_STATUS_CLAUSE} AND o.order_date_key BETWEEN :start AND :end
            GROUP BY o.store_id, o.order_month_key
        ) a ON a.store_id = b.store_id AND a.order_month_key = b.month_key
        WHERE {where_sql}
        ORDER BY b.store_id, b.month_key
        LIMIT :limit OFFSET :offset
        """,
        {**params, "start": filters.start.isoformat(), "end": filters.end.isoformat(),
         "limit": page_size, "offset": (page - 1) * page_size},
    ).fetchall()
    items = []
    for r in rows:
        actual = int(r["actual_cents"])
        budget = int(r["budget_amount_cents"])
        items.append(
            {
                "store_id": int(r["store_id"]),
                "store_name": r["store_name"],
                "ownership_type": r["ownership_type"],
                "month_key": r["month_key"],
                "actual_revenue": round(actual / 100, 2),
                "budget_revenue": round(budget / 100, 2),
                "variance": round((actual - budget) / 100, 2),
            }
        )
    return {"items": items, "total": int(total), "page": page, "page_size": page_size}
