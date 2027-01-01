import pytest
from playwright.sync_api import expect

from e2e.docs.conftest import _wait_for_demo_iframe

pytestmark = pytest.mark.e2e


def _contrast_from_rgb_lists(fg: list[float], bg: list[float]) -> float:
    def _lin(channel: float) -> float:
        c = channel / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    l1 = 0.2126 * _lin(fg[0]) + 0.7152 * _lin(fg[1]) + 0.0722 * _lin(fg[2])
    l2 = 0.2126 * _lin(bg[0]) + 0.7152 * _lin(bg[1]) + 0.0722 * _lin(bg[2])
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


_CONTRAST_SAMPLE_JS = (
    "(sel) => {"
    "  function parseRgba(str) {"
    "    const m = str.match(/rgba?\\(([^)]+)\\)/);"
    "    if (!m) return [0, 0, 0, 0];"
    "    const parts = m[1].split(',').map((s) => parseFloat(s.trim()));"
    "    return [parts[0], parts[1], parts[2], parts.length > 3 ? parts[3] : 1];"
    "  }"
    "  function composite(fg, bg) {"
    "    const a = fg[3];"
    "    return [fg[0]*a + bg[0]*(1-a), fg[1]*a + bg[1]*(1-a), fg[2]*a + bg[2]*(1-a)];"
    "  }"
    "  function effectiveBg(el) {"
    "    const layers = [];"
    "    let cur = el;"
    "    while (cur) {"
    "      const bg = parseRgba(getComputedStyle(cur).backgroundColor);"
    "      if (bg[3] > 0) layers.push(bg);"
    "      cur = cur.parentElement;"
    "    }"
    "    let base = document.documentElement ? parseRgba(getComputedStyle(document.documentElement).backgroundColor) : [255,255,255,1];"
    "    if (base[3] === 0) base = [255, 255, 255, 1];"
    "    let curRgb = base.slice(0, 3);"
    "    for (let i = layers.length - 1; i >= 0; i--) {"
    "      curRgb = composite(layers[i], curRgb);"
    "    }"
    "    return curRgb;"
    "  }"
    "  return [...document.querySelectorAll(sel)]"
    "    .filter((el) => {"
    "      const rect = el.getBoundingClientRect();"
    "      const style = getComputedStyle(el);"
    "      return rect.width > 0 && rect.height > 0 && style.display !== 'none' && style.visibility !== 'hidden';"
    "    })"
    "    .map((el) => ({"
    "      tag: el.tagName,"
    "      cls: String(el.className || ''),"
    "      text: (el.textContent || '').trim().slice(0, 40),"
    "      colorScheme: getComputedStyle(el).colorScheme,"
    "      fg: parseRgba(getComputedStyle(el).color).slice(0, 3),"
    "      bg: effectiveBg(el),"
    "    }));"
    "}"
)

_SETTLE_ANIMATIONS_JS = (
    "() => Promise.all("
    "document.getAnimations()"
    ".filter((a) => a.effect && a.effect.getComputedTiming().iterations !== Infinity)"
    ".map((a) => a.finished)"
    ")"
)


def _assert_contrast(
    samples: list[dict],
    expected_scheme: str,
    context_label: str,
) -> None:
    assert len(samples) > 0, f"Expected visible samples in {context_label} ({expected_scheme})"
    for sample in samples:
        assert expected_scheme in sample["colorScheme"], f"{context_label} control missing {expected_scheme}: {sample}"
        ratio = _contrast_from_rgb_lists(sample["fg"], sample["bg"])
        assert ratio >= 4.5, f"Low contrast {ratio:.2f}:1 on {context_label} {sample} (site={expected_scheme})"


def test_basic_flow_ui_page_and_demo(page, docs_page_on, docs_console_messages, assert_no_console_errors) -> None:
    failed_requests: list[str] = []

    def _on_response(response) -> None:
        if response.status >= 400:
            failed_requests.append(f"{response.status} {response.url}")

    def _on_request_failed(request) -> None:
        failed_requests.append(f"requestfailed {request.url}")

    page.on("response", _on_response)
    page.on("requestfailed", _on_request_failed)

    docs_page_on("/documents/basic/flow-ui")
    assert page.title() == "Flow UI - WebComPy Docs"
    expect(page.locator(".docs-sidebar")).to_be_visible()
    expect(page.locator(".docs-sidebar-active")).to_contain_text("Flow UI")
    expect(page.get_by_role("heading", name="Flow UI", level=1)).to_be_visible()
    expect(page.locator(".docs-toc")).to_be_visible()
    expect(page.locator(".docs-pager-prev a")).to_have_text("Reactive View")
    expect(page.locator(".docs-pager-next a")).to_have_text("Markdown Documents")
    expect(page.locator('article.prose a[href="/documents/api/flow"]').first).to_be_visible()
    expect(page.locator('article.prose a[href="/documents/migration/from-streamlit"]').first).to_be_visible()

    frame = _wait_for_demo_iframe(page, "basic_flow_ui")
    expect(frame.get_by_role("heading", name="Flow UI Quick Demo", level=1)).to_be_visible()
    expect(frame.locator("body")).to_contain_text("Project: Ada (P3)")
    expect(frame.locator(".status-chip")).to_have_text("Active")
    expect(frame.locator("body")).to_contain_text("Details are visible.")
    expect(frame.locator("body")).to_contain_text("Checklist")
    expect(frame.locator("body")).to_contain_text("Design")
    expect(frame.locator("body")).to_contain_text("Build")
    expect(frame.locator("body")).to_contain_text("Ship")

    frame.get_by_placeholder("Project name").fill("Grace")
    expect(frame.locator("body")).to_contain_text("Project: Grace (P3)")

    frame.locator('input[type="range"][aria-label="Priority"]').evaluate(
        "el => { el.value = '5'; el.dispatchEvent(new Event('input', { bubbles: true }));"
        " el.dispatchEvent(new Event('change', { bubbles: true })); }"
    )
    expect(frame.locator("body")).to_contain_text("Project: Grace (P5)")

    frame.get_by_role("switch").click()
    expect(frame.locator(".status-chip")).to_have_text("Paused")
    expect(frame.locator("body")).to_contain_text("Details are hidden.")
    expect(frame.locator("body")).not_to_contain_text("Details are visible.")
    frame.get_by_role("switch").click()
    expect(frame.locator(".status-chip")).to_have_text("Active")
    expect(frame.locator("body")).to_contain_text("Details are visible.")

    source_block = page.locator(".demo-display-root pre.code-block").first
    expect(source_block).to_be_visible()
    expect(source_block).to_contain_text("FlowQuickDemo")
    expect(source_block).to_contain_text("StatusChip")

    toggle = page.locator("button.theme-toggle")
    expect(toggle).to_be_visible()
    for expected_scheme in ("light", "dark"):
        toggle.click()
        page.wait_for_function(
            f"() => (document.querySelector('style[data-webcompy-dynamic=\"0\"]')?.textContent || '').includes('color-scheme: {expected_scheme};')"
        )
        frame.wait_for_function(
            f"() => (document.querySelector('style[data-webcompy-dynamic=\"0\"]')?.textContent || '').includes('color-scheme: {expected_scheme};')"
        )
        page.evaluate(_SETTLE_ANIMATIONS_JS)
        frame.evaluate(_SETTLE_ANIMATIONS_JS)

        parent_samples = page.evaluate(
            _CONTRAST_SAMPLE_JS,
            'button, input:not([type="hidden"])',
        )
        _assert_contrast(parent_samples, expected_scheme, "parent")

        iframe_samples = frame.evaluate(
            _CONTRAST_SAMPLE_JS,
            '#webcompy-app button, #webcompy-app input[type="text"], #webcompy-app label, '
            "#webcompy-app h1, #webcompy-app h2, #webcompy-app p, #webcompy-app .status-chip",
        )
        _assert_contrast(iframe_samples, expected_scheme, "iframe")
        assert any("status-chip" in sample["cls"] for sample in iframe_samples), (
            f"StatusChip sample missing in iframe ({expected_scheme}): {iframe_samples}"
        )
        non_text_schemes = frame.evaluate(
            '() => [...document.querySelectorAll(\'#webcompy-app input[role="switch"], #webcompy-app input[type="range"]\')]'
            ".map((el) => ({ cls: String(el.className || ''), colorScheme: getComputedStyle(el).colorScheme }))"
        )
        assert len(non_text_schemes) >= 2
        for ctrl in non_text_schemes:
            assert expected_scheme in ctrl["colorScheme"], f"iframe control missing {expected_scheme}: {ctrl}"

    assert [m for m in docs_console_messages if "Hydration mismatches detected" in m.text] == []
    assert page.locator(".py-error").count() == 0
    assert failed_requests == []
