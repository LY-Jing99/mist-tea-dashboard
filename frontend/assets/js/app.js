import { ApiError, apiGet } from "./api.js";

const elements = {
  body: document.body,
  refresh: document.querySelector("#refresh"),
  errorBanner: document.querySelector("#error-banner"),
  errorMessage: document.querySelector("#error-message"),
  apiDot: document.querySelector("#api-dot"),
  apiState: document.querySelector("#api-state"),
  apiDetail: document.querySelector("#api-detail"),
  dbDot: document.querySelector("#db-dot"),
  dbState: document.querySelector("#db-state"),
  dbDetail: document.querySelector("#db-detail"),
  schemaDot: document.querySelector("#schema-dot"),
  schemaState: document.querySelector("#schema-state"),
  schemaDetail: document.querySelector("#schema-detail"),
  dataDot: document.querySelector("#data-dot"),
  dataState: document.querySelector("#data-state"),
  dataDetail: document.querySelector("#data-detail"),
  orbitLabel: document.querySelector("#orbit-label"),
  lastCheck: document.querySelector("#last-check"),
  checkApi: document.querySelector("#check-api"),
  checkDb: document.querySelector("#check-db"),
  checkFk: document.querySelector("#check-fk"),
  checkSchema: document.querySelector("#check-schema"),
  checkData: document.querySelector("#check-data"),
};

const DATA_STATUS_LABELS = {
  NOT_GENERATED: "未生成",
  SIMULATED: "模拟数据",
  OK: "已就绪",
  UNKNOWN: "未知",
};

function setDot(element, state) {
  element.classList.remove("is-ok", "is-warn", "is-error");
  if (state === "ok") element.classList.add("is-ok");
  if (state === "warn") element.classList.add("is-warn");
  if (state === "error") element.classList.add("is-error");
}

function setText(element, value) {
  element.textContent = value;
}

function nowLabel() {
  return new Intl.DateTimeFormat("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).format(new Date());
}

function showError(error) {
  elements.body.dataset.apiState = "error";
  elements.errorBanner.hidden = false;
  elements.errorMessage.textContent =
    error instanceof ApiError
      ? `${error.message}（${error.code}）`
      : "无法连接后端 API，请确认服务已启动。";

  setDot(elements.apiDot, "error");
  setText(elements.apiState, "异常");
  setText(elements.apiDetail, "后端 API 未响应");
  setDot(elements.dbDot, "error");
  setText(elements.dbState, "未知");
  setText(elements.dbDetail, "无法读取数据库状态");
  setDot(elements.schemaDot, "error");
  setText(elements.schemaState, "—");
  setText(elements.schemaDetail, "无法读取 schema 版本");
  setDot(elements.dataDot, "error");
  setText(elements.dataState, "—");
  setText(elements.dataDetail, "无法读取数据状态");
  setText(elements.orbitLabel, "OFFLINE");
  setText(elements.checkApi, "连接失败");
  setText(elements.checkDb, "无法读取");
  setText(elements.checkFk, "无法读取");
  setText(elements.checkSchema, "无法读取");
  setText(elements.checkData, "无法读取");
  setText(elements.lastCheck, `检查失败 · ${nowLabel()}`);
}

function renderHealth(health) {
  const database = health.database;
  const integrityOk = database.integrity === "ok";
  const schemaOk = database.schema_version === 2;

  elements.body.dataset.apiState = health.status === "ok" ? "ok" : "warn";
  elements.errorBanner.hidden = true;

  setDot(elements.apiDot, health.status === "ok" ? "ok" : "warn");
  setText(elements.apiState, health.status === "ok" ? "正常" : "降级");
  setText(elements.apiDetail, `${health.app} v${health.version} · ${health.environment}`);

  setDot(elements.dbDot, integrityOk ? "ok" : "error");
  setText(elements.dbState, integrityOk ? "正常" : "异常");
  setText(
    elements.dbDetail,
    `${database.file} · ${database.table_count} 张表 · ${database.integrity}`,
  );

  setDot(elements.schemaDot, schemaOk ? "ok" : "warn");
  setText(elements.schemaState, database.schema_version ? `v${database.schema_version}` : "—");
  setText(elements.schemaDetail, `阶段 ${health.phase} · schema_version`);

  const dataState = DATA_STATUS_LABELS[database.data_status] || database.data_status;
  setDot(
    elements.dataDot,
    database.data_status === "NOT_GENERATED" ? "warn" : "ok",
  );
  setText(elements.dataState, dataState);
  setText(elements.dataDetail, "15 张业务表已建立");

  setText(elements.orbitLabel, "API\nOK");
  setText(elements.checkApi, `正常 · ${health.app} v${health.version}`);
  setText(elements.checkDb, `正常 · ${database.file} · ${database.table_count} 张表`);
  setText(
    elements.checkFk,
    database.foreign_keys ? "已启用（PRAGMA foreign_keys = ON）" : "未启用",
  );
  setText(
    elements.checkSchema,
    database.schema_version ? `v${database.schema_version} · ${health.phase}` : "未初始化",
  );
  setText(elements.checkData, `${dataState} · ${database.data_status}`);
  setText(elements.lastCheck, `最近检查 · ${nowLabel()}`);
}

function renderFreshness(freshness) {
  const dataState = DATA_STATUS_LABELS[freshness.data_status] || freshness.data_status;
  setText(elements.dataState, dataState);
  const period = freshness.simulation_period;
  setText(
    elements.dataDetail,
    `${period.start} 至 ${period.end} · 订单 ${freshness.orders.toLocaleString("zh-CN")} 条`,
  );
  setText(
    elements.checkData,
    `${dataState} · 最新订单 ${freshness.latest_order_date || "—"}`,
  );
}

async function loadStatus() {
  elements.refresh.disabled = true;
  elements.refresh.textContent = "刷新中…";
  elements.lastCheck.textContent = "检查中…";

  try {
    const health = await apiGet("/api/v1/health");
    renderHealth(health);

    const freshness = await apiGet("/api/v1/meta/data-freshness");
    renderFreshness(freshness);
  } catch (error) {
    showError(error);
  } finally {
    elements.refresh.disabled = false;
    elements.refresh.textContent = "刷新状态";
  }
}

elements.refresh.addEventListener("click", loadStatus);
loadStatus();
