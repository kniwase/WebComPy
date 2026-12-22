import pytest
from playwright.sync_api import expect

from e2e.core.conftest import _wait_for_pyscript_init

pytestmark = pytest.mark.e2e


def test_local_storage_persists_across_reload(page_on, console_messages):
    page = page_on("/storage")
    expect(page.locator("[data-testid='theme']")).to_have_text("light")

    page.locator("[data-testid='theme-dark-btn']").click()
    expect(page.locator("[data-testid='theme']")).to_have_text("dark")
    assert page.evaluate("window.localStorage.getItem('e2e-theme')") == '"dark"'

    page.reload()
    _wait_for_pyscript_init(page, console_messages)
    expect(page.locator("[data-testid='theme']")).to_have_text("dark")


def test_session_storage_write(page_on):
    page = page_on("/storage")
    expect(page.locator("[data-testid='draft']")).to_have_text("")

    page.locator("[data-testid='draft-btn']").click()
    expect(page.locator("[data-testid='draft']")).to_have_text("hello")
    assert page.evaluate("window.sessionStorage.getItem('e2e-draft')") == '"hello"'


def test_session_storage_persists_across_reload(page_on, console_messages):
    page = page_on("/storage")
    expect(page.locator("[data-testid='draft']")).to_have_text("")

    page.locator("[data-testid='draft-btn']").click()
    expect(page.locator("[data-testid='draft']")).to_have_text("hello")

    page.reload()
    _wait_for_pyscript_init(page, console_messages)
    expect(page.locator("[data-testid='draft']")).to_have_text("hello")


def test_pre_paint_local_storage_applies_before_first_paint_and_hydrates(
    page, page_on, server_url, console_messages, assert_no_console_errors
):
    page = page_on("/storage")
    select = page.locator("[data-testid='accent-select']")
    accent_value = page.locator("[data-testid='accent-value']")
    accent_box = page.locator("[data-testid='accent-box']")

    expect(accent_value).to_have_text("ocean")
    assert accent_box.evaluate("el => getComputedStyle(el).color") == "rgb(14, 165, 233)"

    select.select_option("amber")
    expect(accent_value).to_have_text("amber")
    assert accent_box.evaluate("el => getComputedStyle(el).color") == "rgb(245, 158, 11)"
    assert page.evaluate("window.localStorage.getItem('e2e-accent')") == '"amber"'

    page.route(
        "**/_webcompy-runtime/main*.js",
        lambda route: route.fulfill(status=200, content_type="application/javascript", body="/* blocked */"),
    )
    try:
        page.goto(f"{server_url}/storage", wait_until="domcontentloaded")
        pre_paint_color = page.locator("[data-testid='accent-box']").evaluate("el => getComputedStyle(el).color")
        assert pre_paint_color == "rgb(245, 158, 11)"
    finally:
        page.unroute("**/_webcompy-runtime/main*.js")

    try:
        page.goto(f"{server_url}/storage")
        _wait_for_pyscript_init(page, console_messages)
        expect(page.locator("[data-testid='accent-value']")).to_have_text("amber")
        assert page.locator("[data-testid='accent-select']").input_value() == "amber"
        assert (
            page.locator("[data-testid='accent-box']").evaluate("el => getComputedStyle(el).color")
            == "rgb(245, 158, 11)"
        )
        assert [m for m in console_messages if "Hydration mismatches detected" in m.text] == []
    finally:
        page.evaluate("() => window.localStorage.removeItem('e2e-accent')")
