import base64
import html
import json
import re
import zlib
from typing import Any

import pytest

_WEBCOMPY_DATA_RE = re.compile(r'<script type="application/json" id="__webcompy_data__">(.*?)</script>', re.DOTALL)


def _fetch_ssr_resources_and_bytes(page, url: str) -> tuple[dict[str, Any], int]:
    resp = page.request.get(url)
    assert resp.ok, f"GET {url} failed with status {resp.status}"
    body = resp.text()
    match = _WEBCOMPY_DATA_RE.search(body)
    assert match is not None, f"__webcompy_data__ script tag missing in {url}"
    data = json.loads(html.unescape(match.group(1)))
    if data.get("__webcompy_compressed__") and isinstance(data.get("data"), str):
        data = json.loads(zlib.decompress(base64.b64decode(data["data"])).decode("utf-8"))
    resources = data.get("resources")
    return (resources if isinstance(resources, dict) else {}), len(body.encode("utf-8"))


@pytest.mark.e2e
def test_documents_page_serves_sidebar_scoped_style(docs_server_url, page):
    page.goto(f"{docs_server_url}documents/getting-started/installation")
    assert page.evaluate(
        "() => Array.from(document.querySelectorAll('style[data-webcompy-cid]'))"
        ".some(s => s.textContent.includes('.docs-sidebar-links'))"
    ), "the sidebar scoped style must be present in the served document, independent of PyScript boot"


@pytest.mark.e2e
def test_static_home_excludes_docs_markdown_bundle(docs_server_url, page, serving_mode):
    if serving_mode != "static":
        pytest.skip("static SSG payload reduction applies to static serving mode")

    resources, html_bytes = _fetch_ssr_resources_and_bytes(page, docs_server_url)
    assert [k for k in resources if k.endswith(".md")] == []
    assert html_bytes < 150_000


@pytest.mark.e2e
def test_static_navigation_fetches_resources_on_demand_and_caches(docs_server_url, docs_page_on, page, serving_mode):
    if serving_mode != "static":
        pytest.skip("SSG transfer guarantee applies to static serving mode")

    baked_resources, _ = _fetch_ssr_resources_and_bytes(
        page, f"{docs_server_url}documents/getting-started/installation/"
    )
    assert "documents/installation.md" in baked_resources
    assert "documents/quickstart.md" not in baked_resources

    resource_requests: list[str] = []
    page.on(
        "request",
        lambda req: resource_requests.append(req.url) if "_webcompy-resource/" in req.url else None,
    )

    page = docs_page_on("/documents/getting-started/installation")
    assert resource_requests == [], f"initial load should use baked payload without refetching: {resource_requests}"

    page.locator(".docs-pager-next a").click()
    page.get_by_role("heading", name="Quickstart").wait_for(state="visible")
    assert any("documents/quickstart.md" in url for url in resource_requests)

    count_after_first = len(resource_requests)
    page.locator(".docs-pager-prev a").click()
    page.get_by_role("heading", name="Installation").wait_for(state="visible")
    page.locator(".docs-pager-next a").click()
    page.get_by_role("heading", name="Quickstart").wait_for(state="visible")
    assert len(resource_requests) == count_after_first, "cached resource should not be fetched twice"


@pytest.mark.e2e
def test_hover_and_focus_prefetch_versioned_resources_without_duplicate_fetch(
    docs_page_on, page, serving_mode, assert_no_console_errors
):
    page = docs_page_on("/documents/getting-started/installation")
    meta_version = page.evaluate(
        "() => document.querySelector('meta[name=\"webcompy-resource-version\"]')?.getAttribute('content')"
    )
    assert isinstance(meta_version, str) and re.fullmatch(r"[0-9a-f]{8}", meta_version) is not None

    resource_requests: list[str] = []
    page.on(
        "request",
        lambda req: resource_requests.append(req.url) if "_webcompy-resource/" in req.url else None,
    )

    next_link = page.locator(".docs-pager-next a")
    with page.expect_response(
        lambda resp: "documents/guides_overview.md" in resp.url or "documents/quickstart.md" in resp.url
    ) as hover_resp_info:
        next_link.hover()

    hover_resp = hover_resp_info.value
    assert hover_resp.ok
    assert "documents/quickstart.md" in hover_resp.url
    assert f"v={meta_version}" in hover_resp.url
    if serving_mode == "prod":
        assert hover_resp.headers.get("cache-control") == "public, max-age=31536000, immutable"

    quickstart_before_click = sum(1 for url in resource_requests if "documents/quickstart.md" in url)
    assert quickstart_before_click == 1
    next_link.click()
    page.get_by_role("heading", name="Quickstart").wait_for(state="visible")
    assert sum(1 for url in resource_requests if "documents/quickstart.md" in url) == 1

    components_link = page.locator('.docs-sidebar-nav a[href*="/documents/basic/components"]').first
    with page.expect_response(lambda resp: "documents/basic_components.md" in resp.url) as focus_resp_info:
        components_link.focus()

    focus_resp = focus_resp_info.value
    assert focus_resp.ok
    assert f"v={meta_version}" in focus_resp.url
    if serving_mode == "prod":
        assert focus_resp.headers.get("cache-control") == "public, max-age=31536000, immutable"

    assert sum(1 for url in resource_requests if "documents/basic_components.md" in url) == 1
    components_link.click()
    page.get_by_role("heading", name="Components", exact=True).wait_for(state="visible")
    assert sum(1 for url in resource_requests if "documents/basic_components.md" in url) == 1


@pytest.mark.e2e
def test_docs_page_head_does_not_duplicate_layout_styles(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/api/server-and-cli")
    style_counts = page.evaluate(
        "() => {"
        "  const styles = [...document.querySelectorAll('style[data-webcompy-cid]')];"
        "  const tocStyles = styles.filter(s => s.textContent.includes('.docs-toc-list'));"
        "  return { total: styles.length, tocCopies: tocStyles.length };"
        "}"
    )
    assert style_counts["tocCopies"] == 0
    assert style_counts["total"] <= 25
