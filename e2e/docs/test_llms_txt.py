from __future__ import annotations

import itertools
import re

import httpx
import pytest
from playwright.sync_api import expect


def _fetch_no_redirect(base_url: str, path: str) -> httpx.Response:
    target = f"{base_url.rstrip('/')}{path}"
    return httpx.get(target, follow_redirects=False, timeout=15.0)


@pytest.mark.e2e
def test_llms_bundles_served_without_redirect_and_utf8(docs_server_url: str, serving_mode: str) -> None:
    expected_bundles = ("/llms.txt", "/llms-small.txt", "/llms-full.txt")
    texts: dict[str, str] = {}

    for path in expected_bundles:
        resp = _fetch_no_redirect(docs_server_url, path)
        assert resp.status_code == 200, f"{path} returned {resp.status_code} ({serving_mode})"
        assert not resp.content.startswith(b"\xef\xbb\xbf"), f"{path} contained UTF-8 BOM"
        content_type = resp.headers.get("content-type", "").lower()
        assert "text/plain" in content_type, f"{path} unexpected Content-Type: {content_type}"
        if serving_mode == "prod":
            assert "charset=utf-8" in content_type, f"{path} missing charset=utf-8: {content_type}"
        texts[path] = resp.content.decode("utf-8")

    llms_txt = texts["/llms.txt"]
    lines = llms_txt.splitlines()
    assert lines[0] == "# WebComPy"
    assert any(line.startswith("> ") for line in lines[:10])
    h2_headings = [line for line in lines if line.startswith("## ")]
    assert h2_headings
    assert h2_headings[-1] == "## Optional"

    preamble = llms_txt.split("\n## ", 1)[0]
    assert not any(re.match(r"^#{2,6}\s", line) for line in preamble.splitlines()[1:])
    assert "https://webcompy.net/documents/getting-started/what-is-webcompy.md" in llms_txt
    assert "https://webcompy.net/documents/basic/reactive-view.md" in llms_txt
    assert "https://webcompy.net/documents/advanced/programmatic-elements.md" in llms_txt
    assert "webcompy.elements" in llms_txt
    assert "from webcompy.reactive_view import reactive_view" in llms_txt

    llms_small = texts["/llms-small.txt"]
    assert "# WebComPy" in llms_small
    assert "What is WebComPy" in llms_small
    assert "https://webcompy.net/documents/examples/" in llms_small
    assert "https://webcompy.net/documents/advanced/programmatic-elements.md" in llms_small
    assert "webcompy.elements" in llms_small
    assert "from webcompy.reactive_view import reactive_view" in llms_small

    llms_full = texts["/llms-full.txt"]
    assert "# WebComPy" in llms_full
    assert "```python" in llms_full
    assert "From Jinja2 & FastAPI" in llms_full or "Migration" in llms_full
    assert "webcompy.elements" in llms_full
    assert "from webcompy.reactive_view import reactive_view" in llms_full
    assert "Programmatic & Low-Level Elements" in llms_full
    assert len(llms_full) > len(llms_small) > len(llms_txt)


@pytest.mark.e2e
def test_mirrored_markdown_pages_served_normalized(docs_server_url: str, serving_mode: str) -> None:
    sample_pages = (
        "/documents/getting-started/what-is-webcompy.md",
        "/documents/basic/reactive-view.md",
        "/documents/basic/ui-primitives.md",
        "/documents/advanced/programmatic-elements.md",
        "/documents/examples/todo.md",
        "/documents/migration/from-jinja2-fastapi.md",
        "/documents/api/reactivity.md",
    )
    bodies: dict[str, str] = {}

    for path in sample_pages:
        resp = _fetch_no_redirect(docs_server_url, path)
        assert resp.status_code == 200, f"{path} returned {resp.status_code} ({serving_mode})"
        assert not resp.content.startswith(b"\xef\xbb\xbf"), f"{path} contained UTF-8 BOM"
        content_type = resp.headers.get("content-type", "").lower()
        assert "text/markdown" in content_type, f"{path} unexpected Content-Type: {content_type}"
        if serving_mode == "prod":
            assert "charset=utf-8" in content_type, f"{path} missing charset=utf-8: {content_type}"
        body = resp.content.decode("utf-8")
        assert body.strip()
        assert "<!-- author:" not in body
        assert "<!-- generated:" not in body
        bodies[path] = body

    assert "```python" in bodies["/documents/examples/todo.md"]
    assert "Signal" in bodies["/documents/api/reactivity.md"]
    assert "#" in bodies["/documents/basic/ui-primitives.md"]


@pytest.mark.e2e
def test_docs_discovery_head_footer_and_documents_card(docs_page_on, assert_no_console_errors) -> None:
    page = docs_page_on("/documents")

    alt_link = page.locator('head link[rel="alternate"][type="text/markdown"][href="/llms.txt"]')
    expect(alt_link).to_have_count(1)
    assert alt_link.get_attribute("href") == "/llms.txt"
    assert alt_link.get_attribute("title") == "LLM Documentation Index"

    expect(page.locator("footer")).to_have_count(1)
    footer = page.locator("footer.footer-strip")
    expect(footer).to_have_count(1)
    footer_llms_link = footer.locator('a[href="/llms.txt"]')
    expect(footer_llms_link).to_have_count(1)
    expect(footer_llms_link).to_be_visible()
    expect(footer_llms_link).to_have_text("llms.txt")

    expect(page.get_by_text("For LLMs & AI Coding Agents", exact=True)).to_be_visible()
    llm_card = page.locator(".docs-llm-card")
    expect(llm_card).to_be_visible()
    expect(llm_card).to_contain_text(".md")
    for href in ("/llms.txt", "/llms-small.txt", "/llms-full.txt"):
        expect(llm_card.locator(f'a[href="{href}"]')).to_have_count(1)

    headings = page.locator("h1, h2, h3, h4, h5, h6").evaluate_all("els => els.map(e => Number(e.tagName[1]))")
    assert headings
    assert headings[0] == 1
    for prev, curr in itertools.pairwise(headings):
        assert curr <= prev + 1, f"Skipped heading level on /documents: {headings}"
