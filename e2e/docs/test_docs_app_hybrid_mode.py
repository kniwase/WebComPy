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

    get_started = page.get_by_role("link", name="Get Started")
    expect(get_started).to_be_visible()
    get_started.click()
    expect(page).to_have_url(re.compile(r"/documents/getting-started/what-is-webcompy/?$"))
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

    search_btn = page.get_by_role("button", name="Search documentation")
    expect(search_btn).to_be_visible()
    search_btn.click()
    search_dialog = page.get_by_role("dialog", name="Search documentation")
    expect(search_dialog).to_be_visible()
    search_input = search_dialog.locator("input[type='search'], input[placeholder*='Search']").first
    expect(search_input).to_be_visible()
    search_input.fill("Hybrid Runtime")
    search_result = search_dialog.locator("a[href*='/documents/advanced/hybrid-runtime']").first
    expect(search_result).to_be_visible()
    search_result.click()
    expect(page).to_have_url(re.compile(r"/documents/advanced/hybrid-runtime/?$"))

    copy_btn = page.locator("article.prose button[aria-label*='Copy'], article.prose button.wc-code-copy").first
    expect(copy_btn).to_be_visible()
    copy_btn.click()

    toc_link = page.locator('.docs-toc a[href$="#next-steps"]').first
    expect(toc_link).to_be_visible()
    toc_link.click()
    expect(page).to_have_url(re.compile(r"#next-steps$"))
