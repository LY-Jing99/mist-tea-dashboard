from __future__ import annotations


def test_health_returns_ok(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200

    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "MIST TEA"
    assert body["phase"] == "P3"
    assert body["database"]["integrity"] == "ok"
    assert body["database"]["schema_version"] == 2
    assert body["database"]["data_status"] == "NOT_GENERATED"
    assert body["database"]["foreign_keys"] is True
    assert body["database"]["table_count"] >= 17
    assert body["server_time"].endswith("+08:00")


def test_freshness_does_not_fake_orders(client):
    response = client.get("/api/v1/meta/data-freshness")
    assert response.status_code == 200

    body = response.json()
    assert body["data_status"] == "NOT_GENERATED"
    assert body["orders"] == 0
    assert body["latest_order_date"] is None
    assert body["tables_ready"] is True
    assert body["simulation_period"]["start"] == "2026-01-01"
    assert body["simulation_period"]["end"] == "2026-12-31"


def test_kpi_catalog_is_registered(client):
    response = client.get("/api/v1/meta/kpis")
    assert response.status_code == 200

    body = response.json()
    assert body["version"] == "1.0"
    assert len(body["items"]) > 20
    ids = {item["kpi_id"] for item in body["items"]}
    assert {"SALES_NET", "SALES_AOV", "FIN_GROSS_PROFIT", "MEM_REPEAT_RATE"} <= ids


def test_filters_expose_ownership_types_only(client):
    response = client.get("/api/v1/meta/filters")
    assert response.status_code == 200

    body = response.json()
    assert body["available"] is False
    assert [item["id"] for item in body["ownership_types"]] == [
        "DIRECT",
        "FRANCHISE",
    ]
    assert body["regions"] == []
