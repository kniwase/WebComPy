import re

import pytest
from playwright.sync_api import expect

from e2e.docs.conftest import _wait_for_demo_iframe
from e2e.docs.test_examples_web_workers import _assert_iframe_theme_contrast

pytestmark = pytest.mark.e2e

_WORKER_TIMEOUT = 120_000
_PAGE = "/documents/examples/worker-matplotlib"


def test_examples_worker_matplotlib_page_and_zero_micropip_main(page, docs_page_on, assert_no_console_errors):
    docs_page_on(_PAGE)
    assert page.title() == "Matplotlib in Worker - WebComPy Docs"
    expect(page.locator("article.prose h1")).to_have_text("Matplotlib in Worker")
    expect(page.get_by_role("heading", name="Production CLI wiring")).to_be_visible()
    expect(page.get_by_role("heading", name="Next steps")).to_be_visible()
    manifest_raw = page.locator("#wc-manifest").text_content() or "{}"
    manifest = __import__("json").loads(manifest_raw)
    assert list(manifest.get("workers", {}).get("entries", {}).keys()) == [
        "__webcompy_executor__",
    ]
    expect(page.locator('meta[name="webcompy-workers"]')).to_have_count(0)
    expect(page.locator('script[src*="/_webcompy-worker/"]')).to_have_count(0)

    frame = _wait_for_demo_iframe(page, "worker_matplotlib")
    expect(frame.locator(".wm-mount-micropip")).to_have_text("Main micropip at mount: False")
    expect(frame.locator(".wm-mount-heavy")).to_have_text("numpy/matplotlib loaded on main: False")
    expect(frame.locator("img")).to_have_count(0)


def test_examples_worker_matplotlib_renders_chart_in_worker(page, docs_page_on, assert_no_console_errors):
    failed_requests: list[str] = []
    page.on("requestfailed", lambda req: failed_requests.append(req.url))

    docs_page_on(_PAGE)
    frame = _wait_for_demo_iframe(page, "worker_matplotlib")

    frame.get_by_role("button", name="Render chart in Worker").click()
    main_btn = frame.get_by_role("button", name="+1 on main thread")
    for _ in range(3):
        main_btn.click()
    expect(frame.locator(".wm-main-counter")).to_have_text("Main-thread clicks: 3")

    chart = frame.locator("img.wm-chart")
    expect(chart).to_be_visible(timeout=_WORKER_TIMEOUT)
    assert (chart.get_attribute("src") or "").startswith("blob:")
    expect(frame.locator(".wm-status")).to_have_text("Chart rendered in the worker.")
    expect(frame.locator(".wm-metrics")).to_contain_text("PNG bytes")
    expect(frame.locator(".wm-metrics")).to_contain_text("NumPy")
    assert chart.evaluate("img => img.naturalWidth") > 0

    download_btn = frame.get_by_role("button", name="Download PNG")
    expect(download_btn).to_be_visible()
    with page.expect_download() as download_info:
        download_btn.click()
    assert download_info.value.suggested_filename.endswith(".png")

    expect(frame.locator(".wm-after-micropip")).to_have_text("Main micropip after worker RPC: False")
    expect(frame.locator(".wm-after-heavy")).to_have_text("numpy/matplotlib on main after worker RPC: False")
    expect(frame.locator(".wm-mount-micropip")).to_have_text("Main micropip at mount: False")

    first_src = chart.get_attribute("src")
    frame.get_by_role("button", name="Strong").click()
    frame.get_by_role("button", name="Render chart in Worker").click()
    expect(frame.locator(".wm-metrics")).to_contain_text("PNG bytes", timeout=_WORKER_TIMEOUT)
    page.wait_for_function(
        "(prev) => { const f = document.querySelector('iframe.demo-iframe'); "
        "const img = f && f.contentDocument.querySelector('img.wm-chart'); "
        "return img && img.src !== prev && img.src.startsWith('blob:'); }",
        arg=first_src,
        timeout=_WORKER_TIMEOUT,
    )

    assert not [url for url in failed_requests if "/_demos/worker_matplotlib/" in url or "/_webcompy-" in url]
    expect(frame.get_by_text("Traceback")).to_have_count(0)
    expect(frame.get_by_text(re.compile(r"^error:"))).to_have_count(0)


def test_examples_worker_matplotlib_theme_contrast(page, docs_page_on, assert_no_console_errors):
    docs_page_on(_PAGE)
    frame = _wait_for_demo_iframe(page, "worker_matplotlib")
    _assert_iframe_theme_contrast(page, frame, root=".wm-demo")


def test_examples_worker_matplotlib_dark_os_inverted_contrast(page, docs_page_on, assert_no_console_errors):
    page.emulate_media(color_scheme="dark")
    docs_page_on(_PAGE)
    frame = _wait_for_demo_iframe(page, "worker_matplotlib")
    _assert_iframe_theme_contrast(page, frame, root=".wm-demo")
