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
def test_branches_stores_products_channels(api):
    assert len(api.get("/api/v1/branches").json()["data"]) == 11

    stores = api.get("/api/v1/stores").json()["data"]
    assert stores["total"] == 100
    assert len(stores["items"]) == 20

    detail = api.get("/api/v1/stores/1").json()["data"]
    assert detail["store_id"] == 1

    products = api.get("/api/v1/products").json()["data"]
    assert len(products) == 50

    channels = api.get("/api/v1/channels").json()["data"]
    assert len(channels) == 3


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_customers_marketing_finance_budgets(api):
    customers = api.get("/api/v1/customers").json()["data"]
    assert customers["active_members"] > 0
    assert 0 <= customers["repeat_rate"] <= 1

    marketing = api.get("/api/v1/marketing").json()["data"]
    assert len(marketing["campaigns"]) == 24
    assert 0 <= marketing["coupon_redemption"] <= 1

    finance = api.get("/api/v1/finance").json()["data"]
    assert finance["gross_margin"] > 0.5

    budgets = api.get("/api/v1/budgets").json()["data"]
    assert budgets["total"] > 0
    assert len(budgets["items"]) > 0


@pytest.mark.skipif(_status() != "SIMULATED", reason="P3 data not generated")
def test_store_filter_and_pagination(api):
    filtered = api.get("/api/v1/stores?ownership_type=FRANCHISE&page=1&page_size=100").json()["data"]
    assert filtered["total"] == 40
    assert all(s["ownership_type"] == "FRANCHISE" for s in filtered["items"])

    second = api.get("/api/v1/stores?page=2&page_size=50").json()["data"]
    assert second["page"] == 2
    assert second["page_size"] == 50
