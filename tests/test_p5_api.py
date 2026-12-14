from __future__ import annotations

from pathlib import Path

import pytest
from app.core.config import get_settings
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "mist_tea.db"
pytestmark = pytest.mark.data


def _status() -> str:
    if not DB_PATH.exists():
        return "MISSING"
    import sqlite3

    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute("SELECT value FROM app_meta WHERE key = 'data_status'").fetchone()
        return str(row[0]) if row else "UNKNOWN"
    finally:
        conn.close()


@pytest.fixture()
def api(monkeypatch):
    monkeypatch.setenv("MIST_TEA_DB_PATH", str(DB_PATH))
    get_settings.cache_clear()
    from app.main import create_app

    app = create_app()
    with TestClient(app) as client:
        yield client
    get_settings.cache_clear()


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_overview_kpis_ok(api):
    response = api.get("/api/v1/overview/kpis")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["orders"] > 100_000
    assert data["net_sales_cents"] > 0
    assert data["aov"] > 20


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_overview_kpis_match_direct_sql(api):
    data = api.get("/api/v1/overview/kpis").json()["data"]
    import sqlite3

    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            "SELECT COALESCE(SUM(net_sales_cents),0), COUNT(*) FROM fact_orders "
            "WHERE status IN ('PAID','COMPLETED','PARTIAL_REFUND','REFUNDED')"
        ).fetchone()
    finally:
        conn.close()
    assert data["net_sales_cents"] == int(row[0])
    assert data["orders"] == int(row[1])


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_overview_trend_and_mix(api):
    trend = api.get("/api/v1/overview/trend").json()["data"]
    assert len(trend) == 12
    mix = api.get("/api/v1/overview/mix").json()["data"]
    assert len(mix["channels"]) == 3
    assert {m["ownership_type"] for m in mix["ownership"]} == {"DIRECT", "FRANCHISE"}


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_regions_list_and_detail(api):
    rows = api.get("/api/v1/regions").json()["data"]
    assert len(rows) == 5
    assert all(r["stores"] == 20 for r in rows)
    assert all(r["direct_stores"] == 12 and r["franchise_stores"] == 8 for r in rows)

    detail = api.get("/api/v1/regions/1").json()["data"]
    assert detail["region_id"] == 1
    assert detail["stores"] == 20

    missing = api.get("/api/v1/regions/999")
    assert missing.status_code == 404


def test_invalid_filters_return_422(client):
    response = client.get("/api/v1/overview/kpis?ownership_type=BAD")
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] in {"HTTP_ERROR", "VALIDATION_ERROR"}

    response = client.get("/api/v1/overview/kpis?start_date=2026-12-31&end_date=2026-01-01")
    assert response.status_code == 422


def test_empty_db_overview_returns_zero(client):
    response = client.get("/api/v1/overview/kpis")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["orders"] == 0
    assert data["net_sales_cents"] == 0
    assert data["aov"] is None
