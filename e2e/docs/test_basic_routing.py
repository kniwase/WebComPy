import pytest
from playwright.sync_api import expect


@pytest.mark.e2e
def test_basic_routing_page(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/basic/routing")
    assert page.title() == "Routing - WebComPy Docs"
    expect(page.locator("article.prose h1")).to_have_text("Routing")
    expect(page.locator(".docs-toc a").first).to_be_visible()
    expect(page.locator("article.prose")).to_contain_text("RouterLink(to=")
    expect(page.locator("article.prose")).to_contain_text("from webcompy.elements import")
    expect(page.get_by_role("heading", name="Next steps")).to_be_visible()
