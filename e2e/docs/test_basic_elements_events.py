import pytest
from playwright.sync_api import expect


@pytest.mark.e2e
def test_basic_elements_events_page(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/basic/elements-and-events")
    assert page.title() == "Elements & Events - WebComPy Docs"
    expect(page.locator("article.prose h1")).to_have_text("Elements & Events")
    expect(page.locator(".docs-toc a").first).to_be_visible()
    expect(page.get_by_role("heading", name="Choosing a view style")).to_be_visible()
    expect(page.locator("article.prose a[href='/documents/advanced/programmatic-elements']").first).to_be_visible()
    expect(page.locator(".docs-pager-next a")).to_have_text("Reactive View")
    expect(page.get_by_role("heading", name="Next steps")).to_be_visible()
