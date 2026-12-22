import re

import pytest
from playwright.sync_api import expect

from e2e.docs.conftest import _wait_for_demo_iframe
from e2e.docs.test_demo_navigation import _contrast_ratio

pytestmark = pytest.mark.e2e

_WORKER_TIMEOUT = 60_000


def test_examples_web_workers_runs_live_pyodide_worker(page, docs_page_on, assert_no_console_errors):
    failed_requests: list[str] = []
    page.on("requestfailed", lambda req: failed_requests.append(req.url))

    docs_page_on("/documents/examples/web-workers")
    assert page.title() == "Web Worker Showcase - WebComPy Docs"
    expect(page.locator("article.prose h1")).to_have_text("Web Worker Showcase")
    expect(page.get_by_role("heading", name="Production CLI entrypoint wiring")).to_be_visible()
    manifest_raw = page.locator("#wc-manifest").text_content() or "{}"
    manifest = __import__("json").loads(manifest_raw)
    assert list(manifest.get("workers", {}).get("entries", {}).keys()) == [
        "__webcompy_executor__",
    ]
    expect(page.locator('meta[name="webcompy-workers"]')).to_have_count(0)
    expect(page.locator('script[src*="/_webcompy-worker/"]')).to_have_count(0)

    anchor_link = page.locator(
        'article.prose a[href="/documents/examples/web-workers#production-cli-entrypoint-wiring"]'
    )
    expect(anchor_link).to_be_visible()
    anchor_link.click()
    expect(page).to_have_url(re.compile(r"/documents/examples/web-workers#production-cli-entrypoint-wiring$"))

    frame = _wait_for_demo_iframe(page, "web_workers")

    primes_result = frame.locator(".primes-result")
    main_counter = frame.locator(".main-counter")
    stream_status = frame.locator(".stream-status")
    stream_log = frame.locator("ul.ww-log")
    binary_result = frame.locator(".binary-result")

    frame.get_by_role("button", name="Count primes").click()
    expect(primes_result).to_contain_text("count=5,133", timeout=_WORKER_TIMEOUT)
    expect(primes_result).to_contain_text("largest=49,999")

    frame.get_by_role("button", name="400,000").click()
    frame.get_by_role("button", name="Count primes").click()
    expect(primes_result).to_have_text(re.compile(r"(Counting primes up to 400,000|count=33,860)"))
    main_btn = frame.get_by_role("button", name="+1 on main thread")
    for _ in range(3):
        main_btn.click()
    expect(main_counter).to_have_text("Main-thread clicks: 3")
    expect(primes_result).to_contain_text("count=33,860", timeout=_WORKER_TIMEOUT)

    frame.get_by_role("button", name="Start stream").click()
    stream_log.locator("li").nth(1).wait_for(timeout=_WORKER_TIMEOUT)
    frame.get_by_role("button", name="Cancel stream").click()
    expect(stream_status).to_have_text(re.compile(r"Status: cancelled at \d+/12"))
    cancelled_count = stream_log.locator("li").count()
    assert cancelled_count < 12
    page.wait_for_timeout(500)
    assert stream_log.locator("li").count() == cancelled_count

    frame.get_by_role("button", name="Start stream").click()
    expect(stream_status).to_have_text("Status: completed (12/12)", timeout=_WORKER_TIMEOUT)
    expect(stream_log.locator("li")).to_have_count(12)

    frame.get_by_role("button", name="Transform bytes").click()
    expect(binary_result).to_contain_text("4096 bytes transformed", timeout=_WORKER_TIMEOUT)
    expect(binary_result).to_contain_text("checksum 63488")
    expect(binary_result).to_contain_text("round-trip verified")

    _assert_iframe_theme_contrast(page, frame, include_log=True)

    assert not [url for url in failed_requests if "/_demos/web_workers/" in url or "/_webcompy-" in url]
    expect(frame.get_by_text("Traceback")).to_have_count(0)


def _assert_iframe_theme_contrast(page, frame, *, include_log: bool = False, root: str = ".ww-demo") -> None:
    toggle = page.locator("button.theme-toggle")
    expect(toggle).to_be_visible()
    selector = f"{root} h1, {root} h2, {root} p, {root} button, {root} span"
    if include_log:
        selector += f", {root} li"
    for expected_scheme in ("light", "dark"):
        toggle.click()
        page.wait_for_function(
            f"() => (document.querySelector('style[data-webcompy-dynamic=\"0\"]')?.textContent || '').includes('color-scheme: {expected_scheme};')"
        )
        frame.wait_for_function(
            f"() => (document.querySelector('style[data-webcompy-dynamic=\"0\"]')?.textContent || '').includes('color-scheme: {expected_scheme};')"
        )
        samples = frame.evaluate(
            "(sel) => {"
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
            "    let curRgb = [255, 255, 255];"
            "    for (let i = layers.length - 1; i >= 0; i--) {"
            "      curRgb = composite(layers[i], curRgb);"
            "    }"
            "    return curRgb;"
            "  }"
            "  return [...document.querySelectorAll(sel)].map((el) => ({"
            "    tag: el.tagName,"
            "    text: (el.textContent || '').trim().slice(0, 40),"
            "    colorScheme: getComputedStyle(el).colorScheme,"
            "    fg: parseRgba(getComputedStyle(el).color).slice(0, 3),"
            "    bg: effectiveBg(el),"
            "  }));"
            "}",
            selector,
        )
        assert len(samples) > 0
        for sample in samples:
            assert expected_scheme in sample["colorScheme"], f"Iframe control missing {expected_scheme}: {sample}"
            ratio = _contrast_ratio(sample["fg"], sample["bg"])
            assert ratio >= 4.5, f"Low iframe contrast {ratio:.2f}:1 on {sample} (site={expected_scheme})"


def test_examples_web_workers_dark_os_inverted_contrast(page, docs_page_on, assert_no_console_errors):
    page.emulate_media(color_scheme="dark")
    docs_page_on("/documents/examples/web-workers")
    frame = _wait_for_demo_iframe(page, "web_workers")
    _assert_iframe_theme_contrast(page, frame)
