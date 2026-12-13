import re

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e


def test_docs_app_runs_in_production_micropython_worker_mode(
    docs_app_page, docs_console_messages, assert_no_console_errors
):
    page = docs_app_page
    page.set_viewport_size({"width": 1280, "height": 900})

    expect(page.locator('script[type="mpy"][config]')).to_have_count(1)
    expect(page.locator('script#wc-manifest[type="application/json"]')).to_have_count(1)
    expect(page.locator('script[type="py"][config]')).to_have_count(0)

    docs_link = page.locator('a[href="/documents"], a[href="/documents/"]').first
    expect(docs_link).to_be_visible()
    docs_link.click()
    expect(page).to_have_url(re.compile(r"/documents/?$"))
    expect(page.locator(".docs-sidebar")).to_be_visible()

    toggle = page.locator("button.theme-toggle")
    expect(toggle).to_be_visible()
    toggle.click()
    page.wait_for_function("() => document.cookie.includes('webcompy-theme=')")
    cookie_after_toggle = page.evaluate("() => document.cookie")
    assert "webcompy-theme=" in cookie_after_toggle

    page.reload()
    page.wait_for_selector("#webcompy-loading", state="hidden", timeout=120_000)
    page.wait_for_selector("#webcompy-app:not([hidden])", timeout=120_000)
    expect(page.locator('script[type="mpy"][config]')).to_have_count(1)

    mismatch_warnings = [m.text for m in docs_console_messages if "hydration mismatch" in m.text.lower()]
    assert not mismatch_warnings, f"Unexpected hydration mismatch warnings: {mismatch_warnings}"

    search_btn = page.locator("button.docs-search-trigger, input[type='search']").first
    if search_btn.count() > 0 and search_btn.is_visible():
        search_btn.click()
        search_input = page.locator("input.docs-search-input, input[type='search']").first
        if search_input.count() > 0 and search_input.is_visible():
            search_input.fill("Hybrid Runtime")
            expect(page.locator("a[href*='/documents/advanced/hybrid-runtime']").first).to_be_visible()
            page.keyboard.press("Escape")

    hybrid_link = page.locator('.docs-sidebar a[href$="/documents/advanced/hybrid-runtime"]').first
    expect(hybrid_link).to_be_visible()
    hybrid_link.click()
    expect(page).to_have_url(re.compile(r"/documents/advanced/hybrid-runtime/?$"))

    copy_btn = page.locator("article.prose button.wc-code-copy").first
    expect(copy_btn).to_be_visible()
    copy_btn.click()

    toc_link = page.locator('.docs-toc a[href$="#next-steps"]').first
    expect(toc_link).to_be_visible()
    toc_link.click()
    expect(page).to_have_url(re.compile(r"#next-steps$"))
