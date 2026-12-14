import { apiGet, ApiError } from "./api.js";
import { formatCNY, formatInt, formatPct } from "./format.js";

const COLORS = ["#2c5c88", "#3a7aad", "#b0585a", "#b07d3a", "#4a8266", "#5b9bc7"];
const CHARTS = {};
const PAGE = window.location.pathname.replace(/^\//, "") || "overview";

const PAGE_META = {
  stores: { title: "门店分析", sub: "门店经营效率与排名" },
  products: { title: "商品分析", sub: "商品销售、毛利与结构" },
  channels: { title: "渠道分析", sub: "堂食 / 自取 / 外卖" },
  members: { title: "会员与营销", sub: "会员、复购与优惠券" },
  finance: { title: "财务分析", sub: "收入、成本、费用与利润" },
  supply: { title: "供应链", sub: "库存与采购（数据模型待接入）" },
};

const els = {
  title: document.querySelector("#page-title"),
  body: document.querySelector("#page-body"),
  filterBar: document.querySelector("#filter-bar"),
  start: document.querySelector("#start-date"),
  end: document.querySelector("#end-date"),
  region: document.querySelector("#region"),
  branch: document.querySelector("#branch"),
  ownership: document.querySelector("#ownership"),
  channel: document.querySelector("#channel"),
  refresh: document.querySelector("#refresh"),
  errorBanner: document.querySelector("#error-banner"),
  errorMessage: document.querySelector("#error-message"),
  dataAsOf: document.querySelector("#data-as-of"),
  footerStatus: document.querySelector("#footer-status"),
};

function qs() {
  const p = new URLSearchParams();
  if (els.start.value) p.set("start_date", els.start.value);
  if (els.end.value) p.set("end_date", els.end.value);
  if (els.region.value) p.set("region_id", els.region.value);
  if (els.branch.value) p.set("branch_id", els.branch.value);
  if (els.ownership.value) p.set("ownership_type", els.ownership.value);
  if (els.channel.value) p.set("channel_id", els.channel.value);
  const s = p.toString();
  return s ? `?${s}` : "";
}

function kpi(label, value, sub = "") {
  return `<article class="kpi-card glass"><div class="kpi-card__label">${label}</div><div class="kpi-card__value">${value}</div><div class="kpi-card__sub">${sub}</div></article>`;
}

function table(headers, rows) {
  const th = headers.map((h) => `<th>${h}</th>`).join("");
  const tr = rows
    .map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`)
    .join("");
  return `<section class="table-card glass"><div class="table-card__head"><h3>明细</h3></div><table class="data-table"><thead><tr>${th}</tr></thead><tbody>${tr}</tbody></table></section>`;
}

function charts(items) {
  const cards = items
    .map(
      (c) => `<article class="chart-card glass"><div class="chart-card__head"><h3>${c.title}</h3><span class="chart-card__hint">${c.hint || ""}</span></div><div class="chart-box" id="chart-${c.id}"></div></article>`,
    )
    .join("");
  return `<section class="chart-grid">${cards}</section>`;
}

function initCharts(items) {
  for (const c of items) {
    const dom = document.getElementById(`chart-${c.id}`);
    if (!dom) continue;
    CHARTS[c.id] = echarts.init(dom);
    CHARTS[c.id].setOption(c.option, true);
  }
}

function barOption(names, values, horizontal = true) {
  return {
    color: COLORS,
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    grid: { left: horizontal ? 110 : 50, right: 20, top: 20, bottom: 30 },
    xAxis: horizontal ? { type: "value" } : { type: "category", data: names },
    yAxis: horizontal ? { type: "category", data: [...names].reverse() } : { type: "value" },
    series: [{ type: "bar", data: horizontal ? [...values].reverse() : values, barWidth: 14 }],
  };
}

function pieOption(data, colors = COLORS) {
  return {
    color: colors,
    tooltip: { trigger: "item", formatter: "{b}: {c} ({d}%)" },
    series: [{ type: "pie", radius: ["40%", "68%"], data, label: { formatter: "{b}\n{d}%" } }],
  };
}

async function loadStores() {
  const q = qs();
  const [stores, regions, kpis] = await Promise.all([
    apiGet(`/api/v1/stores?page=1&page_size=50&sort=-net_sales${q.replace("?", "&")}`),
    apiGet(`/api/v1/regions${q}`),
    apiGet(`/api/v1/overview/kpis${q}`),
  ]);
  const rows = stores.data.items;
  const direct = regions.data.reduce((s, r) => s + r.direct_stores, 0);
  const franchise = regions.data.reduce((s, r) => s + r.franchise_stores, 0);
  return {
    kpis: [
      kpi("门店数", formatInt(stores.data.total)),
      kpi("直营门店", formatInt(direct)),
      kpi("加盟门店", formatInt(franchise)),
      kpi("净销售额", formatCNY(kpis.data.net_sales)),
    ],
    charts: [
      {
        id: "store-rank",
        title: "门店净销售额 TOP 15",
        option: barOption(rows.slice(0, 15).map((s) => s.store_name), rows.slice(0, 15).map((s) => s.net_sales)),
      },
    ],
    table: table(
      ["门店", "类型", "区域", "订单", "净销售额", "客单价"],
      rows.map((s) => [s.store_name, s.ownership_type === "DIRECT" ? "直营" : "加盟", s.region_name, formatInt(s.orders), formatCNY(s.net_sales), `¥${s.aov ?? "—"}`]),
    ),
  };
}

async function loadProducts() {
  const q = qs();
  const data = (await apiGet(`/api/v1/products${q}${q ? "&" : "?"}sort=-net_sales`)).data;
  const total = data.reduce((s, p) => s + p.net_sales, 0);
  const totalProfit = data.reduce((s, p) => s + p.gross_profit, 0);
  const avgMargin = total ? totalProfit / total : null;
  return {
    kpis: [
      kpi("SKU 数", formatInt(data.length)),
      kpi("净销售额", formatCNY(total)),
      kpi("平均毛利率", formatPct(avgMargin)),
      kpi("销量冠军", data[0]?.product_name || "—"),
    ],
    charts: [
      {
        id: "product-rank",
        title: "商品净销售额 TOP 15",
        option: barOption(data.slice(0, 15).map((p) => p.product_name), data.slice(0, 15).map((p) => p.net_sales)),
      },
    ],
    table: table(
      ["商品", "品类", "净销量", "净销售额", "毛利率", "占比"],
      data.slice(0, 30).map((p) => [p.product_name, p.category, formatInt(p.net_qty), formatCNY(p.net_sales), formatPct(p.gross_margin), formatPct(p.share)]),
    ),
  };
}

async function loadChannels() {
  const data = (await apiGet(`/api/v1/channels${qs()}`)).data;
  const total = data.reduce((s, c) => s + c.net_sales, 0);
  const delivery = data.find((c) => c.channel_code === "DELIVERY") || {};
  return {
    kpis: [
      kpi("渠道数", formatInt(data.length)),
      kpi("净销售额", formatCNY(total)),
      kpi("外卖佣金", formatCNY(delivery.commission || 0)),
      kpi("外卖利润", formatCNY(delivery.profit || 0)),
    ],
    charts: [
      {
        id: "channel-pie",
        title: "渠道净销售额结构",
        option: pieOption(data.map((c) => ({ name: c.channel_name, value: c.net_sales }))),
      },
    ],
    table: table(
      ["渠道", "订单", "净销售额", "平台佣金", "渠道利润"],
      data.map((c) => [c.channel_name, formatInt(c.orders), formatCNY(c.net_sales), formatCNY(c.commission), formatCNY(c.profit)]),
    ),
  };
}

async function loadMembers() {
  const q = qs();
  const [m, k] = await Promise.all([
    apiGet(`/api/v1/customers${q}`),
    apiGet(`/api/v1/overview/kpis${q}`),
  ]);
  const memberSales = m.data.member_sales;
  const total = k.data.net_sales;
  return {
    kpis: [
      kpi("新会员", formatInt(m.data.new_members), "期间注册"),
      kpi("会员销售额", formatCNY(memberSales)),
      kpi("活跃会员", formatInt(m.data.active_members)),
      kpi("复购率", formatPct(m.data.repeat_rate)),
    ],
    charts: [
      {
        id: "member-pie",
        title: "会员 / 非会员净销售额",
        option: pieOption(
          [
            { name: "会员", value: memberSales },
            { name: "非会员", value: Math.max(0, total - memberSales) },
          ],
          ["#2c5c88", "#b07d3a"],
        ),
      },
    ],
    table: table(
      ["指标", "值"],
      [
        ["新会员数量", formatInt(m.data.new_members)],
        ["会员销售额", formatCNY(memberSales)],
        ["活跃会员", formatInt(m.data.active_members)],
        ["复购会员", formatInt(m.data.repeat_members)],
        ["复购率", formatPct(m.data.repeat_rate)],
      ],
    ),
  };
}

async function loadFinance() {
  const q = `?start_date=${els.start.value || "2026-01-01"}&end_date=${els.end.value || "2026-12-31"}`;
  const f = (await apiGet(`/api/v1/finance${q}`)).data;
  const expenseData = [
    { name: "直营商品成本", value: f.direct_cogs },
    { name: "人工", value: f.labor },
    { name: "房租", value: f.rent },
    { name: "营销", value: f.marketing },
    { name: "其他", value: f.other_opex },
  ];
  return {
    kpis: [
      kpi("毛利", formatCNY(f.gross_profit)),
      kpi("毛利率", formatPct(f.gross_margin)),
      kpi("简化经营利润", formatCNY(f.operating_profit)),
      kpi("收入预算差异", formatCNY(f.budget_variance)),
    ],
    charts: [
      {
        id: "finance-pie",
        title: "成本 / 费用结构",
        option: pieOption(expenseData),
      },
    ],
    table: table(
      ["项目", "金额"],
      [
        ["直营商品成本", formatCNY(f.direct_cogs)],
        ["毛利", formatCNY(f.gross_profit)],
        ["人工费用", formatCNY(f.labor)],
        ["房租", formatCNY(f.rent)],
        ["营销费用", formatCNY(f.marketing)],
        ["其他运营费用", formatCNY(f.other_opex)],
        ["简化经营利润", formatCNY(f.operating_profit)],
        ["预算差异（收入）", formatCNY(f.budget_variance)],
      ],
    ),
  };
}

function loadSupply() {
  return {
    kpis: [],
    charts: [],
    table: `<section class="table-card glass"><div class="table-card__head"><h3>供应链数据尚未接入</h3></div><div class="panel__body"><div class="notice">P2 的 15 张 V1 表不包含原料、BOM、采购、库存、供应商表。供应链页需要先扩展数据模型，当前不展示任何虚构库存数字。<br><br>已预留：40 种原材料参数（ETL 配置），待后续供应链模块落库。</div></div></section>`,
  };
}

function renderPage(result) {
  els.body.innerHTML = `<section class="kpi-grid">${result.kpis.join("")}</section>${result.charts.length ? charts(result.charts) : ""}${result.table || ""}`;
  initCharts(result.charts);
}

function showError(error) {
  els.errorBanner.hidden = false;
  els.errorMessage.textContent =
    error instanceof ApiError ? `${error.message}（${error.code}）` : "无法连接后端 API。";
}

async function loadOptions() {
  const meta = await apiGet("/api/v1/meta/filters");
  const fill = (select, items) => {
    select.innerHTML = '<option value="">全部</option>';
    for (const item of items) {
      const option = document.createElement("option");
      option.value = item.id;
      option.textContent = item.label;
      select.appendChild(option);
    }
  };
  fill(els.region, meta.regions);
  fill(els.branch, meta.branches);
  fill(els.channel, meta.channels);
}

const LOADERS = {
  stores: loadStores,
  products: loadProducts,
  channels: loadChannels,
  members: loadMembers,
  finance: loadFinance,
  supply: loadSupply,
};

async function loadData() {
  els.errorBanner.hidden = true;
  try {
    const result = await (LOADERS[PAGE] || loadStores)();
    renderPage(result);
    els.dataAsOf.textContent = `数据截至 ${els.end.value || "2026-12-31"}`;
    const health = await apiGet("/api/v1/health");
    els.footerStatus.textContent = `Schema v${health.database.schema_version} · ${health.phase} · ${health.database.data_status}`;
  } catch (error) {
    showError(error);
  }
}

async function init() {
  const meta = PAGE_META[PAGE] || PAGE_META.stores;
  els.title.textContent = meta.title;
  document.title = `MIST TEA · ${meta.title}`;
  const nav = document.querySelector(`.nav__item[data-page="${PAGE}"]`);
  if (nav) nav.classList.add("is-active");

  const fields = els.filterBar.querySelectorAll(".field");
  if (PAGE === "finance") {
    fields.forEach((field, index) => {
      if (index >= 2) field.style.display = "none";
    });
  }
  if (PAGE === "supply") {
    els.filterBar.style.display = "none";
  }

  try {
    await loadOptions();
  } catch (error) {
    showError(error);
  }
  await loadData();
}

els.filterBar.addEventListener("change", loadData);
els.filterBar.addEventListener("reset", () => setTimeout(loadData, 0));
els.refresh.addEventListener("click", loadData);
window.addEventListener("resize", () => Object.values(CHARTS).forEach((c) => c.resize()));

init();
