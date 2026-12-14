import { apiGet, ApiError } from "./api.js";
import { formatCNY, formatInt } from "./format.js";

const COLORS = ["#2c5c88", "#3a7aad", "#b0585a", "#b07d3a", "#4a8266"];
const CHARTS = {};

const els = {
  filterBar: document.querySelector("#filter-bar"),
  start: document.querySelector("#start-date"),
  end: document.querySelector("#end-date"),
  ownership: document.querySelector("#ownership"),
  channel: document.querySelector("#channel"),
  refresh: document.querySelector("#refresh"),
  errorBanner: document.querySelector("#error-banner"),
  errorMessage: document.querySelector("#error-message"),
  dataAsOf: document.querySelector("#data-as-of"),
  footerStatus: document.querySelector("#footer-status"),
  kpiRegions: document.querySelector("#kpi-regions"),
  kpiStores: document.querySelector("#kpi-stores"),
  kpiDirect: document.querySelector("#kpi-direct"),
  kpiFranchise: document.querySelector("#kpi-franchise"),
  kpiNet: document.querySelector("#kpi-net"),
  kpiAvg: document.querySelector("#kpi-avg"),
  tableBody: document.querySelector("#region-table tbody"),
};

function query() {
  const params = new URLSearchParams();
  if (els.start.value) params.set("start_date", els.start.value);
  if (els.end.value) params.set("end_date", els.end.value);
  if (els.ownership.value) params.set("ownership_type", els.ownership.value);
  if (els.channel.value) params.set("channel_id", els.channel.value);
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

function setChart(key, option) {
  if (!CHARTS[key]) CHARTS[key] = echarts.init(document.getElementById(`chart-${key}`));
  CHARTS[key].setOption(option, true);
}

function render(rows) {
  const totalStores = rows.reduce((s, r) => s + r.stores, 0);
  const totalDirect = rows.reduce((s, r) => s + r.direct_stores, 0);
  const totalFranchise = rows.reduce((s, r) => s + r.franchise_stores, 0);
  const totalNet = rows.reduce((s, r) => s + r.net_sales, 0);

  els.kpiRegions.textContent = formatInt(rows.length);
  els.kpiStores.textContent = formatInt(totalStores);
  els.kpiDirect.textContent = formatInt(totalDirect);
  els.kpiFranchise.textContent = formatInt(totalFranchise);
  els.kpiNet.textContent = formatCNY(totalNet);
  els.kpiAvg.textContent = totalStores ? formatCNY(totalNet / totalStores) : "—";

  if (rows.length) {
    setChart("sales", {
      color: COLORS,
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      grid: { left: 60, right: 20, top: 20, bottom: 30 },
      xAxis: { type: "value" },
      yAxis: { type: "category", data: rows.map((r) => r.region_name).reverse() },
      series: [{ type: "bar", data: rows.map((r) => r.net_sales).reverse(), barWidth: 16 }],
    });
    setChart("stores", {
      color: ["#2c5c88", "#b07d3a"],
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      legend: { top: 0 },
      grid: { left: 60, right: 20, top: 30, bottom: 30 },
      xAxis: { type: "value" },
      yAxis: { type: "category", data: rows.map((r) => r.region_name).reverse() },
      series: [
        { name: "直营", type: "bar", stack: "s", data: rows.map((r) => r.direct_stores).reverse() },
        { name: "加盟", type: "bar", stack: "s", data: rows.map((r) => r.franchise_stores).reverse() },
      ],
    });
  }

  els.tableBody.innerHTML = "";
  for (const r of rows) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${r.region_name}</td><td>${formatInt(r.stores)}</td><td>${formatInt(r.direct_stores)}</td><td>${formatInt(r.franchise_stores)}</td><td>${formatInt(r.orders)}</td><td>${formatCNY(r.net_sales)}</td><td>${formatCNY(r.net_sales / r.stores)}</td>`;
    els.tableBody.appendChild(tr);
  }
}

function showError(error) {
  els.errorBanner.hidden = false;
  els.errorMessage.textContent =
    error instanceof ApiError ? `${error.message}（${error.code}）` : "无法连接后端 API。";
}

async function loadOptions() {
  const meta = await apiGet("/api/v1/meta/filters");
  els.channel.innerHTML = '<option value="">全部</option>';
  for (const c of meta.channels) {
    const option = document.createElement("option");
    option.value = c.id;
    option.textContent = c.label;
    els.channel.appendChild(option);
  }
}

async function loadData() {
  els.errorBanner.hidden = true;
  const qs = query();
  try {
    const [regions, health] = await Promise.all([
      apiGet(`/api/v1/regions${qs}`),
      apiGet("/api/v1/health"),
    ]);
    render(regions.data);
    els.dataAsOf.textContent = `数据截至 ${els.end.value || "2026-12-31"}`;
    els.footerStatus.textContent = `Schema v${health.database.schema_version} · ${health.phase} · ${health.database.data_status}`;
  } catch (error) {
    showError(error);
  }
}

els.filterBar.addEventListener("change", loadData);
els.filterBar.addEventListener("reset", () => setTimeout(loadData, 0));
els.refresh.addEventListener("click", loadData);
window.addEventListener("resize", () => Object.values(CHARTS).forEach((c) => c.resize()));

async function init() {
  try {
    await loadOptions();
  } catch (error) {
    showError(error);
  }
  await loadData();
}

init();
