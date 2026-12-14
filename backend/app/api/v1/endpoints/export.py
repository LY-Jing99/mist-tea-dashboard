from __future__ import annotations

import html
import json
import sqlite3
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse

from app.analytics.metrics import finance_metrics
from app.api.deps import get_db
from app.core.config import get_settings
from app.repositories.business import channels as repo_channels
from app.repositories.business import products as repo_products
from app.repositories.sales import (
    channel_mix,
    monthly_trend,
    ownership_mix,
    region_summary,
    sales_summary,
)
from app.services.filters import parse_filters

router = APIRouter()

DETAIL_LIMIT = 300


def _detail_rows(conn: sqlite3.Connection, filters) -> list[dict]:
    join, where, params = filters.order_scope()
    if filters.category:
        where += (
            " AND EXISTS (SELECT 1 FROM fact_order_items i2 "
            "JOIN dim_product p2 ON p2.product_id = i2.product_id "
            "WHERE i2.order_id = o.order_id AND p2.category = :category)"
        )
        params["category"] = filters.category
    rows = conn.execute(
        f"""
        SELECT o.order_date_key AS date, s.store_name AS store,
               p.product_name AS product, p.category AS category,
               i.quantity AS qty, i.unit_price_cents AS unit_price,
               i.net_amount_cents AS amount
        FROM fact_orders o {join}
        JOIN fact_order_items i ON i.order_id = o.order_id
        JOIN dim_store s ON s.store_id = o.store_id
        JOIN dim_product p ON p.product_id = i.product_id
        WHERE {where}
        ORDER BY o.order_date_key DESC, o.order_id DESC
        LIMIT {DETAIL_LIMIT}
        """,
        params,
    ).fetchall()
    return [
        {
            "date": r["date"],
            "store": r["store"],
            "product": r["product"],
            "category": r["category"],
            "qty": int(r["qty"]),
            "unit_price": round(int(r["unit_price"]) / 100, 2),
            "amount": round(int(r["amount"]) / 100, 2),
        }
        for r in rows
    ]


@router.get("/export", response_class=HTMLResponse)
def export_report(
    conn: sqlite3.Connection = Depends(get_db),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    region_id: int | None = Query(default=None),
    branch_id: int | None = Query(default=None),
    store_id: int | None = Query(default=None),
    ownership_type: str | None = Query(default=None),
    channel_id: int | None = Query(default=None),
    product_category: str | None = Query(default=None),
    interactive: bool = Query(default=True),
    details: bool = Query(default=False),
    version: str = Query(default="v1.0"),
):
    filters = parse_filters(
        start_date, end_date, region_id, branch_id, store_id,
        ownership_type, channel_id, product_category,
    )
    settings = get_settings()

    kpis = sales_summary(conn, filters)
    fin = finance_metrics(conn, filters.start, filters.end)
    trend = monthly_trend(conn, filters)
    chan_mix = channel_mix(conn, filters)
    own_mix = ownership_mix(conn, filters)
    regions = region_summary(conn, filters)
    channels = repo_channels(conn, filters)
    products = repo_products(conn, filters, "-net_sales")
    detail_rows = _detail_rows(conn, filters) if details else []

    generated_at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")

    def esc(value) -> str:
        return html.escape(str(value))

    filter_text_parts = []
    if filters.region_id:
        filter_text_parts.append(f"区域 {filters.region_id}")
    if filters.branch_id:
        filter_text_parts.append(f"分公司 {filters.branch_id}")
    if filters.store_id:
        filter_text_parts.append(f"门店 {filters.store_id}")
    if filters.ownership_type:
        filter_text_parts.append(filters.ownership_type)
    if filters.channel_id:
        filter_text_parts.append(f"渠道 {filters.channel_id}")
    if filters.category:
        filter_text_parts.append(f"品类 {filters.category}")
    filter_text = "、".join(filter_text_parts) if filter_text_parts else "全部"

    # Build static tables as HTML strings.
    region_rows_html = "".join(
        f"<tr><td>{esc(r['region_name'])}</td><td>{r['stores']}</td>"
        f"<td>{r['direct_stores']}</td><td>{r['franchise_stores']}</td>"
        f"<td>{r['orders']}</td><td>{r['net_sales']:,.2f}</td></tr>"
        for r in regions
    )
    channel_rows_html = "".join(
        f"<tr><td>{esc(c['channel_name'])}</td><td>{c['orders']}</td>"
        f"<td>{c['net_sales']:,.2f}</td><td>{c['commission']:,.2f}</td>"
        f"<td>{c['profit']:,.2f}</td></tr>"
        for c in channels
    )
    product_rows_html = "".join(
        f"<tr><td>{esc(p['product_name'])}</td><td>{esc(p['category'])}</td>"
        f"<td>{p['net_qty']}</td><td>{p['net_sales']:,.2f}</td>"
        f"<td>{(p['gross_margin'] or 0) * 100:.1f}%</td></tr>"
        for p in products[:15]
    )
    detail_rows_html = "".join(
        f"<tr><td>{esc(d['date'])}</td><td>{esc(d['store'])}</td>"
        f"<td>{esc(d['product'])}</td><td>{esc(d['category'])}</td>"
        f"<td>{d['qty']}</td><td>{d['unit_price']:,.2f}</td>"
        f"<td>{d['amount']:,.2f}</td></tr>"
        for d in detail_rows
    )

    chart_payload = {
        "trend": trend,
        "channel": chan_mix,
        "ownership": own_mix,
        "region": regions,
    }
    chart_json = json.dumps(chart_payload, ensure_ascii=False)

    echarts_js = ""
    chart_init_script = ""
    if interactive:
        echarts_file = settings.project_root / "frontend" / "assets" / "vendor" / "echarts.min.js"
        echarts_js = echarts_file.read_text(encoding="utf-8")
        chart_init_script = """
<script>
const DATA=__DATA__;
const colors=['#2c5c88','#3a7aad','#b0585a','#b07d3a','#4a8266'];
function hbar(id,categories,values){
  const c=echarts.init(document.getElementById(id));
  c.setOption({color:colors,tooltip:{trigger:'axis',axisPointer:{type:'shadow'}},grid:{left:80,right:20,top:20,bottom:30},
    xAxis:{type:'value'},yAxis:{type:'category',data:[...categories].reverse()},
    series:[{type:'bar',data:[...values].reverse(),barWidth:16}]});
}
hbar('c-region',DATA.region.map(r=>r.region_name),DATA.region.map(r=>r.net_sales));
(function(){
  const c=echarts.init(document.getElementById('c-trend'));
  c.setOption({color:colors,tooltip:{trigger:'axis'},grid:{left:60,right:20,top:20,bottom:30},
    xAxis:{type:'category',data:DATA.trend.map(r=>r.month)},yAxis:{type:'value'},
    series:[{name:'净销售额',type:'line',smooth:true,data:DATA.trend.map(r=>r.net_sales),areaStyle:{opacity:.12}}]});
})();
(function(){
  const c=echarts.init(document.getElementById('c-channel'));
  c.setOption({color:colors,tooltip:{trigger:'item',formatter:'{b}: {c} ({d}%)'},
    series:[{type:'pie',radius:['40%','65%'],data:DATA.channel.map(r=>({name:r.channel_name,value:r.net_sales})),label:{formatter:'{b}\\n{d}%'}}]});
})();
(function(){
  const c=echarts.init(document.getElementById('c-ownership'));
  const m={DIRECT:'直营',FRANCHISE:'加盟'};
  c.setOption({color:['#2c5c88','#b07d3a'],tooltip:{trigger:'item',formatter:'{b}: {c} ({d}%)'},
    series:[{type:'pie',radius:'60%',data:DATA.ownership.map(r=>({name:m[r.ownership_type]||r.ownership_type,value:r.net_sales})),label:{formatter:'{b}\\n{d}%'}}]});
})();
window.addEventListener('resize',()=>['c-trend','c-channel','c-ownership','c-region'].forEach(id=>{const d=document.getElementById(id);const i=echarts.getInstanceByDom(d);if(i)i.resize();}));
</script>
""".replace("__DATA__", chart_json)

    aov = kpis["aov"] if kpis["aov"] is not None else "—"
    mom = kpis.get("mom")
    mom_text = f"{mom * 100:.2f}%" if mom is not None else "—"

    details_html = ""
    if details:
        details_html = (
            "<section><h2>逐笔明细（最多 300 条）</h2>"
            "<table><thead><tr><th>日期</th><th>门店</th><th>商品</th>"
            "<th>类别</th><th>数量</th><th>单价</th><th>金额</th></tr></thead>"
            f"<tbody>{detail_rows_html}</tbody></table></section>"
        )

    charts_html = ""
    if interactive:
        charts_html = (
            '<section class="charts">'
            '<div class="chart-card"><h2>月度营收趋势</h2><div id="c-trend" class="box"></div></div>'
            '<div class="chart-card"><h2>渠道结构</h2><div id="c-channel" class="box"></div></div>'
            '<div class="chart-card"><h2>直营 / 加盟</h2><div id="c-ownership" class="box"></div></div>'
            '<div class="chart-card"><h2>区域净销售额</h2><div id="c-region" class="box"></div></div>'
            "</section>"
        )

    document = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MIST TEA 经营分析报告</title>
<style>
:root{{--bg:#f7f2ea;--ink:#27231f;--soft:#5d554d;--teal:#2c5c88;--amber:#b07d3a;--rose:#b0585a;--green:#4a8266;}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:"Inter","Microsoft YaHei",sans-serif;color:var(--ink);background:var(--bg);line-height:1.6;padding:28px}}
h1{{font-size:24px}}h2{{font-size:17px;margin:22px 0 10px;color:var(--teal)}}
.meta{{color:var(--soft);font-size:13px;margin:8px 0 20px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:14px 0}}
.kpi{{background:#fff;border:1px solid rgba(44,92,136,.15);border-radius:12px;padding:14px}}
.kpi b{{display:block;font-size:22px;margin-top:6px}}
.kpi span{{color:var(--soft);font-size:12px}}
table{{width:100%;border-collapse:collapse;background:#fff;border-radius:10px;overflow:hidden;font-size:13px;margin:10px 0}}
th,td{{padding:8px 10px;border-bottom:1px solid rgba(44,92,136,.08);text-align:right}}
th:first-child,td:first-child{{text-align:left}}
th{{background:rgba(44,92,136,.06);color:var(--soft);font-weight:600}}
.charts{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}
.box{{height:300px}}
.chart-card{{background:#fff;border:1px solid rgba(44,92,136,.15);border-radius:12px;padding:14px}}
.note{{color:var(--soft);font-size:12px;margin-top:24px}}
@media(max-width:700px){{.charts{{grid-template-columns:1fr}}}}
</style>
</head>
<body>
<h1>MIST TEA 经营分析报告</h1>
<div class="meta">
期间：{esc(filters.start)} 至 {esc(filters.end)}<br>
筛选：{esc(filter_text)}<br>
生成时间：{esc(generated_at)} · 数据状态：{esc(settings.phase)} · 版本：{esc(version)}
</div>

<div class="kpis">
<div class="kpi"><span>净销售额</span><b>{kpis['net_sales']:,.2f} 元</b></div>
<div class="kpi"><span>有效订单量</span><b>{kpis['orders']:,}</b></div>
<div class="kpi"><span>客单价</span><b>{esc(aov)} 元</b></div>
<div class="kpi"><span>品牌毛利率</span><b>{(fin['gross_margin'] or 0) * 100:.1f}%</b></div>
<div class="kpi"><span>环比</span><b>{esc(mom_text)}</b></div>
<div class="kpi"><span>商品销量</span><b>{kpis['quantity']:,}</b></div>
</div>

{charts_html}

<section><h2>区域汇总</h2>
<table><thead><tr><th>区域</th><th>门店</th><th>直营</th><th>加盟</th><th>订单</th><th>净销售额</th></tr></thead>
<tbody>{region_rows_html}</tbody></table></section>

<section><h2>渠道汇总</h2>
<table><thead><tr><th>渠道</th><th>订单</th><th>净销售额</th><th>佣金</th><th>利润</th></tr></thead>
<tbody>{channel_rows_html}</tbody></table></section>

<section><h2>商品 TOP 15</h2>
<table><thead><tr><th>商品</th><th>品类</th><th>净销量</th><th>净销售额</th><th>毛利率</th></tr></thead>
<tbody>{product_rows_html}</tbody></table></section>

{details_html}

<p class="note">本报告为 MIST TEA 模拟经营数据，非真实品牌经营数据。所有数字由数据库汇总生成，可离线查看。</p>

<script>{echarts_js}</script>
{chart_init_script}
</body>
</html>
"""
    return HTMLResponse(content=document, media_type="text/html")
