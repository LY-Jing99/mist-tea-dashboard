from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e


def test_overview_loads_and_kpis_render(page: Page):
    console_errors: list[str] = []
    page.on(
        "console",
        lambda message: console_errors.append(message.text)
        if message.type == "error"
        else None,
    )

    page.goto("/")
    expect(page).to_have_title(re.compile("MIST TEA"))
    expect(page.locator("#kpi-net")).not_to_have_text("—", timeout=10000)
    expect(page.locator("#kpi-orders")).not_to_have_text("—")
    expect(page.locator("#kpi-aov")).not_to_have_text("—")
    expect(page.locator("nav")).to_be_visible()

    assert console_errors == []


def test_filter_and_refresh(page: Page):
    page.goto("/")
    expect(page.locator("#kpi-net")).not_to_have_text("—", timeout=10000)

    page.locator("#start-date").fill("2026-01-01")
    page.locator("#end-date").fill("2026-01-31")
    page.locator("#refresh").click()
    expect(page.locator("#error-banner")).to_be_hidden(timeout=10000)
    expect(page.locator("#kpi-net")).not_to_have_text("—")


def test_mobile_layout_has_no_horizontal_overflow(page: Page):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto("/")
    expect(page.locator("#kpi-net")).not_to_have_text("—", timeout=10000)

    overflow = page.evaluate(
        "() => document.documentElement.scrollWidth - window.innerWidth"
    )
    assert overflow <= 1


def test_regions_page_loads(page: Page):
    page.goto("/regions")
    expect(page).to_have_title(re.compile("MIST TEA"))
    expect(page.locator("#kpi-regions")).to_have_text("5", timeout=10000)
    expect(page.locator("#region-table tbody tr")).to_have_count(5)


@pytest.mark.parametrize(
    "path,title",
    [
        ("/stores", "门店分析"),
        ("/products", "商品分析"),
        ("/channels", "渠道分析"),
        ("/members", "会员与营销"),
        ("/finance", "财务分析"),
        ("/supply", "供应链"),
    ],
)
def test_analysis_pages_load(page: Page, path: str, title: str):
    page.goto(path)
    expect(page.locator("#page-title")).to_have_text(title, timeout=10000)
    expect(page.locator("#error-banner")).to_be_hidden()
    expect(page.locator("#page-body")).not_to_be_empty()
