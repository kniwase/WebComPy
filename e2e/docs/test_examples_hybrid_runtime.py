import pytest
from playwright.sync_api import expect

from e2e.docs.conftest import _wait_for_demo_iframe

pytestmark = pytest.mark.e2e

_WORKER_TIMEOUT = 90_000


def test_examples_hybrid_runtime_boots_mpy_and_p2p_workers(page, docs_page_on, assert_no_console_errors):
    failed_requests: list[str] = []
    external_requests: list[str] = []
    page.on("requestfailed", lambda req: failed_requests.append(req.url))
    page.on(
        "request",
        lambda req: (
            external_requests.append(req.url)
            if req.url.startswith(("http://", "https://"))
            and not req.url.startswith(("http://localhost:", "http://127.0.0.1:"))
            else None
        ),
    )

    docs_page_on("/documents/examples/hybrid-runtime")
    assert page.title() == "Hybrid Runtime Showcase - WebComPy Docs"
    expect(page.locator("article.prose h1")).to_have_text("Hybrid Runtime Showcase (Experimental)")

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
    assert not external_requests, f"Unexpected external CDN requests: {external_requests}"
    expect(frame.get_by_text("Traceback")).to_have_count(0)


def test_examples_hybrid_runtime_phase1_shell_and_rapid_ime_input(page, docs_page_on, assert_no_console_errors):
    def _delay_worker(route):
        resp = route.fetch()
        body = "import time\ntime.sleep(4.0)\n" + resp.text()
        route.fulfill(response=resp, body=body)

    page.route("**/_demos/hybrid_runtime/_wc_app_worker.py", _delay_worker)
    docs_page_on("/documents/examples/hybrid-runtime")

    iframe_el = page.wait_for_selector('iframe[src*="hybrid_runtime"]', timeout=30_000)
    assert iframe_el is not None
    frame = iframe_el.content_frame()
    assert frame is not None
    p1_toggle = frame.locator("#hybrid-p1-toggle")
    p1_panel = frame.locator("#hybrid-p1-panel")
    p1_replay = frame.locator("#hybrid-p1-replay")

    expect(p1_toggle).to_be_visible(timeout=30_000)
    expect(p1_panel).to_be_hidden()
    p1_toggle.click()
    expect(p1_panel).to_be_visible(timeout=10_000)
    p1_replay.click()

    # Transition to Phase 2 once delayed worker finishes booting
    expect(frame.locator("#hybrid-runtime-mode")).to_contain_text("MicroPython", timeout=_WORKER_TIMEOUT)

    # Rapid typing + synthetic IME composition on controlled #hybrid-notes-input
    notes_input = frame.locator("#hybrid-notes-input")
    expect(notes_input).to_be_visible(timeout=30_000)
    notes_input.fill("")
    notes_input.click()
    notes_input.press_sequentially("FastTyping12345", delay=15)
    page.wait_for_timeout(400)
    expect(notes_input).to_have_value("FastTyping12345")

    notes_input.evaluate(
        """(el) => {
            el.focus();
            el.dispatchEvent(new CompositionEvent('compositionstart', { bubbles: true, data: '' }));
            el.value = 'にほんご';
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new CompositionEvent('compositionupdate', { bubbles: true, data: 'にほんご' }));
            el.value = '日本語テスト';
            el.dispatchEvent(new CompositionEvent('compositionend', { bubbles: true, data: '日本語テスト' }));
            el.dispatchEvent(new Event('input', { bubbles: true }));
        }"""
    )
    page.wait_for_timeout(400)
    expect(notes_input).to_have_value("日本語テスト")
