import contextlib
import re

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e


def test_docs_app_runs_in_experimental_micropython_worker_mode(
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
        substatus = err_page.locator("#webcompy-loading [data-wc-substatus]")
        if substatus.count() > 0 and (substatus.text_content() or "").strip():
            assert substatus.get_attribute("aria-hidden") is None
    finally:
        ctx.close()


def test_docs_app_large_dom_server_and_cli_has_no_long_main_thread_freeze(browser, docs_server_url):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    try:
        page = ctx.new_page()
        failed_requests: list[tuple[int, str]] = []
        console_errors: list[str] = []
        page.on(
            "response",
            lambda res: failed_requests.append((res.status, res.url)) if res.status >= 400 else None,
        )
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )
        page.add_init_script(
            """(() => {
                window.__wcLongTasks = [];
                if (typeof PerformanceObserver !== 'undefined') {
                    try {
                        new PerformanceObserver((list) => {
                            for (const entry of list.getEntries()) {
                                window.__wcLongTasks.push({
                                    start: Math.round(entry.startTime),
                                    duration: Math.round(entry.duration),
                                });
                            }
                        }).observe({ type: 'longtask', buffered: true });
                    } catch (_e) {}
                }
            })();"""
        )
        base = docs_server_url.rstrip("/")
        page.goto(f"{base}/documents/api/server-and-cli/", wait_until="domcontentloaded", timeout=120_000)
        page.wait_for_selector("#webcompy-loading", state="hidden", timeout=120_000)
        page.wait_for_selector("#webcompy-app:not([hidden])", timeout=120_000)
        expect(page.locator("article.prose h1")).to_be_visible(timeout=15_000)

        metrics = page.evaluate(
            """() => {
                const tasks = window.__wcLongTasks || [];
                const maxLongTaskMs = tasks.reduce((m, t) => Math.max(m, t.duration), 0);
                const tbtMs = tasks.reduce((s, t) => s + Math.max(0, t.duration - 50), 0);
                return {
                    nodeCount: document.querySelectorAll('*').length,
                    longTaskCount: tasks.length,
                    maxLongTaskMs,
                    tbtMs,
                };
            }"""
        )
        assert metrics["nodeCount"] > 5000, f"Expected large DOM on server-and-cli page, got {metrics}"
        assert metrics["maxLongTaskMs"] < 1000, f"Main-thread Long Task regression on large DOM: {metrics}"
        assert not failed_requests, f"Unexpected HTTP error responses: {failed_requests}"
        assert not console_errors, f"Unexpected console errors: {console_errors}"
    finally:
        ctx.close()


def test_docs_app_i18n_scroll_reset_popstate_toc_and_codeblock_copy(browser, docs_server_url):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    with contextlib.suppress(Exception):
        ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    try:
        page = ctx.new_page()
        failed_requests: list[tuple[int, str]] = []
        console_errors: list[str] = []
        page.on(
            "response",
            lambda res: failed_requests.append((res.status, res.url)) if res.status >= 400 else None,
        )
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )

        base = docs_server_url.rstrip("/")
        page.goto(f"{base}/documents/advanced/i18n/", wait_until="domcontentloaded", timeout=120_000)
        page.wait_for_selector("#webcompy-loading", state="hidden", timeout=120_000)
        page.wait_for_selector("#webcompy-app:not([hidden])", timeout=120_000)
        expect(page.locator("article.prose h1")).to_contain_text("Internationalization")

        # 1. CodeBlock copy button updates UI feedback and reverts
        copy_btn = page.locator("article.prose button.code-block-copy").first
        expect(copy_btn).to_be_visible()
        copy_btn.click()
        expect(copy_btn).to_have_attribute("aria-label", "Copied to clipboard", timeout=10_000)
        expect(copy_btn).to_have_attribute("data-copied", "true", timeout=10_000)
        expect(copy_btn).to_have_text("Copied", timeout=10_000)
        expect(copy_btn).to_have_text("Copy", timeout=10_000)
        expect(copy_btn).to_have_attribute("data-copied", "false", timeout=10_000)

        # 2. TOC anchor links scroll accurately to target headings
        setup_toc = page.locator('.docs-toc a[href$="#setup"]').first
        expect(setup_toc).to_be_visible()
        setup_toc.click()
        expect(page).to_have_url(re.compile(r"#setup$"))
        page.wait_for_function("() => window.scrollY > 100", timeout=10_000)
        setup_top = page.evaluate("() => document.getElementById('setup').getBoundingClientRect().top")
        assert -20 <= setup_top <= 200, f"#setup heading not near viewport top: top={setup_top}"

        next_steps_toc = page.locator('.docs-toc a[href$="#next-steps"]').first
        expect(next_steps_toc).to_be_visible()
        next_steps_toc.click()
        expect(page).to_have_url(re.compile(r"#next-steps$"))
        page.wait_for_function("() => window.scrollY > 1000", timeout=10_000)
        next_steps_pos = page.evaluate(
            """() => {
                const top = document.getElementById('next-steps').getBoundingClientRect().top;
                const atBottom = Math.ceil(window.scrollY + window.innerHeight) >= document.documentElement.scrollHeight - 4;
                return { top, atBottom };
            }"""
        )
        assert 0 <= next_steps_pos["top"] < 900 and (next_steps_pos["top"] <= 200 or next_steps_pos["atBottom"]), (
            f"#next-steps heading not scrolled into view properly: {next_steps_pos}"
        )

        # 3. Scroll to bottom, click Next pager -> scrollY resets to 0; Back -> restores scroll
        page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
        page.wait_for_timeout(150)
        scroll_before = page.evaluate("() => Math.round(window.scrollY)")
        assert scroll_before > 1000, f"Expected tall i18n page scrollY > 1000, got {scroll_before}"

        next_link = page.locator(".docs-pager-next a").first
        expect(next_link).to_be_visible()
        next_link.click()
        expect(page).not_to_have_url(re.compile(r"/documents/advanced/i18n"))
        page.wait_for_function("() => Math.round(window.scrollY) === 0", timeout=10_000)

        page.go_back()
        expect(page).to_have_url(re.compile(r"/documents/advanced/i18n/?(?:#.*)?$"))
        expect(page.locator("article.prose h1")).to_contain_text("Internationalization", timeout=15_000)
        page.wait_for_function("() => window.scrollY > 1000", timeout=10_000)
        restored_y = page.evaluate("() => Math.round(window.scrollY)")
        assert abs(restored_y - scroll_before) < 400, (
            f"Expected popstate scroll restore near {scroll_before}, got {restored_y}"
        )

        assert not failed_requests, f"Unexpected HTTP error responses: {failed_requests}"
        assert not console_errors, f"Unexpected console errors: {console_errors}"
    finally:
        ctx.close()


def test_docs_app_direct_push_scroll_reset_from_pager_and_sidebar(browser, docs_server_url):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    try:
        page = ctx.new_page()
        failed_requests: list[tuple[int, str]] = []
        console_errors: list[str] = []
        page.on(
            "response",
            lambda res: failed_requests.append((res.status, res.url)) if res.status >= 400 else None,
        )
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )

        base = docs_server_url.rstrip("/")
        page.goto(f"{base}/documents/advanced/i18n/", wait_until="domcontentloaded", timeout=120_000)
        page.wait_for_selector("#webcompy-loading", state="hidden", timeout=120_000)
        page.wait_for_selector("#webcompy-app:not([hidden])", timeout=120_000)
        expect(page.locator("article.prose h1")).to_contain_text("Internationalization")

        # 1. Direct push from bottom pager link -> scrollY resets to 0 immediately upon swap
        page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
        page.wait_for_timeout(150)
        scroll_bottom = page.evaluate("() => Math.round(window.scrollY)")
        assert scroll_bottom > 1000

        page.locator(".docs-pager-next a").first.click()
        expect(page).to_have_url(re.compile(r"/documents/advanced/data-contracts-and-cache/?$"), timeout=15_000)
        expect(page.locator("article.prose h1")).to_contain_text("Data Contracts & SWR Cache", timeout=15_000)
        page.wait_for_function("() => Math.round(window.scrollY) === 0", timeout=5_000)

        # Back restores previous bottom scroll position
        page.go_back()
        expect(page).to_have_url(re.compile(r"/documents/advanced/i18n/?$"), timeout=15_000)
        expect(page.locator("article.prose h1")).to_contain_text("Internationalization", timeout=15_000)
        page.wait_for_function("() => window.scrollY > 1000", timeout=10_000)
        restored_y = page.evaluate("() => Math.round(window.scrollY)")
        assert abs(restored_y - scroll_bottom) < 400, f"Expected restore near {scroll_bottom}, got {restored_y}"

        # 2. Direct push from mid-page sidebar link -> scrollY resets to 0
        page.evaluate("() => window.scrollTo(0, 1500)")
        page.wait_for_timeout(150)
        assert page.evaluate("() => Math.round(window.scrollY)") == 1500

        sidebar_link = page.locator(
            '.docs-sidebar a[href="/documents/basic/routing/"], .docs-sidebar a[href="/documents/basic/routing"]'
        ).first
        expect(sidebar_link).to_be_visible()
        sidebar_link.click()
        expect(page).to_have_url(re.compile(r"/documents/basic/routing/?$"), timeout=15_000)
        expect(page.locator("article.prose h1")).to_contain_text("Routing", timeout=15_000)
        page.wait_for_function("() => Math.round(window.scrollY) === 0", timeout=5_000)

        assert not failed_requests, f"Unexpected HTTP error responses: {failed_requests}"
        assert not console_errors, f"Unexpected console errors: {console_errors}"
    finally:
        ctx.close()
