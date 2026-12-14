from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
from app.db.connection import connect

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = PROJECT_ROOT / "data" / "mist_tea.db"
JSON_REPORT = PROJECT_ROOT / "data" / "p3_quality_report.json"
MD_REPORT = PROJECT_ROOT / "docs" / "10_p3_data_report.md"

TABLES = [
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

VALID_ORDER_STATUS = "('PAID', 'COMPLETED', 'PARTIAL_REFUND', 'REFUNDED')"


def count(conn, sql: str, params: tuple = ()) -> int:
    row = conn.execute(sql, params).fetchone()
    return int(row[0]) if row else 0


def scalar(conn, sql: str, params: tuple = ()):
    row = conn.execute(sql, params).fetchone()
    return row[0] if row else None


def build_report(db_path: Path) -> dict:
    conn = connect(db_path, readonly=True)
    try:
        table_counts = {table: count(conn, f"SELECT COUNT(*) FROM {table}") for table in TABLES}
        data_status = str(
            scalar(conn, "SELECT value FROM app_meta WHERE key = 'data_status'") or "UNKNOWN"
        )
        schema_version = int(scalar(conn, "SELECT MAX(version) FROM schema_version") or 0)

        region_rows = conn.execute(
            """
            SELECT r.region_name,
                   COUNT(s.store_id) AS stores,
                   SUM(CASE WHEN s.ownership_type = 'DIRECT' THEN 1 ELSE 0 END) AS direct_stores,
                   SUM(CASE WHEN s.ownership_type = 'FRANCHISE' THEN 1 ELSE 0 END) AS franchise_stores
            FROM dim_region r
            LEFT JOIN dim_store s ON s.region_id = r.region_id
            GROUP BY r.region_id
            ORDER BY r.region_id
            """
        ).fetchall()
        region_counts = [
            {
                "region": str(r["region_name"]),
                "stores": int(r["stores"]),
                "direct": int(r["direct_stores"]),
                "franchise": int(r["franchise_stores"]),
            }
            for r in region_rows
        ]

        ownership_rows = conn.execute(
            """
            SELECT ownership_type, COUNT(*) AS stores
            FROM dim_store GROUP BY ownership_type ORDER BY ownership_type
            """
        ).fetchall()
        ownership = {str(r["ownership_type"]): int(r["stores"]) for r in ownership_rows}

        monthly = pd.read_sql_query(
            f"""
            SELECT order_month_key AS month,
                   COUNT(*) AS orders,
                   SUM(net_sales_cents) AS net_sales_cents,
                   SUM(brand_revenue_cents) AS brand_revenue_cents,
                   SUM(gross_profit_cents) AS gross_profit_cents
            FROM (
                SELECT o.order_month_key,
                       o.net_sales_cents,
                       o.brand_revenue_cents,
                       COALESCE(SUM(i.gross_profit_cents), 0) AS gross_profit_cents
                FROM fact_orders o
                LEFT JOIN fact_order_items i ON i.order_id = o.order_id
                WHERE o.status IN {VALID_ORDER_STATUS}
                GROUP BY o.order_id
            )
            GROUP BY order_month_key
            ORDER BY order_month_key
            """,
            conn,
        )
        monthly_trend = [
            {
                "month": str(row["month"]),
                "orders": int(row["orders"]),
                "net_sales": round(float(row["net_sales_cents"]) / 100, 2),
                "brand_revenue": round(float(row["brand_revenue_cents"]) / 100, 2),
                "gross_profit": round(float(row["gross_profit_cents"]) / 100, 2),
            }
            for _, row in monthly.iterrows()
        ]

        channels = pd.read_sql_query(
            f"""
            SELECT c.channel_name,
                   COUNT(*) AS orders,
                   SUM(o.net_sales_cents) AS net_sales_cents,
                   AVG(o.net_sales_cents) AS avg_ticket_cents
            FROM fact_orders o
            JOIN dim_channel c ON c.channel_id = o.channel_id
            WHERE o.status IN {VALID_ORDER_STATUS}
            GROUP BY c.channel_id
            ORDER BY c.channel_id
            """,
            conn,
        )
        channel_distribution = [
            {
                "channel": str(row["channel_name"]),
                "orders": int(row["orders"]),
                "share": round(int(row["orders"]) / max(1, int(channels["orders"].sum())), 4),
                "net_sales": round(float(row["net_sales_cents"]) / 100, 2),
                "avg_ticket": round(float(row["avg_ticket_cents"]) / 100, 2),
            }
            for _, row in channels.iterrows()
        ]

        closed_store_orders = count(
            conn,
            """
            SELECT COUNT(*)
            FROM fact_orders o
            JOIN dim_store s ON s.store_id = o.store_id
            WHERE s.close_date IS NOT NULL AND o.order_date_key > s.close_date
            """,
        )
        before_open_orders = count(
            conn,
            """
            SELECT COUNT(*)
            FROM fact_orders o
            JOIN dim_store s ON s.store_id = o.store_id
            WHERE o.order_date_key < s.open_date
            """,
        )
        negative_money = count(
            conn,
            """
            SELECT COUNT(*) FROM (
                SELECT gross_amount_cents AS amount FROM fact_orders
                UNION ALL SELECT discount_amount_cents FROM fact_orders
                UNION ALL SELECT net_amount_cents FROM fact_orders
                UNION ALL SELECT paid_amount_cents FROM fact_orders
                UNION ALL SELECT refund_amount_cents FROM fact_orders
                UNION ALL SELECT amount_cents FROM fact_payments
                UNION ALL SELECT refund_amount_cents FROM fact_refunds
                UNION ALL SELECT amount_cents FROM fact_store_expenses
                UNION ALL SELECT budget_amount_cents FROM fact_budget
            ) WHERE amount < 0
            """,
        )
        future_orders = count(
            conn,
            "SELECT COUNT(*) FROM fact_orders WHERE order_date_key > '2026-12-31'",
        )
        date_range = conn.execute(
            "SELECT MIN(order_date_key), MAX(order_date_key) FROM fact_orders"
        ).fetchone()
        fk_violations = [dict(row) for row in conn.execute("PRAGMA foreign_key_check").fetchall()]
        integrity = str(conn.execute("PRAGMA integrity_check").fetchone()[0])
        quality_issues = count(conn, "SELECT COUNT(*) FROM v_data_quality_issues")

        revenue_by_ownership = conn.execute(
            f"""
            SELECT ownership_type,
                   COUNT(*) AS orders,
                   COALESCE(SUM(net_sales_cents), 0) AS net_sales_cents,
                   COALESCE(SUM(brand_revenue_cents), 0) AS brand_revenue_cents,
                   COALESCE(SUM(franchisee_revenue_cents), 0) AS franchisee_revenue_cents
            FROM fact_orders
            WHERE status IN {VALID_ORDER_STATUS}
            GROUP BY ownership_type
            ORDER BY ownership_type
            """
        ).fetchall()
        ownership_revenue = {
            str(r["ownership_type"]): {
                "orders": int(r["orders"]),
                "net_sales": round(float(r["net_sales_cents"]) / 100, 2),
                "brand_revenue": round(float(r["brand_revenue_cents"]) / 100, 2),
                "franchisee_revenue": round(float(r["franchisee_revenue_cents"]) / 100, 2),
            }
            for r in revenue_by_ownership
        }

        checks = {
            "regional_counts_5": len(region_counts) == 5,
            "branch_count_11": count(conn, "SELECT COUNT(*) FROM dim_branch") == 11,
            "store_count_100": count(conn, "SELECT COUNT(*) FROM dim_store") == 100,
            "direct_60": ownership.get("DIRECT", 0) == 60,
            "franchise_40": ownership.get("FRANCHISE", 0) == 40,
            "product_count_50": count(conn, "SELECT COUNT(*) FROM dim_product") == 50,
            "customer_count_30000": count(conn, "SELECT COUNT(*) FROM dim_customer") == 30000,
            "campaign_count_20_to_30": 20 <= count(conn, "SELECT COUNT(*) FROM dim_campaign") <= 30,
            "order_count_100k_to_200k": 100_000 <= table_counts["fact_orders"] <= 200_000,
            "item_count_150k_to_350k": 150_000 <= table_counts["fact_order_items"] <= 350_000,
            "all_orders_in_2026": str(date_range[0]) >= "2026-01-01"
            and str(date_range[1]) <= "2026-12-31",
            "no_future_orders": future_orders == 0,
            "no_orders_after_close": closed_store_orders == 0,
            "no_orders_before_open": before_open_orders == 0,
            "no_negative_money": negative_money == 0,
            "foreign_key_check_clean": not fk_violations,
            "integrity_ok": integrity == "ok",
            "quality_issues_zero": quality_issues == 0,
            "data_status_simulated": data_status == "SIMULATED",
            "schema_version_2": schema_version == 2,
        }

        report = {
            "status": "ok" if all(checks.values()) else "error",
            "data_status": data_status,
            "schema_version": schema_version,
            "table_counts": table_counts,
            "region_counts": region_counts,
            "ownership": ownership,
            "ownership_revenue": ownership_revenue,
            "monthly_trend": monthly_trend,
            "channel_distribution": channel_distribution,
            "date_range": {"min": str(date_range[0]), "max": str(date_range[1])},
            "quality": {
                "foreign_key_violations": fk_violations,
                "integrity": integrity,
                "quality_issue_count": quality_issues,
                "negative_money_rows": negative_money,
                "orders_after_close": closed_store_orders,
                "orders_before_open": before_open_orders,
                "future_orders": future_orders,
            },
            "checks": checks,
        }
        return report
    finally:
        conn.close()


def write_markdown(report: dict) -> None:
    lines = [
        "# P3 模拟经营数据质量报告",
        "",
        f"- 状态：**{report['status']}**",
        f"- 数据状态：`{report['data_status']}`",
        f"- Schema：v{report['schema_version']}",
        f"- 订单日期范围：{report['date_range']['min']} 至 {report['date_range']['max']}",
        "",
        "## 表数据量",
        "",
        "| 表 | 行数 |",
        "|---|---:|",
    ]
    for table, rows in report["table_counts"].items():
        lines.append(f"| `{table}` | {rows:,} |")

    lines += [
        "",
        "## 区域门店",
        "",
        "| 区域 | 门店数 | 直营 | 加盟 |",
        "|---|---:|---:|---:|",
    ]
    for row in report["region_counts"]:
        lines.append(f"| {row['region']} | {row['stores']} | {row['direct']} | {row['franchise']} |")

    lines += [
        "",
        "## 直营/加盟",
        "",
        "| 类型 | 门店数 | 有效订单 | 净销售额（元） | 品牌收入（元） | 加盟商零售额（元） |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for ownership, row in report["ownership_revenue"].items():
        lines.append(
            f"| {ownership} | {report['ownership'].get(ownership, 0)} | {row['orders']:,} | "
            f"{row['net_sales']:,.2f} | {row['brand_revenue']:,.2f} | {row['franchisee_revenue']:,.2f} |"
        )

    lines += [
        "",
        "## 月度营收趋势",
        "",
        "| 月份 | 订单数 | 净销售额（元） | 品牌收入（元） | 毛利（元） |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in report["monthly_trend"]:
        lines.append(
            f"| {row['month']} | {row['orders']:,} | {row['net_sales']:,.2f} | "
            f"{row['brand_revenue']:,.2f} | {row['gross_profit']:,.2f} |"
        )

    lines += [
        "",
        "## 渠道分布",
        "",
        "| 渠道 | 订单数 | 订单占比 | 净销售额（元） | 客单价（元） |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in report["channel_distribution"]:
        lines.append(
            f"| {row['channel']} | {row['orders']:,} | {row['share']:.1%} | "
            f"{row['net_sales']:,.2f} | {row['avg_ticket']:.2f} |"
        )

    lines += [
        "",
        "## 质量检查",
        "",
        "| 检查 | 结果 |",
        "|---|---|",
    ]
    for key, value in report["checks"].items():
        lines.append(f"| `{key}` | {'PASS' if value else 'FAIL'} |")

    lines += [
        "",
        "## 说明",
        "",
        "- 订单量按项目要求压缩到 10–20 万区间，因此单店日均订单量低于真实茶饮门店。",
        "- 所有比率（毛利、租金、人工、渠道占比）按真实业务逻辑校准；绝对规模是演示样本。",
        "- 质量检查为空表示当前数据满足 P2 约束和金额勾稽。",
    ]
    MD_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate P3 generated data.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    report = build_report(args.db)
    JSON_REPORT.parent.mkdir(parents=True, exist_ok=True)
    JSON_REPORT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_markdown(report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["status"] == "ok" else 1)


if __name__ == "__main__":
    main()
