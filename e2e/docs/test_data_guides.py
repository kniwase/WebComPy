import re

import pytest
from playwright.sync_api import expect

_DATA_PAGES = [
    (
        "/documents/advanced/data-contracts-and-cache",
        "Data Contracts & SWR Cache",
        "Data Contracts & SWR Cache",
        "When to use",
        "when-to-use",
    ),
    (
        "/documents/advanced/local-sqlite-and-sync",
        "Local SQLite Worker & Table Sync",
        "Local SQLite Worker & Table Sync",
        "Setup",
        "setup",
    ),
    (
        "/documents/server/database-connections",
        "Database Connections",
        "Database Connections",
        "Driver recipes",
        "driver-recipes",
    ),
    (
        "/documents/server/deployment-templates",
        "Deployment Templates",
        "Deployment Templates",
        "Security, streaming & CSP checklist",
        "security-streaming--csp-checklist",
    ),
    (
        "/documents/api/data-packages",
        "Data Packages",
        "Data Packages API",
        "PEP 249 DBAPIConnection & AsyncClientConnection Adapters",
        "pep-249-dbapiconnection--asyncclientconnection-adapters",
    ),
]


@pytest.mark.e2e
@pytest.mark.parametrize(
    ("path", "label", "title", "toc_heading", "toc_anchor"),
    _DATA_PAGES,
    ids=[entry[0].rsplit("/", 1)[-1] for entry in _DATA_PAGES],
)
def test_data_guides_render_with_active_sidebar_and_toc(
    docs_page_on,
    assert_no_console_errors,
    path: str,
    label: str,
    title: str,
    toc_heading: str,
    toc_anchor: str,
) -> None:
    page = docs_page_on(path)
    assert page.title() == f"{title} - WebComPy Docs"
    expect(page.locator(".docs-sidebar")).to_be_visible()
    active_link = page.locator('.docs-sidebar a[aria-current="page"]')
    expect(active_link).to_have_count(1)
    expect(active_link).to_have_text(label)
    expect(active_link).to_have_attribute("href", re.compile(rf"{re.escape(path)}/?$"))
    expect(page.get_by_role("heading", name=title, level=1)).to_be_visible()
    expect(page.get_by_role("heading", name="Next steps", level=2)).to_be_visible()
    expect(page.locator(".docs-toc")).to_be_visible()

    toc_link = page.locator(f'.docs-toc a[href$="#{toc_anchor}"]', has_text=toc_heading).first
    expect(toc_link).to_be_visible()
    toc_link.click()
    assert page.url.endswith(f"#{toc_anchor}")


@pytest.mark.e2e
def test_data_and_databases_sidebar_group_and_pager(docs_page_on, assert_no_console_errors) -> None:
    page = docs_page_on("/documents/advanced/data-contracts-and-cache")
    page.set_viewport_size({"width": 1280, "height": 900})
    groups = page.locator(".docs-sidebar-group")
    expect(groups).to_have_count(4)
    expect(groups.nth(3)).to_be_visible()
    expect(groups.nth(3)).to_have_text("Data & Databases")

    expect(page.locator(".docs-pager-prev a")).to_have_text("Internationalization")
    expect(page.locator(".docs-pager-next a")).to_have_text("Local SQLite Worker & Table Sync")

    page = docs_page_on("/documents/advanced/local-sqlite-and-sync")
    expect(page.locator(".docs-pager-prev a")).to_have_text("Data Contracts & SWR Cache")
    expect(page.locator(".docs-pager-next a")).to_have_text("CLI Reference")

    page = docs_page_on("/documents/server/deployment-templates")
    expect(page.locator(".docs-pager-prev a")).to_have_text("Database Connections")
    expect(page.locator(".docs-pager-next a")).to_have_text("Hello World")


@pytest.mark.e2e
def test_data_guides_client_search_hits(docs_page_on, assert_no_console_errors) -> None:
    page = docs_page_on("/documents/advanced/data-contracts-and-cache")
    search_trigger = page.get_by_role("button", name="Search documentation")
    expect(search_trigger).to_be_visible()
    search_trigger.click()

    search_dialog = page.get_by_role("dialog", name="Search documentation")
    expect(search_dialog).to_be_visible()
    search_input = search_dialog.locator("#docs-search-input")
    expect(search_input).to_be_visible()
    search_input.fill("SqliteWorkerConnection")
    expect(search_dialog.locator("a[href*='/documents/advanced/local-sqlite-and-sync']").first).to_be_visible()

    search_input.fill("DBAPIConnection")
    expect(search_dialog.locator("a[href*='/documents/server/database-connections']").first).to_be_visible()
