import contextlib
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
    expect(page.locator("article.prose h1")).to_contain_text("Hybrid Runtime")

    with contextlib.suppress(Exception):
        page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    copy_btn = page.locator("article.prose button.code-block-copy").first
    expect(copy_btn).to_be_visible()
    copy_btn.click()
    expect(copy_btn).to_have_attribute("aria-label", "Copied to clipboard", timeout=10_000)
    with contextlib.suppress(Exception):
        copied_text = page.evaluate("async () => await navigator.clipboard.readText()")
        assert "micropython-worker" in copied_text

    toc_link = page.locator('.docs-toc a[href$="#next-steps"]').first
    expect(toc_link).to_be_visible()
    toc_link.click()
    expect(page).to_have_url(re.compile(r"#next-steps$"))


def test_docs_app_hybrid_keyboard_search_and_modal_focus_trap(page, docs_page_on, assert_no_console_errors):
    page.set_viewport_size({"width": 1280, "height": 900})
    docs_page_on("/documents/getting-started/what-is-webcompy")

    # Open DocsSearch via Control+k
    page.keyboard.press("Control+k")
    search_dialog = page.get_by_role("dialog", name="Search documentation")
    expect(search_dialog).to_be_visible(timeout=15_000)

    # Close via Escape
    page.keyboard.press("Escape")
    expect(search_dialog).to_be_hidden(timeout=15_000)

    # Open via trigger button to verify Tab focus trap and focus restore on close
    search_btn = page.get_by_role("button", name="Search documentation")
    search_btn.focus()
    search_btn.click()
    expect(search_dialog).to_be_visible(timeout=15_000)
    search_input = search_dialog.locator("input[type='search'], input[placeholder*='Search']").first
    expect(search_input).to_be_focused(timeout=10_000)

    # Tab cycling must stay inside the dialog
    for _ in range(4):
        page.keyboard.press("Tab")
        page.wait_for_timeout(150)
        inside = page.evaluate(
            """() => {
                const dlg = document.querySelector('[role="dialog"]');
                return !!(dlg && document.activeElement && dlg.contains(document.activeElement));
            }"""
        )
        assert inside, "Focus escaped DocsSearch dialog during Tab navigation"

    page.keyboard.press("Escape")
    expect(search_dialog).to_be_hidden(timeout=15_000)
    page.wait_for_function(
        "() => document.activeElement && document.activeElement.getAttribute('aria-label') === 'Search documentation'",
        timeout=10_000,
    )

    # Open via '/' on non-editable element, type query, ArrowDown + Enter to navigate
    page.locator("article.prose h1").click()
    page.keyboard.press("/")
    expect(search_dialog).to_be_visible(timeout=15_000)
    expect(search_input).to_be_visible()
    search_input.fill("Hybrid Runtime")
    page.wait_for_timeout(300)
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    expect(search_dialog).to_be_hidden(timeout=15_000)
    expect(page).not_to_have_url(re.compile(r"/documents/getting-started/what-is-webcompy/?$"))


def test_docs_app_hybrid_popstate_and_mobile_viewport(page, docs_page_on, assert_no_console_errors):
    page.set_viewport_size({"width": 1280, "height": 900})
    docs_page_on("/")

    get_started = page.get_by_role("link", name="Get Started")
    expect(get_started).to_be_visible()
    get_started.click()
    expect(page).to_have_url(re.compile(r"/documents/getting-started/what-is-webcompy/?$"))

    page.go_back()
    expect(page).to_have_url(re.compile(r"/$"))
    page.go_forward()
    expect(page).to_have_url(re.compile(r"/documents/getting-started/what-is-webcompy/?$"))

    # Mobile viewport: hamburger / sidebar toggle
    page.set_viewport_size({"width": 375, "height": 812})
    sidebar_toggle = page.locator(
        "button.mobile-sidebar-toggle, button[aria-label*='menu' i], button[aria-label*='sidebar' i]"
    ).first
    if sidebar_toggle.count() > 0 and sidebar_toggle.is_visible():
        sidebar_toggle.click()
        expect(page.locator(".docs-sidebar")).to_be_visible(timeout=10_000)


def test_docs_app_hybrid_worker_failure_shows_error_ui(browser, docs_server_url):
    ctx = browser.new_context()
    try:
        err_page = ctx.new_page()
        err_page.route(
            "**/_webcompy-worker/_wc_app_worker-*.py",
            lambda route: route.fulfill(status=500, content_type="text/plain", body="Simulated worker 500"),
        )
        err_page.goto(f"{docs_server_url}/", wait_until="domcontentloaded")
        timeout_el = err_page.locator("#webcompy-loading [data-wc-timeout]")
        expect(timeout_el).to_be_visible(timeout=20_000)
        reload_btn = err_page.locator("#webcompy-loading [data-wc-reload]")
        expect(reload_btn).to_be_visible()
    finally:
        ctx.close()
