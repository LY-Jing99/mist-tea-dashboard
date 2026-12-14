import { apiGet, ApiError } from "./api.js";
import { formatCNY, formatInt, formatPct } from "./format.js";

const COLORS = ["#2c5c88", "#3a7aad", "#b0585a", "#b07d3a", "#4a8266", "#5b9bc7"];
const CHARTS = {};

const els = {
  filterBar: document.querySelector("#filter-bar"),
  start: document.querySelector("#start-date"),
  end: document.querySelector("#end-date"),
  region: document.querySelector("#region"),
  branch: document.querySelector("#branch"),
  ownership: document.querySelector("#ownership"),
  channel: document.querySelector("#channel"),
  store: document.querySelector("#store"),
  refresh: document.querySelector("#refresh"),
  exportButton: document.querySelector("#export-button"),
  errorBanner: document.querySelector("#error-banner"),
  errorMessage: document.querySelector("#error-message"),
  dataAsOf: document.querySelector("#data-as-of"),
  footerStatus: document.querySelector("#footer-status"),
  kpiNet: document.querySelector("#kpi-net"),
  kpiNetSub: document.querySelector("#kpi-net-sub"),
  kpiOrders: document.querySelector("#kpi-orders"),
  kpiAov: document.querySelector("#kpi-aov"),
  kpiMargin: document.querySelector("#kpi-margin"),
  kpiMom: document.querySelector("#kpi-mom"),
  kpiQty: document.querySelector("#kpi-qty"),
  productEmpty: document.querySelector("#product-empty"),
  productTable: document.querySelector("#product-table"),
};

function readFilters() {
  return {
    start_date: els.start.value || undefined,
    end_date: els.end.value || undefined,
    region_id: els.region.value || undefined,
    branch_id: els.branch.value || undefined,
    ownership_type: els.ownership.value || undefined,
    channel_id: els.channel.value || undefined,
    store_id: els.store.value || undefined,
  };
}

function buildQuery() {
  const params = new URLSearchParams();
  const f = readFilters();
  for (const [key, value] of Object.entries(f)) {
    if (value) params.set(key, value);
  }
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

function setChart(key, option) {
  if (!CHARTS[key]) {
    const dom = document.getElementById(`chart-${key}`);
    if (!dom) return;
    CHARTS[key] = echarts.init(dom);
  }
  CHARTS[key].setOption(option, true);
}

function showEmpty(key) {
  const dom = document.getElementById(`chart-${key}`);
  if (dom) dom.innerHTML = '<div class="state-box">暂无数据</div>';
}

function renderTrend(rows) {
  if (!rows.length) return showEmpty("trend");
  setChart("trend", {
    color: COLORS,
    tooltip: { trigger: "axis" },
    grid: { left: 50, right: 20, top: 24, bottom: 30 },
    xAxis: { type: "category", data: rows.map((r) => r.month) },
    yAxis: [
      { type: "value", name: "元" },
      { type: "value", name: "单", splitLine: { show: false } },
    ],
    series: [
      { name: "净销售额", type: "line", smooth: true, data: rows.map((r) => r.net_sales), areaStyle: { opacity: 0.12 } },
      { name: "订单量", type: "bar", yAxisIndex: 1, data: rows.map((r) => r.orders), barWidth: 10 },
    ],
  });
}

function renderChannel(rows) {
  if (!rows.length) return showEmpty("channel");
  setChart("channel", {
    color: COLORS,
    tooltip: { trigger: "item", formatter: "{b}: {c} 元 ({d}%)" },
    series: [
      {
        type: "pie",
        radius: ["42%", "68%"],
        center: ["50%", "50%"],
        data: rows.map((r) => ({ name: r.channel_name, value: r.net_sales })),
        label: { formatter: "{b}\n{d}%" },
      },
    ],
  });
}

function renderOwnership(rows) {
  if (!rows.length) return showEmpty("ownership");
  const map = { DIRECT: "直营", FRANCHISE: "加盟" };
  setChart("ownership", {
    color: ["#2c5c88", "#b07d3a"],
    tooltip: { trigger: "item", formatter: "{b}: {c} 元 ({d}%)" },
    series: [
      {
        type: "pie",
        radius: "65%",
        center: ["50%", "50%"],
        data: rows.map((r) => ({ name: map[r.ownership_type] || r.ownership_type, value: r.net_sales })),
        label: { formatter: "{b}\n{d}%" },
      },
    ],
  });
}

function renderRegion(rows) {
  if (!rows.length) return showEmpty("region");
  setChart("region", {
    color: COLORS,
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    grid: { left: 60, right: 20, top: 20, bottom: 30 },
    xAxis: { type: "value" },
    yAxis: { type: "category", data: rows.map((r) => r.region_name).reverse() },
    series: [
      { type: "bar", data: rows.map((r) => r.net_sales).reverse(), barWidth: 16 },
    ],
  });
}

function renderProducts(rows) {
  const tbody = els.productTable.querySelector("tbody");
  tbody.innerHTML = "";
  els.productEmpty.hidden = rows.length > 0;
  els.productTable.hidden = rows.length === 0;
  for (const p of rows.slice(0, 10)) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${p.product_name}</td><td>${p.category}</td><td>${formatInt(p.net_qty)}</td><td>${formatCNY(p.net_sales)}</td><td>${formatPct(p.gross_margin)}</td>`;
    tbody.appendChild(tr);
  }
}

function renderKpis(kpis, finance) {
  els.kpiNet.textContent = formatCNY(kpis.net_sales);
  els.kpiNetSub.textContent = `原价 ${formatCNY(kpis.gross_sales)} · 折扣 ${formatCNY(kpis.discount)}`;
  els.kpiOrders.textContent = formatInt(kpis.orders);
  els.kpiAov.textContent = kpis.aov != null ? `¥ ${Number(kpis.aov).toFixed(2)}` : "—";
  els.kpiMargin.textContent = formatPct(finance.gross_margin);
  if (kpis.mom != null) {
    els.kpiMom.textContent = `${(kpis.mom * 100).toFixed(2)}%`;
    els.kpiMom.className = `kpi-card__value ${kpis.mom >= 0 ? "up" : "down"}`;
  } else {
    els.kpiMom.textContent = "—";
  }
  els.kpiQty.textContent = formatInt(kpis.quantity);
}

function showError(error) {
  els.errorBanner.hidden = false;
  els.errorMessage.textContent =
    error instanceof ApiError ? `${error.message}（${error.code}）` : "无法连接后端 API。";
}

function showLoading() {
  els.errorBanner.hidden = true;
  ["net", "orders", "aov", "margin", "mom", "qty"].forEach((k) => {
    els[`kpi${k[0].toUpperCase()}${k.slice(1)}`]?.classList.remove("up", "down");
  });
}

async function loadFilterOptions() {
  const meta = await apiGet("/api/v1/meta/filters");
  const fill = (select, items) => {
    const current = select.value;
    select.innerHTML = '<option value="">全部</option>';
    for (const item of items) {
      const option = document.createElement("option");
      option.value = item.id;
      option.textContent = item.label;
      select.appendChild(option);
    }
    select.value = current || "";
  };
  fill(els.region, meta.regions);
  fill(els.branch, meta.branches);
  fill(els.channel, meta.channels);
  fill(els.store, meta.stores);
}

async function loadData() {
  showLoading();
  const qs = buildQuery();
  try {
    const [kpis, trend, mix, regions, products, finance, health] = await Promise.all([
      apiGet(`/api/v1/overview/kpis${qs}`),
      apiGet(`/api/v1/overview/trend${qs}`),
      apiGet(`/api/v1/overview/mix${qs}`),
      apiGet(`/api/v1/regions${qs}`),
      apiGet(`/api/v1/products${qs}&sort=-net_sales`),
      apiGet(`/api/v1/finance?start_date=${els.start.value || "2026-01-01"}&end_date=${els.end.value || "2026-12-31"}`),
      apiGet("/api/v1/health"),
    ]);

    renderKpis(kpis.data, finance.data);
    renderTrend(trend.data);
    renderChannel(mix.data.channels);
    renderOwnership(mix.data.ownership);
    renderRegion(regions.data);
    renderProducts(products.data);

    els.dataAsOf.textContent = `数据截至 ${els.end.value || "2026-12-31"}`;
    els.footerStatus.textContent =
      `Schema v${health.database.schema_version} · ${health.phase} · ${health.database.data_status}`;
  } catch (error) {
    showError(error);
  }
}

function resizeCharts() {
  Object.values(CHARTS).forEach((c) => c.resize());
}

async function exportReport() {
  const params = new URLSearchParams();
  const f = readFilters();
  for (const [key, value] of Object.entries(f)) {
    if (value) params.set(key, value);
  }
  params.set("interactive", "true");
  params.set("details", "false");
  params.set("version", "v1.0");
  els.exportButton.disabled = true;
  els.exportButton.textContent = "生成中…";
  try {
    const response = await fetch(`/api/v1/export?${params.toString()}`);
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new Error(body?.error?.message || `HTTP ${response.status}`);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "MIST-TEA-report.html";
    link.style.display = "none";
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
    els.exportButton.textContent = "已下载";
    setTimeout(() => {
      els.exportButton.textContent = "下载离线报告";
    }, 2000);
  } catch (error) {
    showError(error);
  } finally {
    els.exportButton.disabled = false;
    els.exportButton.textContent = "下载离线报告";
  }
}

els.filterBar.addEventListener("change", loadData);
els.filterBar.addEventListener("reset", () => setTimeout(loadData, 0));
els.refresh.addEventListener("click", loadData);
els.exportButton.addEventListener("click", exportReport);
window.addEventListener("resize", resizeCharts);

async function init() {
  try {
    await loadFilterOptions();
  } catch (error) {
    showError(error);
  }
  await loadData();
}

init();
