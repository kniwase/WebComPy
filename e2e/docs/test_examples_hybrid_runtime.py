import pytest
from playwright.sync_api import expect

from e2e.docs.conftest import _wait_for_demo_iframe

pytestmark = pytest.mark.e2e

_WORKER_TIMEOUT = 90_000


def test_examples_hybrid_runtime_boots_mpy_and_p2p_workers(page, docs_page_on, assert_no_console_errors):
    failed_requests: list[str] = []
    page.on("requestfailed", lambda req: failed_requests.append(req.url))

    docs_page_on("/documents/examples/hybrid-runtime")
    assert page.title() == "Hybrid Runtime Showcase - WebComPy Docs"
    expect(page.locator("article.prose h1")).to_have_text("Hybrid Runtime Showcase")

    frame = _wait_for_demo_iframe(page, "hybrid_runtime")
    expect(frame.locator('script[type="mpy"][config]')).to_have_count(1)
    expect(frame.locator('script#wc-manifest[type="application/json"]')).to_have_count(1)
    expect(frame.locator("#hybrid-runtime-mode")).to_contain_text("MicroPython", timeout=_WORKER_TIMEOUT)
    expect(frame.locator("#hybrid-runtime-flags")).to_contain_text("IS_WORKER=True")
    expect(frame.locator("#hybrid-runtime-flags")).to_contain_text("is_live_client()=True")

    frame.locator("#hybrid-run-pipeline-btn").click()
    frame.locator("#hybrid-ping-btn").click()
    expect(frame.locator("#hybrid-ping-btn")).to_have_text("UI Ping (1)")
    expect(frame.locator("#hybrid-pipeline-output")).to_contain_text("pi ≈ 3.", timeout=_WORKER_TIMEOUT)

    frame.locator("#hybrid-measure-btn").click()
    expect(frame.locator("#hybrid-rect-output")).to_contain_text("px (top=", timeout=30_000)

    frame.locator("#hybrid-inspector-toggle").click()
    expect(frame.locator("#hybrid-inspector-status")).to_contain_text("Notes length:")

    assert not [url for url in failed_requests if "/_demos/hybrid_runtime/" in url or "/_webcompy-" in url]
    expect(frame.get_by_text("Traceback")).to_have_count(0)
