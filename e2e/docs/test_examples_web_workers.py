import re

import pytest
from playwright.sync_api import expect

from e2e.docs.conftest import _wait_for_demo_iframe

pytestmark = pytest.mark.e2e

_WORKER_TIMEOUT = 60_000


def test_examples_web_workers_runs_live_pyodide_worker(page, docs_page_on, assert_no_console_errors):
    failed_requests: list[str] = []
    page.on("requestfailed", lambda req: failed_requests.append(req.url))

    docs_page_on("/documents/examples/web-workers")
    assert page.title() == "Web Worker Showcase - WebComPy Docs"
    expect(page.locator("article.prose h1")).to_have_text("Web Worker Showcase")
    expect(page.get_by_role("heading", name="Production CLI entrypoint wiring")).to_be_visible()
    expect(page.locator('meta[name="webcompy-workers"]')).to_have_count(0)

    frame = _wait_for_demo_iframe(page, "web_workers")

    frame.get_by_test_id("run-primes").click()
    expect(frame.get_by_test_id("primes-result")).to_contain_text("count=5,133", timeout=_WORKER_TIMEOUT)
    expect(frame.get_by_test_id("primes-result")).to_contain_text("largest=49,999")

    frame.get_by_role("button", name="400,000").click()
    frame.get_by_test_id("run-primes").click()
    expect(frame.get_by_test_id("primes-result")).to_contain_text("Counting primes up to 400,000")
    for _ in range(3):
        frame.get_by_test_id("main-counter-btn").click()
    expect(frame.get_by_test_id("main-counter")).to_have_text("Main-thread clicks: 3")
    expect(frame.get_by_test_id("primes-result")).to_contain_text("count=33,860", timeout=_WORKER_TIMEOUT)

    frame.get_by_test_id("start-stream").click()
    expect(frame.get_by_test_id("stream-log").locator("li")).to_have_count(2, timeout=_WORKER_TIMEOUT)
    frame.get_by_test_id("cancel-stream").click()
    expect(frame.get_by_test_id("stream-status")).to_have_text(re.compile(r"Status: cancelled at \d+/12"))
    cancelled_count = frame.get_by_test_id("stream-log").locator("li").count()
    assert cancelled_count < 12
    page.wait_for_timeout(500)
    assert frame.get_by_test_id("stream-log").locator("li").count() == cancelled_count

    frame.get_by_test_id("start-stream").click()
    expect(frame.get_by_test_id("stream-status")).to_have_text("Status: completed (12/12)", timeout=_WORKER_TIMEOUT)
    expect(frame.get_by_test_id("stream-log").locator("li")).to_have_count(12)

    frame.get_by_test_id("run-binary").click()
    binary_result = frame.get_by_test_id("binary-result")
    expect(binary_result).to_contain_text("4096 bytes transformed", timeout=_WORKER_TIMEOUT)
    expect(binary_result).to_contain_text("checksum 63488")
    expect(binary_result).to_contain_text("round-trip verified")

    assert not [url for url in failed_requests if "/_demos/web_workers/" in url or "/_webcompy-" in url]
    expect(frame.get_by_text("Traceback")).to_have_count(0)
