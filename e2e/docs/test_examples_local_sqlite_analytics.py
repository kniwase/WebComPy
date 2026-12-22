import json
import re
import sqlite3
from pathlib import Path

import pytest
from playwright.sync_api import expect

from e2e.docs.conftest import _wait_for_demo_iframe, _wait_for_pyscript_init
from e2e.docs.test_examples_web_workers import _assert_iframe_theme_contrast

pytestmark = pytest.mark.e2e

_WORKER_TIMEOUT = 120_000
_PAGE = "/documents/examples/local-sqlite-analytics"


def test_examples_local_sqlite_analytics_live_workflow(
    page,
    docs_page_on,
    assert_no_console_errors,
    tmp_path: Path,
) -> None:
    failed_requests: list[str] = []
    page.on("requestfailed", lambda req: failed_requests.append(req.url))

    docs_page_on(_PAGE)
    assert page.title() == "Local SQLite & Parallel Analytics - WebComPy Docs"
    expect(page.locator("article.prose h1")).to_have_text("Local SQLite & Parallel Analytics")
    expect(page.get_by_role("heading", name="Production CLI & WorkerBuildConfig wiring")).to_be_visible()
    expect(page.get_by_role("heading", name="Next steps")).to_be_visible()

    manifest = json.loads(page.locator("#wc-manifest").text_content() or "{}")
    assert list(manifest.get("workers", {}).get("entries", {}).keys()) == [
        "__webcompy_executor__",
    ]
    expect(page.locator('meta[name="webcompy-workers"]')).to_have_count(0)
    expect(page.locator('script[src*="/_webcompy-worker/"]')).to_have_count(0)

    frame = _wait_for_demo_iframe(page, "local_sqlite_analytics")
    expect(frame.locator(".lsa-count")).to_have_text("Rows shown: 0", timeout=_WORKER_TIMEOUT)

    # 1. Replace sync -> 4 rows
    frame.get_by_role("button", name="Sync Seed (Replace)").click()
    expect(frame.locator(".lsa-count")).to_have_text("Rows shown: 4", timeout=_WORKER_TIMEOUT)
    expect(frame.locator("ul.sales-list")).to_contain_text("Cloud Edge Pro")

    # 2. Watermark upsert delta batch -> updated row #2 ($84.00 -> $96.00), deleted #4, added #5 (still 4 rows)
    frame.get_by_role("button", name="Apply Delta Batch (Upsert)").click()
    expect(frame.locator("ul.sales-list")).to_contain_text("Worker Pool Add-on", timeout=_WORKER_TIMEOUT)
    expect(frame.locator("ul.sales-list")).to_contain_text("SQLite Sync Pack — $96.00", timeout=_WORKER_TIMEOUT)
    expect(frame.locator("ul.sales-list")).not_to_contain_text("Telemetry Kit")

    # 3. Create custom row & filter by region
    frame.locator("input.product-input").fill("Edge Gateway")
    frame.locator("input.amount-input").fill("120")
    frame.get_by_role("button", name="Add Row").click()
    expect(frame.locator(".lsa-count")).to_have_text("Rows shown: 5", timeout=_WORKER_TIMEOUT)
    expect(frame.locator("ul.sales-list")).to_contain_text("Edge Gateway")

    frame.locator("button.filter-apac").click()
    expect(frame.locator(".lsa-count")).to_have_text("Rows shown: 2", timeout=_WORKER_TIMEOUT)
    frame.locator("button.filter-all").click()
    expect(frame.locator(".lsa-count")).to_have_text("Rows shown: 5", timeout=_WORKER_TIMEOUT)

    # 4. WorkerPoolExecutor parallel P2P aggregation
    frame.get_by_role("button", name="Run Parallel Aggregation").click()
    expect(frame.locator(".lsa-agg-status")).to_contain_text(
        "Parallel P2P aggregation complete",
        timeout=_WORKER_TIMEOUT,
    )
    expect(frame.locator("ul.agg-list li")).to_have_count(3)
    expect(frame.locator("ul.agg-list")).to_contain_text("AMERICAS: 2 order(s), $245.00")

    # 5. Export .db -> mutate -> Import .db restores exact snapshot
    with page.expect_download(timeout=_WORKER_TIMEOUT) as download_info:
        frame.get_by_role("button", name="Export .db").click()
    exported_path = tmp_path / "sales-snapshot.db"
    download_info.value.save_as(str(exported_path))
    exported_bytes = exported_path.read_bytes()
    assert exported_bytes[:16] == b"SQLite format 3\x00"
    with sqlite3.connect(exported_path) as check_conn:
        count = check_conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
    assert count == 5

    # Reload page and verify IndexedDBPort persistence survived
    page.reload()
    _wait_for_pyscript_init(page, [])
    frame = _wait_for_demo_iframe(page, "local_sqlite_analytics")
    expect(frame.locator(".lsa-count")).to_have_text("Rows shown: 5", timeout=_WORKER_TIMEOUT)
    expect(frame.locator("ul.sales-list")).to_contain_text("Edge Gateway")

    # Add an extra row then import the earlier 5-row .db snapshot
    frame.locator("input.product-input").fill("Temporary Item")
    frame.get_by_role("button", name="Add Row").click()
    expect(frame.locator(".lsa-count")).to_have_text("Rows shown: 6", timeout=_WORKER_TIMEOUT)

    frame.locator("input.import-db-input").set_input_files(str(exported_path))
    expect(frame.locator(".lsa-status")).to_contain_text("Imported sales-snapshot.db", timeout=_WORKER_TIMEOUT)
    expect(frame.locator(".lsa-count")).to_have_text("Rows shown: 5", timeout=_WORKER_TIMEOUT)
    expect(frame.locator("ul.sales-list")).not_to_contain_text("Temporary Item")

    _assert_iframe_theme_contrast(page, frame, root=".lsa-demo")

    assert not [url for url in failed_requests if "/_demos/local_sqlite_analytics/" in url or "/_webcompy-" in url]
    expect(frame.get_by_text("Traceback")).to_have_count(0)
    expect(frame.get_by_text(re.compile(r"^error:"))).to_have_count(0)


def test_examples_local_sqlite_analytics_dark_os_inverted_contrast(
    page,
    docs_page_on,
    assert_no_console_errors,
) -> None:
    page.emulate_media(color_scheme="dark")
    docs_page_on(_PAGE)
    frame = _wait_for_demo_iframe(page, "local_sqlite_analytics")
    _assert_iframe_theme_contrast(page, frame, root=".lsa-demo")
