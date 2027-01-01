import re

import pytest
from playwright.sync_api import expect

from e2e.docs.conftest import _wait_for_demo_iframe, _wait_for_pyscript_init

pytestmark = pytest.mark.e2e


def test_migration_from_jinja2_fastapi_page_and_demo(page, docs_page_on, assert_no_console_errors) -> None:
    api_requests: list[str] = []
    page.on("request", lambda req: api_requests.append(req.url) if "/api/users" in req.url else None)

    docs_page_on("/documents/migration/from-jinja2-fastapi")
    assert page.title() == "Migrating from Jinja2 + FastAPI - WebComPy Docs"
    expect(page.locator(".docs-sidebar")).to_be_visible()
    expect(page.locator(".docs-sidebar-active")).to_contain_text("From Jinja2 + FastAPI")
    expect(page.get_by_role("heading", name="Migrating from Jinja2 + FastAPI", level=1)).to_be_visible()
    expect(page.get_by_role("heading", name="Choosing an integration strategy", level=2)).to_be_visible()
    expect(page.get_by_role("heading", name="Phased strangler checklist", level=2)).to_be_visible()
    expect(page.get_by_role("heading", name="Next steps", level=2)).to_be_visible()
    expect(page.locator(".docs-toc")).to_be_visible()
    expect(page.locator(".docs-pager-prev a")).to_have_text("Streaming Chat Assistant")
    expect(page.locator(".docs-pager-next a")).to_have_text("From Streamlit")

    toc_link = page.locator(".docs-toc a", has_text="Phased strangler checklist").first
    expect(toc_link).to_be_visible()
    href = toc_link.get_attribute("href")
    assert href is not None and "#" in href
    toc_link.click()
    assert page.url.endswith(href)

    frame = _wait_for_demo_iframe(page, "migration_users")
    expect(frame.locator(".user-summary")).to_have_text("Showing 6 of 6 users")
    expect(frame.locator(".user-list .user-item")).to_have_count(6)
    expect(frame.locator(".user-list")).to_contain_text("Alice Chen")
    assert frame.locator(".user-list").evaluate("el => getComputedStyle(el).listStyleType") == "none"
    assert frame.locator(".user-list").evaluate("el => getComputedStyle(el).paddingLeft") == "0px"
    assert frame.locator(".user-item").first.evaluate("el => getComputedStyle(el).display") == "flex"
    page.wait_for_function("() => document.querySelector('iframe.demo-iframe')?.getBoundingClientRect().height > 400")
    assert page.locator("iframe.demo-iframe").evaluate("el => el.getBoundingClientRect().height") > 400

    search_input = frame.get_by_placeholder("Filter by name or email...")
    search_input.fill("Alice")
    expect(frame.locator(".user-summary")).to_have_text("Showing 1 of 6 users")
    expect(frame.locator(".user-list .user-item")).to_have_count(1)
    expect(frame.locator(".user-list")).to_contain_text("Alice Chen")

    search_input.fill("zzz-no-match")
    expect(frame.locator(".user-summary")).to_have_text("Showing 0 of 6 users")
    expect(frame.locator(".empty-state")).to_have_text("No matching users.")

    frame.get_by_role("button", name="Clear").click()
    expect(frame.locator(".user-summary")).to_have_text("Showing 6 of 6 users")

    frame.get_by_role("button", name="Admin").click()
    expect(frame.locator(".user-summary")).to_have_text("Showing 2 of 6 users")
    expect(frame.locator(".user-list")).to_contain_text("Elena Novak")
    assert api_requests == []


def test_migration_from_streamlit_page_and_demo(page, docs_page_on, assert_no_console_errors) -> None:
    docs_page_on("/documents/migration/from-streamlit")
    assert page.title() == "Migrating from Streamlit - WebComPy Docs"
    expect(page.locator(".docs-sidebar")).to_be_visible()
    expect(page.locator(".docs-sidebar-active")).to_contain_text("From Streamlit")
    expect(page.get_by_role("heading", name="Migrating from Streamlit", level=1)).to_be_visible()
    expect(page.get_by_role("heading", name="Live demo: imperative dashboard", level=2)).to_be_visible()
    expect(
        page.get_by_role("heading", name="Fine-grained reactivity instead of full-script reruns", level=2)
    ).to_be_visible()
    expect(page.get_by_role("heading", name="Next steps", level=2)).to_be_visible()
    expect(page.locator(".docs-toc")).to_be_visible()
    expect(page.locator(".docs-pager-prev a")).to_have_text("From Jinja2 + FastAPI")
    expect(page.locator(".docs-pager-next a")).to_have_text("Compatibility Notes")

    toc_link = page.locator(".docs-toc a", has_text="Forms and staged parameters").first
    expect(toc_link).to_be_visible()
    href = toc_link.get_attribute("href")
    assert href is not None and "#" in href
    toc_link.click()
    assert page.url.endswith(href)

    frame = _wait_for_demo_iframe(page, "migration_flow")
    expect(frame.get_by_role("heading", name="Flow UI Explorer", level=1)).to_be_visible()
    demo_order = page.evaluate(
        "() => {"
        "  const liveHeading = document.getElementById('live-demo-imperative-dashboard');"
        "  const iframe = document.querySelector('iframe.demo-iframe[src*=\"app=migration_flow\"]');"
        "  const demoContainer = iframe ? iframe.closest('.demo-display-root') : null;"
        "  const mappingHeading = document.getElementById('streamlit-to-webcompyflow-mapping');"
        "  if (!liveHeading || !demoContainer || !mappingHeading) {"
        "    return { ok: false, liveHeading: !!liveHeading, demoContainer: !!demoContainer, mappingHeading: !!mappingHeading };"
        "  }"
        "  const liveBeforeDemo = Boolean(liveHeading.compareDocumentPosition(demoContainer) & Node.DOCUMENT_POSITION_FOLLOWING);"
        "  const demoBeforeMapping = Boolean(demoContainer.compareDocumentPosition(mappingHeading) & Node.DOCUMENT_POSITION_FOLLOWING);"
        "  return {"
        "    ok: true,"
        "    liveBeforeDemo,"
        "    demoBeforeMapping,"
        "    liveTop: liveHeading.getBoundingClientRect().top,"
        "    demoTop: demoContainer.getBoundingClientRect().top,"
        "    mappingTop: mappingHeading.getBoundingClientRect().top,"
        "  };"
        "}"
    )
    assert demo_order["ok"], f"Missing expected DOM elements: {demo_order}"
    assert demo_order["liveBeforeDemo"] and demo_order["demoBeforeMapping"], f"Unexpected DOM order: {demo_order}"
    assert demo_order["liveTop"] < demo_order["demoTop"] < demo_order["mappingTop"], (
        f"Unexpected vertical order: {demo_order}"
    )
    expect(frame.locator("body")).to_contain_text("Hello, Ada! Budget: 50%")
    expect(frame.locator("body")).to_contain_text("Details are visible.")
    expect(frame.locator("body")).to_contain_text("Watchlist")
    expect(frame.locator("body")).to_contain_text("Reports")
    expect(frame.locator("body")).to_contain_text("Linus")
    expect(frame.locator("body")).to_contain_text("Selected task: None")

    name_input = frame.get_by_placeholder("Your name")
    name_input.fill("Grace")
    expect(frame.locator("body")).to_contain_text("Hello, Grace! Budget: 50%")

    frame.locator('input[type="range"][aria-label="Budget"]').evaluate(
        "el => { el.value = '75'; el.dispatchEvent(new Event('input', { bubbles: true }));"
        " el.dispatchEvent(new Event('change', { bubbles: true })); }"
    )
    expect(frame.locator("body")).to_contain_text("Hello, Grace! Budget: 75%")

    frame.get_by_role("switch").click()
    expect(frame.locator("body")).to_contain_text("Details are hidden.")
    expect(frame.locator("body")).not_to_contain_text("Details are visible.")
    frame.get_by_role("switch").click()
    expect(frame.locator("body")).to_contain_text("Details are visible.")

    frame.locator('input[type="range"][aria-label="Threshold"]').evaluate(
        "el => { el.value = '80'; el.dispatchEvent(new Event('input', { bubbles: true }));"
        " el.dispatchEvent(new Event('change', { bubbles: true })); }"
    )
    expect(frame.locator("body")).to_contain_text("Dirty: True")
    expect(frame.locator("body")).not_to_contain_text("Applied threshold: 80%")
    frame.get_by_role("button", name="Apply").click()
    expect(frame.locator("body")).to_contain_text("Applied threshold: 80%")
    expect(frame.locator("body")).to_contain_text("Dirty: False")

    frame.get_by_label("Select row").first.click()
    expect(frame.locator("body")).to_contain_text("Selected task: 1")


def test_migration_compatibility_notes_page(docs_page_on, assert_no_console_errors) -> None:
    page = docs_page_on("/documents/migration/compatibility-notes")
    assert page.title() == "Jinja2 Compatibility Notes - WebComPy Docs"
    expect(page.locator(".docs-sidebar")).to_be_visible()
    expect(page.locator(".docs-sidebar-active")).to_contain_text("Compatibility Notes")
    expect(page.get_by_role("heading", name="Jinja2 Compatibility Notes", level=1)).to_be_visible()
    expect(page.get_by_role("heading", name="Rejected directives and exact errors", level=2)).to_be_visible()
    expect(page.get_by_role("heading", name="Next steps", level=2)).to_be_visible()
    expect(page.locator(".docs-toc")).to_be_visible()
    expect(page.locator("article.prose")).to_contain_text("{% extends %} is not supported in WebComPy templates")
    expect(page.locator(".docs-pager-prev a")).to_have_text("From Streamlit")
    expect(page.locator(".docs-pager-next a")).to_have_text("App & Components")


def test_home_migration_card_navigates_to_guide(
    docs_app_page, docs_server_url, docs_console_messages, assert_no_console_errors
) -> None:
    expect(docs_app_page.get_by_text("Smooth Migration")).to_be_visible()
    docs_app_page.evaluate("window.__home_spa_marker = 1")
    docs_app_page.get_by_role("link", name="Jinja2 + FastAPI →").click()
    expect(docs_app_page).to_have_url(re.compile(r"/documents/migration/from-jinja2-fastapi"))
    expect(docs_app_page.get_by_role("heading", name="Migrating from Jinja2 + FastAPI", level=1)).to_be_visible()
    assert docs_app_page.evaluate("window.__home_spa_marker") == 1

    docs_app_page.goto(docs_server_url)
    _wait_for_pyscript_init(docs_app_page, docs_console_messages)
    expect(docs_app_page.get_by_role("heading", name="Build Frontend in Python", level=1)).to_be_visible()
    docs_app_page.evaluate("window.__home_spa_marker = 1")
    docs_app_page.get_by_role("link", name="From Streamlit →").click()
    expect(docs_app_page).to_have_url(re.compile(r"/documents/migration/from-streamlit"))
    expect(docs_app_page.get_by_role("heading", name="Migrating from Streamlit", level=1)).to_be_visible()
    assert docs_app_page.evaluate("window.__home_spa_marker") == 1
