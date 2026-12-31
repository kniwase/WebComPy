import itertools
import re

import pytest
from playwright.sync_api import expect

from e2e.docs.conftest import _wait_for_pyscript_init


@pytest.mark.e2e
def test_documents_index_shows_section_cards(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents")
    expect(page.get_by_role("heading", name="Documentation")).to_be_visible()
    expect(page.get_by_role("heading", name="Getting Started")).to_be_visible()
    expect(page.get_by_text("Operators' cheat sheet")).to_be_visible()
    expect(page.get_by_role("link", name="Open Installation")).to_be_visible()
    expect(page.get_by_role("link", name="Open Signals and Streams")).to_be_visible()
    expect(page.get_by_role("link", name="Open CLI Reference")).to_be_visible()
    expect(page.get_by_role("link", name="Open Hello World")).to_be_visible()
    expect(page.get_by_role("link", name="Open From Jinja2 + FastAPI")).to_be_visible()
    expect(page.get_by_role("link", name="Open App & Components")).to_be_visible()


@pytest.mark.e2e
def test_documents_page_content(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents")
    expect(page.get_by_role("heading", name="Getting Started")).to_be_visible()
    expect(page.get_by_role("heading", name="Guides")).to_be_visible()
    expect(page.get_by_role("heading", name="Basic Usage")).to_be_visible()
    expect(page.get_by_role("heading", name="UI Components")).to_be_visible()
    expect(page.get_by_role("heading", name="Advanced Usage")).to_be_visible()
    expect(page.get_by_role("heading", name="Server & Tooling")).to_be_visible()
    expect(page.get_by_role("heading", name="Examples")).to_be_visible()
    expect(page.get_by_role("heading", name="Migration")).to_be_visible()
    expect(page.get_by_role("heading", name="API Reference")).to_be_visible()


@pytest.mark.e2e
def test_documents_page_title(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents")
    assert page.title() == "Documents - WebComPy Docs"


@pytest.mark.e2e
def test_documents_reload_no_error(docs_page_on, docs_console_messages, assert_no_console_errors):
    page = docs_page_on("/documents")
    page.reload()
    _wait_for_pyscript_init(page, docs_console_messages)


def _contrast_from_rgb_lists(fg: list[float], bg: list[float]) -> float:
    def _lin(channel: float) -> float:
        c = channel / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    l1 = 0.2126 * _lin(fg[0]) + 0.7152 * _lin(fg[1]) + 0.0722 * _lin(fg[2])
    l2 = 0.2126 * _lin(bg[0]) + 0.7152 * _lin(bg[1]) + 0.0722 * _lin(bg[2])
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


@pytest.mark.e2e
def test_disclosure_page_no_overflow_or_toc_overlap_across_viewports(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/ui/disclosure")
    assert page.locator(".prose .prose-table-wrapper").count() > 0

    for width, height in [(390, 844), (1024, 900), (1100, 900), (1280, 900), (1440, 900)]:
        page.set_viewport_size({"width": width, "height": height})
        metrics = page.evaluate(
            "() => {"
            "  const docEl = document.documentElement;"
            "  const prose = document.querySelector('.prose');"
            "  const toc = document.querySelector('.docs-toc');"
            "  const tocStyle = toc ? getComputedStyle(toc) : null;"
            "  const tocVisible = Boolean(toc && tocStyle && tocStyle.display !== 'none');"
            "  const proseRect = prose ? prose.getBoundingClientRect() : null;"
            "  const tocRect = tocVisible ? toc.getBoundingClientRect() : null;"
            "  const wrappers = [...document.querySelectorAll('.prose-table-wrapper')];"
            "  const maxWrapperRight = wrappers.reduce((m, w) => Math.max(m, w.getBoundingClientRect().right), 0);"
            "  return {"
            "    scrollWidth: docEl.scrollWidth,"
            "    clientWidth: docEl.clientWidth,"
            "    tocVisible,"
            "    proseRight: proseRect ? proseRect.right : 0,"
            "    tocLeft: tocRect ? tocRect.left : Infinity,"
            "    maxWrapperRight,"
            "  };"
            "}"
        )
        assert metrics["scrollWidth"] <= metrics["clientWidth"], (
            f"Viewport {width}px overflowed: scrollWidth={metrics['scrollWidth']} > clientWidth={metrics['clientWidth']}"
        )
        if metrics["tocVisible"]:
            assert metrics["proseRight"] <= metrics["tocLeft"] + 1, (
                f"Viewport {width}px prose collided with TOC: proseRight={metrics['proseRight']} > tocLeft={metrics['tocLeft']}"
            )
            assert metrics["maxWrapperRight"] <= metrics["tocLeft"] + 1, (
                f"Viewport {width}px table wrapper collided with TOC: {metrics['maxWrapperRight']} > {metrics['tocLeft']}"
            )


@pytest.mark.e2e
@pytest.mark.parametrize("os_scheme", ["light", "dark"])
def test_theme_form_control_contrast_under_os_and_site_combinations(
    page, docs_page_on, os_scheme, assert_no_console_errors
):
    page.emulate_media(color_scheme=os_scheme)
    docs_page_on("/documents/ui/disclosure")

    toggle = page.locator("button.theme-toggle")
    expect(toggle).to_be_visible()

    for expected_scheme in ("light", "dark"):
        toggle.click()
        page.wait_for_function(
            f"() => (document.querySelector('style[data-webcompy-dynamic=\"0\"]')?.textContent || '').includes('color-scheme: {expected_scheme};')"
        )
        page.evaluate(
            "() => Promise.all("
            "document.getAnimations()"
            ".filter((a) => a.effect && a.effect.getComputedTiming().iterations !== Infinity)"
            ".map((a) => a.finished)"
            ")"
        )
        root_scheme = page.evaluate("() => getComputedStyle(document.documentElement).colorScheme")
        assert expected_scheme in root_scheme

        samples = page.evaluate(
            "() => {"
            "  function parseRgba(str) {"
            "    const m = str.match(/rgba?\\(([^)]+)\\)/);"
            "    if (!m) return [0, 0, 0, 0];"
            "    const parts = m[1].split(',').map((s) => parseFloat(s.trim()));"
            "    return [parts[0], parts[1], parts[2], parts.length > 3 ? parts[3] : 1];"
            "  }"
            "  function composite(fg, bg) {"
            "    const a = fg[3];"
            "    return [fg[0]*a + bg[0]*(1-a), fg[1]*a + bg[1]*(1-a), fg[2]*a + bg[2]*(1-a)];"
            "  }"
            "  function effectiveBg(el) {"
            "    const layers = [];"
            "    let cur = el;"
            "    while (cur) {"
            "      const bg = parseRgba(getComputedStyle(cur).backgroundColor);"
            "      if (bg[3] > 0) layers.push(bg);"
            "      cur = cur.parentElement;"
            "    }"
            "    let base = document.documentElement ? parseRgba(getComputedStyle(document.documentElement).backgroundColor) : [255,255,255,1];"
            "    if (base[3] === 0) base = [255, 255, 255, 1];"
            "    let curRgb = base.slice(0, 3);"
            "    for (let i = layers.length - 1; i >= 0; i--) {"
            "      curRgb = composite(layers[i], curRgb);"
            "    }"
            "    return curRgb;"
            "  }"
            "  const controls = [...document.querySelectorAll('button, input:not([type=\"hidden\"])')];"
            "  return controls"
            "    .filter((el) => el.offsetParent !== null && getComputedStyle(el).visibility !== 'hidden')"
            "    .map((el) => ({"
            "      tag: el.tagName,"
            "      cls: el.className,"
            "      colorScheme: getComputedStyle(el).colorScheme,"
            "      fg: parseRgba(getComputedStyle(el).color).slice(0, 3),"
            "      bg: effectiveBg(el),"
            "    }));"
            "}"
        )
        assert len(samples) > 0
        for sample in samples:
            assert expected_scheme in sample["colorScheme"], f"Control {sample} missing {expected_scheme}"
            ratio = _contrast_from_rgb_lists(sample["fg"], sample["bg"])
            assert ratio >= 4.5, (
                f"Low contrast {ratio:.2f}:1 on {sample['tag']}.{sample['cls']} (os={os_scheme}, site={expected_scheme})"
            )


@pytest.mark.e2e
def test_theme_cookie_reload_has_zero_hydration_mismatches(
    docs_page_on, docs_console_messages, assert_no_console_errors
):
    page = docs_page_on("/documents")
    toggle = page.locator("button.theme-toggle")
    expect(toggle).to_be_visible()

    toggle.click()
    toggle.click()
    page.wait_for_function(
        "() => (document.querySelector('style[data-webcompy-dynamic=\"0\"]')?.textContent || '').includes('color-scheme: dark;')"
    )

    page.reload()
    _wait_for_pyscript_init(page, docs_console_messages)

    page.wait_for_function(
        "() => (document.querySelector('style[data-webcompy-dynamic=\"0\"]')?.textContent || '').includes('color-scheme: dark;')"
    )
    expect(toggle).to_have_attribute("aria-label", "Theme: Dark (click to switch to system)")
    assert toggle.get_attribute("role") is None
    assert toggle.get_attribute("aria-checked") is None
    assert toggle.locator("svg").count() == 1
    assert [m for m in docs_console_messages if "Hydration mismatches detected" in m.text] == []
    assert page.locator(".py-error").count() == 0


@pytest.mark.e2e
def test_unknown_route_404_has_zero_hydration_mismatches(docs_page_on, docs_console_messages, assert_no_console_errors):
    page = docs_page_on("/this-page-does-not-exist-404")
    expect(page.get_by_role("heading", name="404 - Not Found")).to_be_visible()
    expect(page.locator(".not-found-path")).to_contain_text("this-page-does-not-exist-404")
    assert [m for m in docs_console_messages if "Hydration mismatches detected" in m.text] == []
    assert page.locator(".py-error").count() == 0


@pytest.mark.e2e
def test_ui_primitives_headless_spinner_visible_and_contrasting(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/ui/primitives")
    spinner = page.locator(".docs-headless-spinner-demo[data-state='loading']")
    expect(spinner).to_be_visible()
    toggle = page.locator("button.theme-toggle")
    for expected_scheme in ("light", "dark"):
        toggle.click()
        page.wait_for_function(
            f"() => (document.querySelector('style[data-webcompy-dynamic=\"0\"]')?.textContent || '').includes('color-scheme: {expected_scheme};')"
        )
        metrics = spinner.evaluate(
            "el => {"
            "  const rect = el.getBoundingClientRect();"
            "  const style = getComputedStyle(el);"
            "  return { width: rect.width, height: rect.height, borderTopColor: style.borderTopColor, borderLeftColor: style.borderLeftColor };"
            "}"
        )
        assert metrics["width"] > 0 and metrics["height"] > 0, f"HeadlessSpinner collapsed: {metrics}"
        assert metrics["borderTopColor"] != "rgba(0, 0, 0, 0)"
        assert metrics["borderLeftColor"] != "rgba(0, 0, 0, 0)"


@pytest.mark.e2e
def test_codeblock_copy_and_heading_anchors(docs_page_on, context, assert_no_console_errors):
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    page = docs_page_on("/documents/basic/components")

    copy_btn = page.locator(".code-block-container .code-block-copy").first
    expect(copy_btn).to_be_visible()
    expect(copy_btn).to_have_text("Copy")
    copy_btn.click()
    expect(copy_btn).to_have_text("Copied")
    expect(copy_btn).to_have_attribute("data-copied", "true")

    toc_texts = page.locator(".docs-toc a").all_inner_texts()
    assert len(toc_texts) > 0
    assert all(not text.strip().endswith("#") for text in toc_texts)

    anchor = page.locator("article.prose h2 a.heading-anchor").first
    expect(anchor).to_be_attached()
    href = anchor.get_attribute("href")
    assert href is not None and "/documents/basic/components" in href and "#" in href
    page.locator("article.prose h2").first.hover()
    anchor.click()
    expect(page).to_have_url(re.compile(r"/documents/basic/components"))


@pytest.mark.e2e
def test_long_docs_sidebar_and_toc_scroll_bounded(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/api/server-and-cli")
    page.set_viewport_size({"width": 1280, "height": 720})
    metrics = page.evaluate(
        "() => {"
        "  const sidebar = document.querySelector('.docs-sidebar');"
        "  const toc = document.querySelector('.docs-toc');"
        "  return {"
        "    sb: sidebar ? { h: sidebar.getBoundingClientRect().height, oy: getComputedStyle(sidebar).overflowY, sh: sidebar.scrollHeight, ch: sidebar.clientHeight } : null,"
        "    toc: toc ? { h: toc.getBoundingClientRect().height, oy: getComputedStyle(toc).overflowY, sh: toc.scrollHeight, ch: toc.clientHeight } : null,"
        "    navLabels: [...document.querySelectorAll('nav')].map(n => n.getAttribute('aria-label')),"
        "  };"
        "}"
    )
    assert metrics["sb"] is not None and metrics["toc"] is not None
    assert metrics["sb"]["h"] <= 720
    assert metrics["sb"]["oy"] == "auto"
    assert metrics["sb"]["sh"] > metrics["sb"]["ch"]
    assert metrics["toc"]["h"] <= 720
    assert metrics["toc"]["oy"] == "auto"
    assert metrics["toc"]["sh"] > metrics["toc"]["ch"]
    assert set(metrics["navLabels"]) >= {
        "Primary navigation",
        "Documentation navigation",
        "Table of contents",
        "Page navigation",
    }


@pytest.mark.e2e
def test_docs_search_filters_and_navigates(docs_app_page, assert_no_console_errors):
    docs_app_page.keyboard.press("/")
    search_input = docs_app_page.locator("#docs-search-input")
    expect(search_input).to_be_visible()
    expect(search_input).to_be_focused()
    docs_app_page.keyboard.type("modal")
    modal_link = docs_app_page.locator(".docs-search-result-link").filter(has_text="Overlay Components").first
    expect(modal_link).to_be_visible()
    layout = docs_app_page.evaluate(
        "() => {"
        "  const panel = document.querySelector('.docs-search-panel');"
        "  const results = document.querySelector('.docs-search-results');"
        "  const item = document.querySelector('.docs-search-result');"
        "  const meta = item ? item.querySelector('.docs-search-result-meta') : null;"
        "  if (!panel || !results || !item || !meta) return null;"
        "  const pr = panel.getBoundingClientRect();"
        "  const ir = item.getBoundingClientRect();"
        "  const mr = meta.getBoundingClientRect();"
        "  return {"
        "    scrollW: results.scrollWidth,"
        "    clientW: results.clientWidth,"
        "    panelRight: pr.right,"
        "    itemRight: ir.right,"
        "    metaRight: mr.right,"
        "    metaW: mr.width,"
        "  };"
        "}"
    )
    assert layout is not None
    assert layout["scrollW"] <= layout["clientW"] + 1
    assert layout["itemRight"] <= layout["panelRight"] + 1
    assert layout["metaRight"] <= layout["panelRight"] + 1
    assert layout["metaW"] > 0
    modal_link.click()
    expect(search_input).not_to_be_visible()
    expect(docs_app_page).to_have_url(re.compile(r"/documents/ui/overlay"))
    assert docs_app_page.evaluate("() => document.querySelectorAll('script#wc-manifest').length") == 1

    docs_app_page.keyboard.press("/")
    expect(search_input).to_be_visible()
    expect(search_input).to_be_focused()
    expect(search_input).to_have_value("")
    docs_app_page.keyboard.type("router")
    router_link = docs_app_page.locator(".docs-search-result-link").filter(has_text="Routing").first
    expect(router_link).to_be_visible()
    close_btn = docs_app_page.locator(".docs-search-close")
    expect(close_btn.locator("svg")).to_be_visible()
    assert close_btn.inner_text().strip() == ""
    close_btn.click()
    expect(search_input).not_to_be_visible()

    docs_app_page.keyboard.press("/")
    expect(search_input).to_be_visible()
    expect(search_input).to_be_focused()
    docs_app_page.keyboard.type("hydration")
    match_link = docs_app_page.locator(".docs-search-result-link").filter(has_text="Hydration & Data Transfer").first
    expect(match_link).to_be_visible()
    docs_app_page.keyboard.press("Enter")
    expect(search_input).not_to_be_visible()
    expect(docs_app_page).to_have_url(re.compile(r"/documents/advanced/hydration-and-transfer"))
    expect(docs_app_page.locator("article.prose h1")).to_have_text("Hydration & Data Transfer")
    assert docs_app_page.evaluate("() => document.querySelectorAll('script#wc-manifest').length") == 1
    assert docs_app_page.evaluate("() => document.querySelector('#webcompy-loading') === null")


@pytest.mark.e2e
def test_not_found_recovery_links_and_h1(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/this-page-does-not-exist-404")
    expect(page.get_by_role("heading", name="404 - Not Found", level=1)).to_be_visible()
    home_btn = page.get_by_role("link", name="Back to Home")
    docs_btn = page.get_by_role("link", name="Browse Documentation")
    expect(home_btn).to_be_visible()
    expect(docs_btn).to_be_visible()
    home_btn.click()
    expect(page.get_by_role("heading", name="Build Frontend in Python", level=1)).to_be_visible()


@pytest.mark.e2e
@pytest.mark.parametrize(
    ("route", "demo_selector"),
    [
        ("/documents/ui/primitives", ".spinner-showcase"),
        ("/documents/ui/overlay", ".overlay-demo"),
        ("/documents/ui/disclosure", ".disclosure-demo"),
    ],
)
def test_ui_docs_live_demos_before_next_steps_and_heading_hierarchy(
    docs_page_on, route, demo_selector, assert_no_console_errors
):
    page = docs_page_on(route)
    layout = page.evaluate(
        "sel => {"
        "  const demo = document.querySelector(sel);"
        "  const nextSteps = document.getElementById('next-steps');"
        "  const levels = [...document.querySelectorAll('main h1, main h2, main h3, main h4, main h5, main h6')]"
        "    .map(h => parseInt(h.tagName.slice(1), 10));"
        "  return {"
        "    demoTop: demo ? demo.getBoundingClientRect().top : null,"
        "    nextTop: nextSteps ? nextSteps.getBoundingClientRect().top : null,"
        "    levels,"
        "  };"
        "}",
        demo_selector,
    )
    assert layout["demoTop"] is not None and layout["nextTop"] is not None
    assert layout["demoTop"] < layout["nextTop"]
    assert layout["levels"][0] == 1
    for prev, nxt in itertools.pairwise(layout["levels"]):
        assert nxt <= prev + 1, f"Skipped heading level on {route}: {layout['levels']}"


@pytest.mark.e2e
def test_demo_display_uses_h2_heading(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/examples/hello-world")
    expect(page.locator("h2.demo-display-title")).to_have_text("Hello World")
    levels = page.evaluate(
        "() => [...document.querySelectorAll('article.prose h1, article.prose h2, article.prose h3')]"
        ".map(h => parseInt(h.tagName.slice(1), 10))"
    )
    for prev, nxt in itertools.pairwise(levels):
        assert nxt <= prev + 1, f"Skipped heading level on hello-world: {levels}"


@pytest.mark.e2e
def test_docs_navigation_has_zero_blank_frames(docs_page_on, docs_console_messages, assert_no_console_errors):
    page = docs_page_on("/documents/getting-started/what-is-webcompy")
    expect(page.locator("article.prose h1")).to_have_text("What is WebComPy")

    page.evaluate(
        "() => {"
        "  const container = document.querySelector('.docs-main');"
        "  window.__webcompyBlankObserved = false;"
        "  window.__webcompyHeadingTransitions = 0;"
        "  let prevHeading = container?.querySelector('article.prose h1')?.textContent?.trim() || '';"
        "  const observer = new MutationObserver(() => {"
        "    const h1 = container?.querySelector('article.prose h1');"
        "    const text = h1 ? (h1.textContent || '').trim() : '';"
        "    if (!text) {"
        "      window.__webcompyBlankObserved = true;"
        "    } else if (text !== prevHeading) {"
        "      prevHeading = text;"
        "      window.__webcompyHeadingTransitions += 1;"
        "    }"
        "  });"
        "  if (container) observer.observe(container, { childList: true, subtree: true });"
        "  window.__webcompyBlankObserver = observer;"
        "}"
    )

    sidebar = page.locator(".docs-sidebar")
    sidebar.get_by_role("link", name="Why WebComPy", exact=True).click()
    expect(page.locator("article.prose h1")).to_have_text("Why WebComPy")

    sidebar.get_by_role("link", name="Installation", exact=True).click()
    expect(page.locator("article.prose h1")).to_have_text("Installation")

    sidebar.get_by_role("link", name="Components", exact=True).click()
    expect(page.locator("article.prose h1")).to_have_text("Components")

    metrics = page.evaluate(
        "() => {"
        "  window.__webcompyBlankObserver?.disconnect();"
        "  return {"
        "    sawBlank: Boolean(window.__webcompyBlankObserved),"
        "    transitions: Number(window.__webcompyHeadingTransitions || 0),"
        "  };"
        "}"
    )
    assert metrics["sawBlank"] is False, "RouterView exposed a blank frame during async docs navigation"
    assert metrics["transitions"] >= 3
    assert [m for m in docs_console_messages if "Hydration mismatches detected" in m.text] == []
    assert page.locator(".py-error").count() == 0


@pytest.mark.e2e
@pytest.mark.parametrize(("os_scheme", "cookie_theme"), [("light", "dark"), ("dark", "light")])
def test_pre_paint_cookie_theme_applies_before_pyscript_loads(page, docs_server_url, os_scheme, cookie_theme):
    page.emulate_media(color_scheme=os_scheme)
    page.context.clear_cookies()
    page.context.add_cookies([{"name": "webcompy-theme", "value": cookie_theme, "url": docs_server_url}])
    page.route(
        "**/_webcompy-runtime/main*.js",
        lambda route: route.fulfill(status=200, content_type="application/javascript", body="/* blocked */"),
    )
    try:
        page.goto(f"{docs_server_url}/documents", wait_until="domcontentloaded")
        result = page.evaluate(
            "() => ({"
            "  colorScheme: getComputedStyle(document.documentElement).colorScheme,"
            "  styleText: document.querySelector('style[data-webcompy-dynamic=\"0\"]')?.textContent || '',"
            "})"
        )
    finally:
        page.unroute("**/_webcompy-runtime/main*.js")
        page.context.clear_cookies()

    assert cookie_theme in result["colorScheme"]
    assert f"color-scheme: {cookie_theme};" in result["styleText"]


@pytest.mark.e2e
def test_pre_paint_theme_no_revert_zero_mismatch_and_demo_iframe_sync(
    page, docs_page_on, docs_server_url, docs_console_messages, assert_no_console_errors
):
    from e2e.docs.conftest import _wait_for_demo_iframe

    page.emulate_media(color_scheme="light")
    page.context.clear_cookies()
    page.context.add_cookies([{"name": "webcompy-theme", "value": "dark", "url": docs_server_url}])
    page.add_init_script(
        "(() => {"
        "  window.__themeRevertObserved = false;"
        "  window.__themeDomReadyDark = false;"
        "  let seenDark = false;"
        "  const check = () => {"
        "    const el = document.querySelector('style[data-webcompy-dynamic=\"0\"]');"
        "    if (!el) return;"
        "    const txt = el.textContent || '';"
        "    const isDark = txt.includes('color-scheme: dark;') && !txt.includes('@media (prefers-color-scheme: dark)');"
        "    if (isDark) { seenDark = true; }"
        "    else if (seenDark) { window.__themeRevertObserved = true; }"
        "  };"
        "  const mo = new MutationObserver(check);"
        "  mo.observe(document, { childList: true, subtree: true, characterData: true });"
        "  document.addEventListener('DOMContentLoaded', () => {"
        "    check();"
        "    const el = document.querySelector('style[data-webcompy-dynamic=\"0\"]');"
        "    const txt = el ? (el.textContent || '') : '';"
        "    window.__themeDomReadyDark = txt.includes('color-scheme: dark;') && !txt.includes('@media (prefers-color-scheme: dark)');"
        "  });"
        "})();"
    )
    try:
        docs_page_on("/documents/examples/todo")
        frame = _wait_for_demo_iframe(page, "todo")
        toggle = page.locator("button.theme-toggle")
        expect(toggle).to_be_visible()
        expect(toggle).to_have_attribute("aria-label", "Theme: Dark (click to switch to system)")

        metrics = page.evaluate(
            "() => ({"
            "  reverted: Boolean(window.__themeRevertObserved),"
            "  domReadyDark: Boolean(window.__themeDomReadyDark),"
            "})"
        )
        assert metrics["domReadyDark"] is True
        assert metrics["reverted"] is False

        frame_style = frame.evaluate(
            "() => document.querySelector('style[data-webcompy-dynamic=\"0\"]')?.textContent || ''"
        )
        assert "color-scheme: dark;" in frame_style
        assert [m for m in docs_console_messages if "Hydration mismatches detected" in m.text] == []
    finally:
        page.context.clear_cookies()


@pytest.mark.e2e
def test_first_page_pager_navigation_preserves_both_prev_and_next_links(
    docs_page_on, docs_console_messages, assert_no_console_errors
):
    page = docs_page_on("/documents/getting-started/what-is-webcompy")
    assert page.locator(".docs-pager-prev").count() == 0
    next_link = page.locator(".docs-pager-next a")
    expect(next_link).to_have_text("Why WebComPy")

    next_link.click()
    expect(page).to_have_url(re.compile(r"/documents/getting-started/why-webcompy"))
    expect(page.locator("article.prose h1")).to_have_text("Why WebComPy")
    expect(page.locator(".docs-pager-prev a")).to_have_text("What is WebComPy")
    expect(page.locator(".docs-pager-next a")).to_have_text("Installation")
    assert [m for m in docs_console_messages if "Hydration mismatches detected" in m.text] == []
    assert page.locator(".py-error").count() == 0


@pytest.mark.e2e
def test_overlay_page_hydrates_without_mismatches_or_leftover_teleport_blocks(
    docs_page_on, docs_console_messages, assert_no_console_errors
):
    page = docs_page_on("/documents/ui/overlay")
    expect(page.locator(".overlay-demo")).to_be_visible()
    assert [m for m in docs_console_messages if "Hydration mismatches detected" in m.text] == []
    assert page.locator(".py-error").count() == 0

    leftover_blocks = page.evaluate(
        "() => {"
        "  const found = [];"
        "  const walker = document.createTreeWalker(document, NodeFilter.SHOW_COMMENT);"
        "  let node;"
        "  while ((node = walker.nextNode())) {"
        "    const text = node.nodeValue || '';"
        "    if (text.includes('wc-teleport-block:') || text.includes('wc-teleport-block-end:')) {"
        "      found.push(text);"
        "    }"
        "  }"
        "  return found;"
        "}"
    )
    assert leftover_blocks == [], f"Leftover SSR teleport block markers: {leftover_blocks}"
    assert page.locator(".webcompy-headless-toast-host").count() == 1

    page.get_by_role("button", name="Open Modal").click()
    expect(page.get_by_text("Modal content")).to_be_visible()
    page.get_by_role("button", name="Close").click()
    expect(page.get_by_text("Modal content")).not_to_be_visible()

    page.get_by_role("button", name="Push Toast").click()
    expect(page.get_by_text("Saved successfully!")).to_be_visible()
