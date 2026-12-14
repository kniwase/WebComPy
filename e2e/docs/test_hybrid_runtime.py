import re

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e


def test_hybrid_runtime_page_renders_inside_layout(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/advanced/hybrid-runtime")
    assert page.title() == "Hybrid Runtime Mode - WebComPy Docs"
    expect(page.locator(".docs-sidebar")).to_be_visible()
    expect(page.get_by_role("heading", name="Hybrid Runtime Mode", level=1)).to_be_visible()
    for heading in (
        "Opt-in configuration and CLI overrides",
        "Two-Phase Boot and lossless Event Replay",
        "Security Gatekeeper, strict-CSP, and static hosting",
        "Hybrid-compatible coding patterns",
        "Testing hybrid applications",
        "Next steps",
    ):
        expect(page.get_by_role("heading", name=heading, level=2)).to_be_visible()

    active_link = page.locator('.docs-sidebar a[aria-current="page"]')
    expect(active_link).to_have_count(1)
    expect(active_link).to_have_text("Hybrid Runtime Mode")
    expect(active_link).to_have_attribute("href", re.compile(r"/documents/advanced/hybrid-runtime/?$"))


def test_hybrid_runtime_page_toc_and_pager(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/advanced/hybrid-runtime")
    page.set_viewport_size({"width": 1280, "height": 900})
    expect(page.locator(".docs-toc")).to_be_visible()
    expect(page.locator('.docs-toc a[href$="#two-phase-boot-and-lossless-event-replay"]')).to_be_visible()
    expect(page.locator(".docs-pager-prev a")).to_have_text("Web Workers")
    expect(page.locator(".docs-pager-next a")).to_have_text("Dependency Injection Deep Dive")

    showcase_link = page.locator('article.prose a[href$="/documents/examples/hybrid-runtime"]').first
    expect(showcase_link).to_be_visible()
    showcase_link.click()
    expect(page).to_have_url(re.compile(r"/documents/examples/hybrid-runtime/?$"))
