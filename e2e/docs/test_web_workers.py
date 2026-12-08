import re

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e


def test_web_workers_page_renders_inside_layout(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/advanced/web-workers")
    assert page.title() == "Web Workers - WebComPy Docs"
    expect(page.locator(".docs-sidebar")).to_be_visible()
    expect(page.get_by_role("heading", name="Web Workers", level=1)).to_be_visible()
    for heading in ("When to use", "Setup", "Recipes", "Behavior notes", "Testing", "Pitfalls", "Next steps"):
        expect(page.get_by_role("heading", name=heading, level=2)).to_be_visible()
    active_link = page.locator('.docs-sidebar a[aria-current="page"]')
    expect(active_link).to_have_count(1)
    expect(active_link).to_have_text("Web Workers")
    expect(active_link).to_have_attribute("href", re.compile(r"/documents/advanced/web-workers/?$"))
    expect(page.locator('meta[name="webcompy-workers"]')).to_have_count(0)
    expect(page.locator('script[src*="/_webcompy-worker/"]')).to_have_count(0)


def test_web_workers_page_toc(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/advanced/web-workers")
    expect(page.locator(".docs-toc")).to_be_visible()
    for anchor in ("when-to-use", "setup", "recipes", "behavior-notes", "testing", "pitfalls", "next-steps"):
        expect(page.locator(f'.docs-toc a[href$="#{anchor}"]')).to_be_visible()


def test_web_workers_page_pager_and_group(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/advanced/web-workers")
    page.set_viewport_size({"width": 1280, "height": 900})
    expect(page.locator(".docs-pager-prev a")).to_have_text("Progressive Web App")
    expect(page.locator(".docs-pager-next a")).to_have_text("Dependency Injection Deep Dive")
    groups = page.locator(".docs-sidebar-group")
    expect(groups).to_have_count(3)
    expect(groups.nth(1)).to_have_text("Rendering & Performance")
