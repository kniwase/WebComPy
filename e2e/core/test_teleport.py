import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e


def test_modal_opens_under_body(page_on):
    page = page_on("/teleport")
    expect(page.locator("[data-testid='teleport-modal']")).to_have_count(0)
    page.locator("[data-testid='toggle-modal']").click()
    modal = page.locator("[data-testid='teleport-modal']")
    expect(modal).to_be_visible()
    expect(modal).to_contain_text("modal-content")
    assert (page.evaluate("document.querySelector('[data-testid=\"teleport-modal\"]').parentElement.tagName")) == "BODY"
    expect(page.locator("[data-testid='before-marker']")).to_be_visible()
    expect(page.locator("[data-testid='after-marker']")).to_be_visible()


def test_modal_close_removes_nodes(page_on):
    page = page_on("/teleport")
    page.locator("[data-testid='toggle-modal']").click()
    expect(page.locator("[data-testid='teleport-modal']")).to_be_visible()
    page.locator("[data-testid='toggle-modal']").click()
    expect(page.locator("[data-testid='teleport-modal']")).to_have_count(0)
    assert page.evaluate("document.body.querySelector('[data-testid=\"teleport-modal\"]')") is None


def test_sibling_stability_across_toggle(page_on):
    page = page_on("/teleport")
    for _ in range(3):
        page.locator("[data-testid='toggle-modal']").click()
        expect(page.locator("[data-testid='teleport-modal']")).to_be_visible()
        page.locator("[data-testid='toggle-modal']").click()
        expect(page.locator("[data-testid='teleport-modal']")).to_have_count(0)
    expect(page.locator("[data-testid='before-marker']")).to_have_text("before-marker")
    expect(page.locator("[data-testid='after-marker']")).to_have_text("after-marker")
    expect(page.locator("[data-testid='teleport-page']")).to_be_visible()


def test_ssr_static_teleport_mounts_under_body_without_duplication(page_on):
    page = page_on("/teleport")
    static = page.locator("[data-testid='static-teleport']")
    expect(static).to_have_count(1)
    assert (
        page.evaluate("document.querySelector('[data-testid=\"static-teleport\"]').parentElement.tagName")
    ) == "BODY"
    expect(page.locator("[data-testid='before-marker']")).to_have_count(1)
    expect(page.locator("[data-testid='after-marker']")).to_have_count(1)
    expect(page.locator("[data-testid='after-marker']")).to_have_text("after-marker")


def test_ssr_initial_html_contains_emitted_blocks_before_boot(page, server_url, console_messages):
    page.goto(f"{server_url}teleport", wait_until="domcontentloaded")
    raw = page.content()
    assert "<!--wc-teleport-block:0:body-->" in raw
    assert "<!--wc-teleport-block-end:0-->" in raw


def test_ssr_emitted_block_consumed_without_duplication_after_boot(page_on):
    page = page_on("/teleport")
    counts = page.evaluate(
        "() => ({"
        "  markers: [...document.body.childNodes].filter("
        "    n => n.nodeType === 8 && n.data.startsWith('wc-teleport-block')).length,"
        "  static_count: document.querySelectorAll('[data-testid=\"static-teleport\"]').length,"
        "})"
    )
    assert counts["markers"] == 0
    assert counts["static_count"] == 1


def test_ssr_multiple_static_teleports_preserve_mount_order_under_body(page_on):
    page = page_on("/teleport")
    page.wait_for_function(
        "() => {"
        "  const kids = [...document.body.childNodes];"
        "  const direct = (testid) => kids.some("
        "    n => n.nodeType === 1 && n.dataset && n.dataset.testid === testid);"
        "  return direct('static-teleport') && direct('static-teleport-2');"
        "}",
        timeout=30_000,
    )
    order = page.evaluate(
        "() => {"
        "  const kids = [...document.body.childNodes];"
        "  const indexOf = (testid) => kids.findIndex("
        "    n => n.nodeType === 1 && n.dataset && n.dataset.testid === testid);"
        "  return {"
        "    first: indexOf('static-teleport'),"
        "    second: indexOf('static-teleport-2'),"
        "  };"
        "}"
    )
    assert 0 <= order["first"] < order["second"]


def test_teleport_preserves_py_script_in_body_across_toggles(page_on, runtime_mode):
    page = page_on("/teleport")
    for _ in range(2):
        page.locator("[data-testid='toggle-modal']").click()
        expect(page.locator("[data-testid='teleport-modal']")).to_be_visible()
        page.locator("[data-testid='toggle-modal']").click()
        expect(page.locator("[data-testid='teleport-modal']")).to_have_count(0)

    script_selector = 'script[type="mpy"]' if runtime_mode == "micropython-worker" else 'script[type="py"][config]'
    state = page.evaluate(
        "(scriptSelector) => {"
        "  const kids = [...document.body.childNodes];"
        "  const indexOf = (testid) => kids.findIndex("
        "    n => n.nodeType === 1 && n.dataset && n.dataset.testid === testid);"
        "  return {"
        "    scriptCount: document.querySelectorAll(scriptSelector).length,"
        "    loadingCount: document.querySelectorAll('#webcompy-loading').length,"
        "    first: indexOf('static-teleport'),"
        "    second: indexOf('static-teleport-2'),"
        "  };"
        "}",
        script_selector,
    )
    assert state["scriptCount"] == 1
    assert state["loadingCount"] == 0
    assert 0 <= state["first"] < state["second"]
