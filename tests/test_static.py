from __future__ import annotations


def test_index_page_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "MIST TEA" in response.text
    assert "经营总览" in response.text


def test_regions_page_loads(client):
    response = client.get("/regions")
    assert response.status_code == 200
    assert "区域分析" in response.text


def test_static_assets_are_served(client):
    css = client.get("/assets/css/tokens.css")
    assert css.status_code == 200
    assert "text/css" in css.headers["content-type"]

    js = client.get("/assets/js/app.js")
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]


def test_export_report_returns_html(client):
    response = client.get("/api/v1/export?interactive=false")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "MIST TEA 经营分析报告" in response.text


def test_unknown_api_returns_standard_error(client):
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404

    body = response.json()
    assert body["error"]["code"] == "HTTP_ERROR"
    assert "message" in body["error"]
