from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from app.analytics.metrics import compute_all
from app.db.connection import connect

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB = PROJECT_ROOT / "data" / "mist_tea.db"
JSON_OUT = PROJECT_ROOT / "data" / "p4_metrics_report.json"
MD_OUT = PROJECT_ROOT / "docs" / "12_p4_metrics.md"


def write_markdown(report: dict) -> None:
    lines = ["# P4 统一指标计算模块 · 模拟结果", ""]
    s = report["sales"]
    lines += [
        "## 销售指标",
        "",
        f"- 商品原价销售额：{s['gross_sales']:,.2f} 元",
        f"- 折扣金额：{s['discount']:,.2f} 元",
        f"- 净销售额：{s['net_sales']:,.2f} 元",
        f"- 有效订单量：{s['orders']:,} 单",
        f"- 商品销量：{s['quantity']:,} 件",
        f"- 客单价：{s['aov']:.2f} 元",
        f"- 净销售额环比：{s['mom']:.2%}" if s["mom"] is not None else "- 净销售额环比：—",
        "",
        "## 商品指标",
        "",
        "| 商品 | 品类 | 净销量 | 净销售额（元） | 毛利（元） | 毛利率 | 销售占比 |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for p in report["products"]["products"][:15]:
        lines.append(
            f"| {p['product_name']} | {p['category']} | {p['net_qty']:,} | "
            f"{p['net_sales']:,.2f} | {p['gross_profit']:,.2f} | "
            f"{p['gross_margin']:.2%} | {p['share']:.2%} |"
        )
    mix = report["product_mix"]
    lines += [
        "",
        "## 商品结构效应（环比）",
        "",
        f"- 对比：{mix['previous_month']} → {mix['current_month']}",
        f"- 结构效应：{mix['mix_effect']:,.2f} 元",
        f"- 价格/成本效应：{mix['rate_effect']:,.2f} 元",
        "",
        "## 渠道指标",
        "",
        "| 渠道 | 订单数 | 净销售额（元） | 客单价（元） | 平台佣金（元） | 渠道利润（元） |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for c in report["channels"]["channels"]:
        lines.append(
            f"| {c['channel_name']} | {c['orders']:,} | {c['net_sales']:,.2f} | "
            f"{c['aov']:.2f} | {c['commission']:,.2f} | {c['profit']:,.2f} |"
        )
    f = report["finance"]
    lines += [
        "",
        "## 财务指标",
        "",
        f"- 直营商品成本：{f['direct_cogs']:,.2f} 元",
        f"- 毛利：{f['gross_profit']:,.2f} 元",
        f"- 毛利率：{f['gross_margin']:.2%}",
        f"- 人工费用：{f['labor']:,.2f} 元",
        f"- 房租：{f['rent']:,.2f} 元",
        f"- 营销费用：{f['marketing']:,.2f} 元",
        f"- 其他运营费用：{f['other_opex']:,.2f} 元",
        f"- 简化经营利润：{f['operating_profit']:,.2f} 元",
        f"- 预算差异（收入）：{f['budget_variance']:,.2f} 元",
        "",
        "## 门店指标",
        "",
        "| 门店 | 类型 | 订单数 | 净销售额（元） | 客单价（元） |",
        "|---|---|---:|---:|---:|",
    ]
    for st in report["stores"]["stores"][:15]:
        lines.append(
            f"| {st['store_name']} | {st['ownership_type']} | {st['orders']:,} | "
            f"{st['net_sales']:,.2f} | {st['aov']:.2f} |"
        )
    lab = report["store_labor_rate"]
    lines += [
        "",
        f"- 直营人工成本率：{lab['labor_rate']:.2%}",
        "",
        "## 会员与营销指标",
        "",
        f"- 新会员数量：{report['members']['new_members']:,} 人",
        f"- 会员销售额：{report['members']['member_sales']:,.2f} 元",
        f"- 活跃会员：{report['members']['active_members']:,} 人",
        f"- 复购会员：{report['members']['repeat_members']:,} 人",
        f"- 复购率：{report['members']['repeat_rate']:.2%}",
        f"- 优惠券核销率：{report['members']['coupon_redemption']:.2%}",
        "",
        "## 营销活动表现（前 10）",
        "",
        "| 活动 | 承担方 | 订单数 | 净销售额（元） | 订单折扣（元） | 券核销优惠（元） |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for c in report["members"]["campaigns"][:10]:
        lines.append(
            f"| {c['campaign_name']} | {c['cost_bearer']} | {c['orders']:,} | "
            f"{c['net_sales']:,.2f} | {c['discount_cents']/100:,.2f} | "
            f"{c['coupon_discount_cents']/100:,.2f} |"
        )
    lines.append("")
    MD_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute P4 unified metrics.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--start", type=date.fromisoformat, default=date(2026, 1, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 31))
    args = parser.parse_args()

    conn = connect(args.db, readonly=True)
    try:
        report = compute_all(conn, args.start, args.end)
    finally:
        conn.close()

    JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    write_markdown(report)
    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
