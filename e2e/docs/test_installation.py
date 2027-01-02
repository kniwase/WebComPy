import re

import pytest
from playwright.sync_api import expect


@pytest.mark.e2e
def test_installation_page_title(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/getting-started/installation")
    assert page.title() == "Installation - WebComPy Docs"


@pytest.mark.e2e
def test_sidebar_visible_and_active_state(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/getting-started/installation")
    expect(page.locator(".docs-sidebar")).to_be_visible()
    active = page.locator(".docs-sidebar a[aria-current='page']")
    expect(active).to_have_text("Installation")


@pytest.mark.e2e
def test_toc_anchor_navigation(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/getting-started/installation/")
    toc_link = page.locator(".docs-toc a").first
    expect(toc_link).to_be_visible()
    href = toc_link.get_attribute("href")
    assert href.startswith("/documents/getting-started/installation/#")
    target_id = href.rsplit("#", 1)[-1]
    page.evaluate("window.__e2e_marker = 1")
    toc_link.click()
    expect(page).to_have_url(re.compile(r"/documents/getting-started/installation/#"))
    expect(page.locator(f"[id='{target_id}']")).to_be_in_viewport()
    assert page.evaluate("window.__e2e_marker") == 1


@pytest.mark.e2e
def test_markdown_content_rendered_with_ids_and_code(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/getting-started/installation")
    expect(page.locator("article.prose h1#installation")).to_be_visible()
    expect(page.locator("article.prose h2#install-with-uv-recommended")).to_be_visible()
    expect(page.locator("article.prose h2#standalone-html-with-pyscript-no-cli")).to_be_visible()
    expect(page.locator("article.prose pre.code-block")).to_have_count(8)
    expect(page.locator("article.prose pre.code-block code.language-bash")).to_have_count(4)
    expect(page.locator("article.prose pre.code-block code.language-python")).to_have_count(2)
    expect(page.locator("article.prose pre.code-block code.language-toml")).to_have_count(1)
    expect(page.locator("article.prose pre.code-block code.language-html")).to_have_count(1)
    first_block = page.locator("article.prose .code-block-container").first
    margins = first_block.evaluate("el => [getComputedStyle(el).marginTop, getComputedStyle(el).marginBottom]")
    assert margins[0] == margins[1], f"code block margins must be symmetric, got {margins}"
    assert margins[0] != "0px", f"code block margins must be non-zero, got {margins}"


@pytest.mark.e2e
def test_installation_shows_prev_and_next_links(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/getting-started/installation")
    expect(page.locator(".docs-pager-prev")).to_have_count(1)
    expect(page.locator(".docs-pager-prev a")).to_have_text("Why WebComPy")
    expect(page.locator(".docs-pager-next")).to_have_count(1)
    expect(page.locator(".docs-pager-next a")).to_have_text("Quickstart")


@pytest.mark.e2e
def test_mobile_sidebar_toggle_and_close_after_navigation(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/getting-started/installation")
    page.set_viewport_size({"width": 600, "height": 800})
    toggle = page.locator(".docs-sidebar-toggle")
    expect(toggle).to_be_visible()
    expect(page.locator(".docs-sidebar")).to_have_class("docs-sidebar")
    toggle.click()
    expect(page.locator(".docs-sidebar")).to_have_class("docs-sidebar open")
    page.locator(".docs-sidebar a[href*='quickstart']").click()
    expect(page).to_have_url(re.compile(r"/documents/getting-started/quickstart"))
    expect(page.locator(".docs-sidebar")).to_have_class("docs-sidebar")
