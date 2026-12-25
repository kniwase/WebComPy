import pytest
from playwright.sync_api import expect


@pytest.mark.e2e
def test_basic_reactive_view_page(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/basic/reactive-view")
    assert page.title() == "Reactive View - WebComPy Docs"
    expect(page.locator("article.prose h1")).to_have_text("Reactive View")
    expect(page.locator(".docs-toc a").first).to_be_visible()
    expect(page.locator(".docs-toc-list a", has_text="Reactive comprehensions")).to_be_visible()
    expect(page.get_by_role("heading", name="Decoration-time grammar and constraints")).to_be_visible()
    expect(page.locator("article.prose")).to_contain_text("from webcompy.reactive_view import reactive_view")
    expect(page.locator(".docs-pager-prev a")).to_have_text("Elements & Events")
    expect(page.get_by_role("heading", name="Next steps")).to_be_visible()
