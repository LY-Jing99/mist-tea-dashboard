from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta

# Orders that contribute to operational sales. Cancelled and payment-failed
# orders are excluded everywhere through this shared clause.
VALID_STATUS = ("PAID", "COMPLETED", "PARTIAL_REFUND", "REFUNDED")
VALID_CLAUSE = "o.status IN ('PAID', 'COMPLETED', 'PARTIAL_REFUND', 'REFUNDED')"


@dataclass(frozen=True)
class MetricDef:
    metric_id: str
    category: str
    name: str
    unit: str
    definition: str
    formula: str


METRICS: list[MetricDef] = [
    MetricDef(
        "SALES_GROSS", "销售", "商品原价销售额", "CNY",
        "有效订单的商品原价金额合计（未扣折扣、未扣退款）",
        "SUM(fact_orders.gross_amount_cents)",
    ),
    MetricDef(
        "SALES_DISCOUNT", "销售", "折扣金额", "CNY",
        "有效订单的折扣金额合计",
        "SUM(fact_orders.discount_amount_cents)",
    ),
    MetricDef(
        "SALES_NET", "销售", "净销售额", "CNY",
        "有效订单的净销售额合计；已扣折扣与退款",
        "SUM(fact_orders.net_sales_cents)",
    ),
    MetricDef(
        "SALES_ORDERS", "销售", "有效订单量", "单",
        "状态为 PAID/COMPLETED/PARTIAL_REFUND/REFUNDED 的去重订单数",
        "COUNT(*)",
    ),
    MetricDef(
        "SALES_QTY", "销售", "商品销量", "件",
        "有效订单的商品件数合计（含已退款件数）",
        "SUM(fact_order_items.quantity)",
    ),
    MetricDef(
        "SALES_AOV", "销售", "客单价", "CNY",
        "净销售额除以有效订单量",
        "SALES_NET / SALES_ORDERS",
    ),
    MetricDef(
        "SALES_MOM", "销售", "净销售额环比", "%",
        "末月净销售额相对上月的变化率",
        "(末月净销售额 - 上月净销售额) / 上月净销售额",
    ),
    MetricDef(
        "PROD_GROSS_MARGIN", "商品", "商品毛利率", "%",
        "商品净销售额扣除净成本后的毛利占商品净销售额比例",
        "SUM(净销售额 - 净成本) / SUM(净销售额)",
    ),
    MetricDef(
        "PROD_MIX_EFFECT", "商品", "商品结构效应", "CNY",
        "环比口径下，销量结构变化对毛利的贡献（以环比单位毛利为权重）",
        "Σ(份额变化 × 上期单位毛利)",
    ),
    MetricDef(
        "STORE_LABOR_RATE", "门店", "人工成本率", "%",
        "直营门店人工费用占直营净销售额比例",
        "SUM(LABOR 费用) / 直营净销售额",
    ),
    MetricDef(
        "STORE_OP_PROFIT", "门店", "门店经营利润", "CNY",
        "净销售额 - 商品成本 - 门店费用（直营实际 / 加盟商估算）",
        "见门店利润 SQL",
    ),
    MetricDef(
        "CHAN_DELIVERY_COMMISSION", "渠道", "外卖平台佣金", "CNY",
        "外卖渠道的平台佣金合计",
        "SUM(platform_commission_cents) WHERE channel = DELIVERY",
    ),
    MetricDef(
        "CHAN_PROFIT", "渠道", "渠道利润贡献", "CNY",
        "渠道净销售额 - 渠道商品成本 - 平台佣金",
        "净销售额 - 商品成本 - 平台佣金",
    ),
    MetricDef(
        "FIN_GROSS_PROFIT", "财务", "毛利", "CNY",
        "净销售额 - 商品成本",
        "SALES_NET - FIN_COGS",
    ),
    MetricDef(
        "FIN_GROSS_MARGIN", "财务", "毛利率", "%",
        "毛利占净销售额比例",
        "FIN_GROSS_PROFIT / SALES_NET",
    ),
    MetricDef(
        "FIN_OPERATING_PROFIT", "财务", "简化经营利润", "CNY",
        "品牌收入 - 直营商品成本 - 品牌费用",
        "品牌收入 - 直营商品成本 - 品牌费用",
    ),
    MetricDef(
        "FIN_BUDGET_VARIANCE", "财务", "预算差异", "CNY",
        "实际收入 - 预算收入",
        "实际 REVENUE - 预算 REVENUE",
    ),
    MetricDef(
        "MEM_NEW", "会员", "新会员数量", "人",
        "期间注册的会员数",
        "COUNT(dim_customer) WHERE register_date BETWEEN start AND end",
    ),
    MetricDef(
        "MEM_SALES", "会员", "会员销售额", "CNY",
        "会员订单的净销售额合计",
        "SUM(net_sales) WHERE customer_id IS NOT NULL",
    ),
    MetricDef(
        "MEM_REPEAT_RATE", "会员", "会员复购率", "%",
        "期间内至少 2 笔有效订单的会员数 / 期间活跃会员数",
        "COUNT(复购会员) / COUNT(活跃会员)",
    ),
    MetricDef(
        "MEM_COUPON_REDEMPTION", "会员", "优惠券核销率", "%",
        "已核销券数 / 已发券数",
        "COUNT(status='USED') / COUNT(*)",
    ),
]


def scalar(conn: sqlite3.Connection, sql: str, params: dict) -> int | float | None:
    row = conn.execute(sql, params).fetchone()
    if row is None:
        return None
    value = row[0]
    return value if value is not None else None


def _cents_to_yuan(value: int | float | None) -> float | None:
    return round(value / 100, 2) if value is not None else None


def _rate(value: int | float | None) -> float | None:
    return round(value, 4) if value is not None else None


def prev_month_bounds(start: date, end: date) -> tuple[date, date, date, date]:
    """Return (current_month_start, current_month_end, prev_month_start, prev_month_end)."""
    current_start = date(end.year, end.month, 1)
    current_end = end
    if end.month == 1:
        prev_start = date(end.year - 1, 12, 1)
        prev_end = date(end.year - 1, 12, 31)
    else:
        prev_start = date(end.year, end.month - 1, 1)
        prev_end = date(end.year, end.month, 1) - timedelta(days=1)
    # Respect the caller's start bound for the current window.
    current_start = max(current_start, start)
    return current_start, current_end, prev_start, prev_end


def sales_metrics(conn: sqlite3.Connection, start: date, end: date) -> dict:
    params = {"start": start.isoformat(), "end": end.isoformat()}
    row = conn.execute(
        f"""
        SELECT
            COALESCE(SUM(gross_amount_cents), 0) AS gross,
            COALESCE(SUM(discount_amount_cents), 0) AS discount,
            COALESCE(SUM(net_sales_cents), 0) AS net,
            COUNT(*) AS orders
        FROM fact_orders o
        WHERE {VALID_CLAUSE}
          AND o.order_date_key BETWEEN :start AND :end
        """,
        params,
    ).fetchone()
    qty_row = conn.execute(
        f"""
        SELECT COALESCE(SUM(i.quantity), 0)
        FROM fact_orders o
        JOIN fact_order_items i ON i.order_id = o.order_id
        WHERE {VALID_CLAUSE}
          AND o.order_date_key BETWEEN :start AND :end
        """,
        params,
    ).fetchone()

    gross = int(row["gross"])
    discount = int(row["discount"])
    net = int(row["net"])
    orders = int(row["orders"])
    qty = int(qty_row[0])
    aov_cents = round(net / orders) if orders else None
    aov = round(aov_cents / 100, 2) if aov_cents is not None else None

    cur_start, cur_end, prev_start, prev_end = prev_month_bounds(start, end)
    cur_net = scalar(
        conn,
        f"SELECT COALESCE(SUM(net_sales_cents),0) FROM fact_orders o "
        f"WHERE {VALID_CLAUSE} AND o.order_date_key BETWEEN :s AND :e",
        {"s": cur_start.isoformat(), "e": cur_end.isoformat()},
    )
    prev_net = scalar(
        conn,
        f"SELECT COALESCE(SUM(net_sales_cents),0) FROM fact_orders o "
        f"WHERE {VALID_CLAUSE} AND o.order_date_key BETWEEN :s AND :e",
        {"s": prev_start.isoformat(), "e": prev_end.isoformat()},
    )
    mom = None
    if prev_net:
        mom = round((float(cur_net) - float(prev_net)) / float(prev_net), 4)

    return {
        "gross_sales_cents": gross,
        "discount_cents": discount,
        "net_sales_cents": net,
        "orders": orders,
        "quantity": qty,
        "aov_cents": aov_cents,
        "mom": mom,
        "gross_sales": _cents_to_yuan(gross),
        "discount": _cents_to_yuan(discount),
        "net_sales": _cents_to_yuan(net),
        "aov": aov,
    }


def product_metrics(conn: sqlite3.Connection, start: date, end: date) -> dict:
    params = {"start": start.isoformat(), "end": end.isoformat()}
    rows = conn.execute(
        f"""
        SELECT p.product_id, p.product_name, p.category,
               SUM(i.quantity - i.refund_qty) AS net_qty,
               SUM(i.net_amount_cents - i.refund_amount_cents) AS net_sales,
               SUM(i.cost_amount_cents * (i.quantity - i.refund_qty) / i.quantity) AS net_cogs
        FROM fact_orders o
        JOIN fact_order_items i ON i.order_id = o.order_id
        JOIN dim_product p ON p.product_id = i.product_id
        WHERE {VALID_CLAUSE}
          AND o.order_date_key BETWEEN :start AND :end
        GROUP BY p.product_id, p.product_name, p.category
        ORDER BY net_sales DESC
        """,
        params,
    ).fetchall()
    total_net = sum(int(r["net_sales"]) for r in rows)
    products = []
    for r in rows:
        net_sales = int(r["net_sales"])
        net_cogs = int(r["net_cogs"])
        profit = net_sales - net_cogs
        products.append(
            {
                "product_id": int(r["product_id"]),
                "product_name": str(r["product_name"]),
                "category": str(r["category"]),
                "net_qty": int(r["net_qty"]),
                "net_sales_cents": net_sales,
                "net_cogs_cents": net_cogs,
                "gross_profit_cents": profit,
                "gross_margin": round(profit / net_sales, 4) if net_sales else None,
                "share": round(net_sales / total_net, 4) if total_net else None,
                "net_sales": _cents_to_yuan(net_sales),
                "gross_profit": _cents_to_yuan(profit),
            }
        )
    return {"products": products, "total_net_sales_cents": total_net, "total_net_sales": _cents_to_yuan(total_net)}


def product_mix_effect(conn: sqlite3.Connection, start: date, end: date) -> dict:
    """Month-over-month mix/rate decomposition of gross profit.

    mix_effect = Σ (qty_share_cur - qty_share_prev) * unit_margin_prev
    rate_effect = Σ qty_share_cur * (unit_margin_cur - unit_margin_prev)
    """
    cur_start, cur_end, prev_start, prev_end = prev_month_bounds(start, end)

    def load(s: date, e: date):
        rows = conn.execute(
            f"""
            SELECT i.product_id,
                   SUM(i.quantity - i.refund_qty) AS qty,
                   SUM(i.net_amount_cents - i.refund_amount_cents) AS sales,
                   SUM(i.cost_amount_cents * (i.quantity - i.refund_qty) / i.quantity) AS cogs
            FROM fact_orders o
            JOIN fact_order_items i ON i.order_id = o.order_id
            WHERE {VALID_CLAUSE} AND o.order_date_key BETWEEN :s AND :e
            GROUP BY i.product_id
            """,
            {"s": s.isoformat(), "e": e.isoformat()},
        ).fetchall()
        data = {}
        total_qty = sum(int(r["qty"]) for r in rows)
        for r in rows:
            qty = int(r["qty"])
            sales = int(r["sales"])
            cogs = int(r["cogs"])
            data[int(r["product_id"])] = {
                "qty": qty,
                "share": qty / total_qty if total_qty else 0.0,
                "unit_margin": (sales - cogs) / qty if qty else 0.0,
            }
        return data

    cur = load(cur_start, cur_end)
    prev = load(prev_start, prev_end)
    mix_effect = 0.0
    rate_effect = 0.0
    for product_id, cur_row in cur.items():
        prev_row = prev.get(product_id, {"share": 0.0, "unit_margin": 0.0})
        mix_effect += (cur_row["share"] - prev_row["share"]) * prev_row["unit_margin"]
        rate_effect += cur_row["share"] * (cur_row["unit_margin"] - prev_row["unit_margin"])
    return {
        "current_month": cur_end.isoformat(),
        "previous_month": prev_end.isoformat(),
        "mix_effect_cents": round(mix_effect, 2),
        "rate_effect_cents": round(rate_effect, 2),
        "mix_effect": round(mix_effect / 100, 2),
        "rate_effect": round(rate_effect / 100, 2),
    }


def store_metrics(conn: sqlite3.Connection, start: date, end: date) -> dict:
    params = {"start": start.isoformat(), "end": end.isoformat()}
    rows = conn.execute(
        f"""
        SELECT s.store_id, s.store_name, s.ownership_type,
               COALESCE(o.orders, 0) AS orders,
               COALESCE(o.net_sales, 0) AS net_sales,
               COALESCE(i.cogs, 0) AS cogs
        FROM dim_store s
        LEFT JOIN (
            SELECT o.store_id, COUNT(*) AS orders, SUM(o.net_sales_cents) AS net_sales
            FROM fact_orders o
            WHERE {VALID_CLAUSE} AND o.order_date_key BETWEEN :start AND :end
            GROUP BY o.store_id
        ) o ON o.store_id = s.store_id
        LEFT JOIN (
            SELECT o.store_id,
                   SUM(x.cost_amount_cents * (x.quantity - x.refund_qty) / x.quantity) AS cogs
            FROM fact_orders o
            JOIN fact_order_items x ON x.order_id = o.order_id
            WHERE {VALID_CLAUSE} AND o.order_date_key BETWEEN :start AND :end
            GROUP BY o.store_id
        ) i ON i.store_id = s.store_id
        ORDER BY net_sales DESC
        """,
        params,
    ).fetchall()
    stores = []
    for r in rows:
        orders = int(r["orders"])
        net = int(r["net_sales"])
        cogs = int(r["cogs"])
        aov_cents = round(net / orders) if orders else None
        stores.append(
            {
                "store_id": int(r["store_id"]),
                "store_name": str(r["store_name"]),
                "ownership_type": str(r["ownership_type"]),
                "orders": orders,
                "net_sales_cents": net,
                "cogs_cents": cogs,
                "aov_cents": aov_cents,
                "net_sales": _cents_to_yuan(net),
                "aov": round(aov_cents / 100, 2) if aov_cents is not None else None,
            }
        )
    return {"stores": stores}


def store_labor_rate(conn: sqlite3.Connection, start: date, end: date) -> dict:
    direct_net = scalar(
        conn,
        f"SELECT COALESCE(SUM(o.net_sales_cents),0) FROM fact_orders o "
        f"JOIN dim_store s ON s.store_id = o.store_id "
        f"WHERE {VALID_CLAUSE} AND o.order_date_key BETWEEN :start AND :end "
        f"AND s.ownership_type = 'DIRECT'",
        {"start": start.isoformat(), "end": end.isoformat()},
    )
    labor = scalar(
        conn,
        "SELECT COALESCE(SUM(amount_cents),0) FROM fact_store_expenses "
        "WHERE expense_type = 'LABOR' AND expense_scope = 'DIRECT_STORE' "
        "AND month_key BETWEEN :s AND :e",
        {"s": start.strftime("%Y-%m"), "e": end.strftime("%Y-%m")},
    )
    rate = round(float(labor) / float(direct_net), 4) if direct_net else None
    return {
        "direct_net_sales_cents": int(direct_net),
        "labor_cents": int(labor),
        "labor_rate": rate,
        "labor": _cents_to_yuan(int(labor)),
    }


def channel_metrics(conn: sqlite3.Connection, start: date, end: date) -> dict:
    params = {"start": start.isoformat(), "end": end.isoformat()}
    rows = conn.execute(
        f"""
        SELECT c.channel_id, c.channel_name, c.channel_code,
               COALESCE(o.orders, 0) AS orders,
               COALESCE(o.net_sales, 0) AS net_sales,
               COALESCE(o.commission, 0) AS commission,
               COALESCE(i.cogs, 0) AS cogs
        FROM dim_channel c
        LEFT JOIN (
            SELECT o.channel_id,
                   COUNT(*) AS orders,
                   SUM(o.net_sales_cents) AS net_sales,
                   SUM(o.platform_commission_cents) AS commission
            FROM fact_orders o
            WHERE {VALID_CLAUSE} AND o.order_date_key BETWEEN :start AND :end
            GROUP BY o.channel_id
        ) o ON o.channel_id = c.channel_id
        LEFT JOIN (
            SELECT o.channel_id,
                   SUM(x.cost_amount_cents * (x.quantity - x.refund_qty) / x.quantity) AS cogs
            FROM fact_orders o
            JOIN fact_order_items x ON x.order_id = o.order_id
            WHERE {VALID_CLAUSE} AND o.order_date_key BETWEEN :start AND :end
            GROUP BY o.channel_id
        ) i ON i.channel_id = c.channel_id
        ORDER BY c.channel_id
        """,
        params,
    ).fetchall()
    channels = []
    for r in rows:
        orders = int(r["orders"])
        net = int(r["net_sales"])
        cogs = int(r["cogs"])
        commission = int(r["commission"])
        profit = net - cogs - commission
        aov_cents = round(net / orders) if orders else None
        channels.append(
            {
                "channel_id": int(r["channel_id"]),
                "channel_name": str(r["channel_name"]),
                "channel_code": str(r["channel_code"]),
                "orders": orders,
                "net_sales_cents": net,
                "cogs_cents": cogs,
                "commission_cents": commission,
                "profit_cents": profit,
                "aov_cents": aov_cents,
                "net_sales": _cents_to_yuan(net),
                "commission": _cents_to_yuan(commission),
                "profit": _cents_to_yuan(profit),
                "aov": round(aov_cents / 100, 2) if aov_cents is not None else None,
            }
        )
    return {"channels": channels}


def finance_metrics(conn: sqlite3.Connection, start: date, end: date) -> dict:
    params = {"start": start.isoformat(), "end": end.isoformat()}
    # Brand COGS = direct-store order-item cost only (franchise brand revenue is
    # royalty-only in V1, so there is no brand-level franchise COGS).
    direct_cogs = scalar(
        conn,
        f"""
        SELECT COALESCE(SUM(i.cost_amount_cents * (i.quantity - i.refund_qty) / i.quantity), 0)
        FROM fact_orders o
        JOIN dim_store s ON s.store_id = o.store_id
        JOIN fact_order_items i ON i.order_id = o.order_id
        WHERE {VALID_CLAUSE} AND o.order_date_key BETWEEN :start AND :end
          AND s.ownership_type = 'DIRECT'
        """,
        params,
    )
    brand_revenue = scalar(
        conn,
        f"SELECT COALESCE(SUM(brand_revenue_cents),0) FROM fact_orders o "
        f"WHERE {VALID_CLAUSE} AND o.order_date_key BETWEEN :start AND :end",
        params,
    )
    net_sales = scalar(
        conn,
        f"SELECT COALESCE(SUM(net_sales_cents),0) FROM fact_orders o "
        f"WHERE {VALID_CLAUSE} AND o.order_date_key BETWEEN :start AND :end",
        params,
    )

    def expense(expense_type: str) -> int:
        # Brand-level expense line: exclude franchisee-owned costs.
        return int(
            scalar(
                conn,
                "SELECT COALESCE(SUM(amount_cents),0) FROM fact_store_expenses "
                "WHERE expense_type = :t AND cost_bearer = 'BRAND' "
                "AND month_key BETWEEN :s AND :e",
                {"t": expense_type, "s": start.strftime("%Y-%m"), "e": end.strftime("%Y-%m")},
            )
            or 0,
        )

    labor = expense("LABOR")
    rent = expense("RENT")
    marketing = expense("MARKETING")
    other = expense("UTILITIES") + expense("DEPRECIATION") + expense("OTHER") + expense("SUPPORT")
    brand_expense = labor + rent + marketing + other
    # Brand gross profit: brand revenue (direct retail + franchise royalty)
    # minus brand COGS (direct-store product cost only in V1).
    gross_profit = int(brand_revenue) - int(direct_cogs)
    operating_profit = int(brand_revenue) - int(direct_cogs) - int(brand_expense)

    # Budget variance: actual REVENUE minus budget REVENUE (store scope).
    actual_revenue = int(net_sales)
    budget_revenue = int(
        scalar(
            conn,
            "SELECT COALESCE(SUM(budget_amount_cents),0) FROM fact_budget "
            "WHERE budget_type = 'REVENUE' AND budget_scope IN ('DIRECT_STORE','FRANCHISE_STORE') "
            "AND month_key BETWEEN :s AND :e",
            {"s": start.strftime("%Y-%m"), "e": end.strftime("%Y-%m")},
        )
        or 0,
    )
    budget_variance = actual_revenue - budget_revenue

    return {
        "direct_cogs_cents": int(direct_cogs),
        "gross_profit_cents": gross_profit,
        "gross_margin": round(gross_profit / int(brand_revenue), 4) if brand_revenue else None,
        "labor_cents": labor,
        "rent_cents": rent,
        "marketing_cents": marketing,
        "other_opex_cents": other,
        "brand_expense_cents": int(brand_expense),
        "operating_profit_cents": operating_profit,
        "budget_variance_cents": budget_variance,
        "net_sales_cents": int(net_sales),
        "direct_cogs": _cents_to_yuan(int(direct_cogs)),
        "gross_profit": _cents_to_yuan(gross_profit),
        "labor": _cents_to_yuan(labor),
        "rent": _cents_to_yuan(rent),
        "marketing": _cents_to_yuan(marketing),
        "other_opex": _cents_to_yuan(other),
        "operating_profit": _cents_to_yuan(operating_profit),
        "budget_variance": _cents_to_yuan(budget_variance),
    }


def member_metrics(conn: sqlite3.Connection, start: date, end: date) -> dict:
    params = {"start": start.isoformat(), "end": end.isoformat()}
    new_members = int(
        scalar(
            conn,
            "SELECT COUNT(*) FROM dim_customer WHERE register_date BETWEEN :start AND :end",
            params,
        )
        or 0,
    )
    member_sales = int(
        scalar(
            conn,
            f"SELECT COALESCE(SUM(net_sales_cents),0) FROM fact_orders o "
            f"WHERE {VALID_CLAUSE} AND o.customer_id IS NOT NULL "
            f"AND o.order_date_key BETWEEN :start AND :end",
            params,
        )
        or 0,
    )
    repeat_row = conn.execute(
        f"""
        WITH active AS (
            SELECT customer_id, COUNT(*) AS orders
            FROM fact_orders o
            WHERE {VALID_CLAUSE} AND o.customer_id IS NOT NULL
              AND o.order_date_key BETWEEN :start AND :end
            GROUP BY customer_id
        )
        SELECT COUNT(*) AS active,
               SUM(CASE WHEN orders >= 2 THEN 1 ELSE 0 END) AS repeat_members
        FROM active
        """,
        params,
    ).fetchone()
    active = int(repeat_row["active"])
    repeat = int(repeat_row["repeat_members"] or 0)
    repeat_rate = round(repeat / active, 4) if active else None

    coupon_row = conn.execute(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN status = 'USED' THEN 1 ELSE 0 END) AS used "
        "FROM fact_coupon_usage",
    ).fetchone()
    coupon_total = int(coupon_row["total"])
    coupon_used = int(coupon_row["used"] or 0)
    redemption = round(coupon_used / coupon_total, 4) if coupon_total else None

    campaign_rows = conn.execute(
        f"""
        SELECT c.campaign_id, c.campaign_name, c.cost_bearer,
               COUNT(o.order_id) AS orders,
               COALESCE(SUM(o.net_sales_cents),0) AS net_sales,
               COALESCE(SUM(o.discount_amount_cents),0) AS discount,
               (SELECT COALESCE(SUM(cu.discount_amount_cents),0)
                  FROM fact_coupon_usage cu WHERE cu.campaign_id = c.campaign_id) AS coupon_discount
        FROM dim_campaign c
        LEFT JOIN fact_orders o
            ON o.campaign_id = c.campaign_id AND {VALID_CLAUSE}
            AND o.order_date_key BETWEEN :start AND :end
        GROUP BY c.campaign_id, c.campaign_name, c.cost_bearer
        ORDER BY net_sales DESC
        """,
        params,
    ).fetchall()
    campaigns = []
    for r in campaign_rows:
        campaigns.append(
            {
                "campaign_id": int(r["campaign_id"]),
                "campaign_name": str(r["campaign_name"]),
                "cost_bearer": str(r["cost_bearer"]),
                "orders": int(r["orders"]),
                "net_sales_cents": int(r["net_sales"]),
                "discount_cents": int(r["discount"]),
                "coupon_discount_cents": int(r["coupon_discount"] or 0),
                "net_sales": _cents_to_yuan(int(r["net_sales"])),
            }
        )
    return {
        "new_members": new_members,
        "member_sales_cents": member_sales,
        "member_sales": _cents_to_yuan(member_sales),
        "active_members": active,
        "repeat_members": repeat,
        "repeat_rate": repeat_rate,
        "coupon_total": coupon_total,
        "coupon_used": coupon_used,
        "coupon_redemption": redemption,
        "campaigns": campaigns,
    }


def compute_all(conn: sqlite3.Connection, start: date, end: date) -> dict:
    return {
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "sales": sales_metrics(conn, start, end),
        "products": product_metrics(conn, start, end),
        "product_mix": product_mix_effect(conn, start, end),
        "stores": store_metrics(conn, start, end),
        "store_labor_rate": store_labor_rate(conn, start, end),
        "channels": channel_metrics(conn, start, end),
        "finance": finance_metrics(conn, start, end),
        "members": member_metrics(conn, start, end),
    }
