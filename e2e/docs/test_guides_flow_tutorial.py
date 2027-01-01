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


def _track_failed_requests(page) -> list[str]:
    failed_requests: list[str] = []

    def _on_response(response) -> None:
        if response.status >= 400:
            failed_requests.append(f"{response.status} {response.url}")

    def _on_request_failed(request) -> None:
        failed_requests.append(f"requestfailed {request.url}")

    page.on("response", _on_response)
    page.on("requestfailed", _on_request_failed)
    return failed_requests


def _set_slider(frame, value: str) -> None:
    frame.locator('input[type="range"][aria-label="Minimum accuracy"]').evaluate(
        f"el => {{ el.value = '{value}'; el.dispatchEvent(new Event('input', {{ bubbles: true }}));"
        " el.dispatchEvent(new Event('change', { bubbles: true })); }"
    )


def _assert_theme_contrast(
    page, frame, iframe_selector: str, non_text_selector: str, required_cls: str | None = None
) -> None:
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
            iframe_selector,
        )
        _assert_contrast(iframe_samples, expected_scheme, "iframe")
        if required_cls is not None:
            assert any(required_cls in sample["cls"] for sample in iframe_samples), (
                f"{required_cls} sample missing in iframe ({expected_scheme}): {iframe_samples}"
            )

        non_text_schemes = frame.evaluate(
            f"() => [...document.querySelectorAll({non_text_selector!r})]"
            ".map((el) => ({ cls: String(el.className || ''), colorScheme: getComputedStyle(el).colorScheme }))"
        )
        assert len(non_text_schemes) >= 1, (
            f"Expected non-text controls in iframe ({expected_scheme}) for selector: {non_text_selector}"
        )
        for ctrl in non_text_schemes:
            assert expected_scheme in ctrl["colorScheme"], f"iframe control missing {expected_scheme}: {ctrl}"


def test_guides_overview_two_tracks(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/guides/overview")
    assert page.title() == "Guides Overview - WebComPy Docs"
    expect(page.get_by_role("heading", name="Web App Tutorial (Declarative)")).to_be_visible()
    expect(page.get_by_role("heading", name="Data App Tutorial (Flow UI)")).to_be_visible()
    expect(page.locator("article.prose")).to_contain_text("Web App Tutorial (Declarative)")
    expect(page.locator("article.prose")).to_contain_text("Data App Tutorial (Flow UI)")
    expect(page.locator("li.docs-sidebar-group").filter(has_text="Web App Tutorial (Declarative)")).to_be_visible()
    expect(page.locator("li.docs-sidebar-group").filter(has_text="Data App Tutorial (Flow UI)")).to_be_visible()
    expect(page.locator('article.prose a[href="/documents/guides/todo-app-shell"]').first).to_be_visible()
    expect(page.locator('article.prose a[href="/documents/guides/flow-layout-and-metrics"]').first).to_be_visible()


def test_guides_flow_step1_layout_and_metrics(page, docs_page_on, docs_console_messages, assert_no_console_errors):
    failed_requests = _track_failed_requests(page)

    docs_page_on("/documents/guides/flow-layout-and-metrics")
    assert page.title() == "Flow Step 1 — Layout & Metrics - WebComPy Docs"
    expect(page.get_by_role("heading", name="Flow Step 1 — Layout & Metrics", level=1)).to_be_visible()
    expect(page.locator(".docs-toc a").first).to_be_visible()
    expect(page.locator(".docs-pager-prev a")).to_have_text("Step 6: Deploy")
    expect(page.locator(".docs-pager-next a")).to_have_text("Flow Step 2: Tables & Charts")

    frame = _wait_for_demo_iframe(page, "flow_tutorial/step1")
    expect(frame.locator(".webcompy-stat-value").nth(0)).to_have_text("4")
    expect(frame.locator(".webcompy-stat-value").nth(1)).to_have_text("88.8%")
    expect(frame.locator(".webcompy-stat-value").nth(2)).to_have_text("94%")

    frame.locator('select[aria-label="Model family"]').select_option("Vision")
    expect(frame.locator(".webcompy-stat-value").nth(0)).to_have_text("2")
    expect(frame.locator(".webcompy-stat-value").nth(1)).to_have_text("86.5%")
    expect(frame.locator(".webcompy-stat-value").nth(2)).to_have_text("91%")

    _set_slider(frame, "90")
    expect(frame.locator("body")).to_contain_text("Minimum accuracy: 90%")
    expect(frame.locator(".webcompy-stat-value").nth(0)).to_have_text("1")
    expect(frame.locator(".webcompy-stat-value").nth(1)).to_have_text("91.0%")
    expect(frame.locator(".webcompy-stat-value").nth(2)).to_have_text("91%")

    source_block = page.locator(".demo-display-root pre.code-block").first
    expect(source_block).to_be_visible()
    expect(source_block).to_contain_text("ExperimentStep1App")

    _assert_theme_contrast(
        page,
        frame,
        "#webcompy-app button, #webcompy-app h1, #webcompy-app h2, #webcompy-app p, #webcompy-app label, "
        "#webcompy-app .webcompy-stat-label, #webcompy-app .webcompy-stat-value",
        '#webcompy-app input[type="range"]',
    )

    assert [m for m in docs_console_messages if "Hydration mismatches detected" in m.text] == []
    assert page.locator(".py-error").count() == 0
    assert failed_requests == []


def test_guides_flow_step2_tables_and_charts(page, docs_page_on, docs_console_messages, assert_no_console_errors):
    failed_requests = _track_failed_requests(page)

    docs_page_on("/documents/guides/flow-tables-and-charts")
    assert page.title() == "Flow Step 2 — Tables & Charts - WebComPy Docs"
    expect(page.get_by_role("heading", name="Flow Step 2 — Tables & Charts", level=1)).to_be_visible()
    expect(page.locator(".docs-toc a").first).to_be_visible()
    expect(page.locator(".docs-pager-prev a")).to_have_text("Flow Step 1: Layout & Metrics")
    expect(page.locator(".docs-pager-next a")).to_have_text("Flow Step 3: Forms & Editing")

    frame = _wait_for_demo_iframe(page, "flow_tutorial/step2")
    expect(frame.locator("body")).to_contain_text("Selected run: none")

    frame.locator('input[aria-label="Select row"]').first.check()
    expect(frame.locator("body")).to_contain_text("Selected run: run-01")
    expect(frame.locator("body")).not_to_contain_text("Selected run: none")

    _assert_theme_contrast(
        page,
        frame,
        "#webcompy-app button, #webcompy-app h1, #webcompy-app h2, #webcompy-app p, #webcompy-app label, "
        "#webcompy-app th, #webcompy-app td, #webcompy-app .webcompy-stat-label, #webcompy-app .webcompy-stat-value",
        '#webcompy-app input[type="range"], #webcompy-app input[type="checkbox"]',
    )

    frame.get_by_role("tab", name="Charts").click()
    expect(frame.locator('svg[aria-label="Accuracy by run"]')).to_be_visible()
    expect(frame.locator('svg[aria-label="Latency by run"]')).to_be_visible()
    assert frame.locator("svg").count() >= 2

    source_block = page.locator(".demo-display-root pre.code-block").first
    expect(source_block).to_be_visible()
    expect(source_block).to_contain_text("ExperimentStep2App")

    assert [m for m in docs_console_messages if "Hydration mismatches detected" in m.text] == []
    assert page.locator(".py-error").count() == 0
    assert failed_requests == []


def test_guides_flow_step3_forms_and_editing(page, docs_page_on, docs_console_messages, assert_no_console_errors):
    failed_requests = _track_failed_requests(page)

    docs_page_on("/documents/guides/flow-forms-and-editing")
    assert page.title() == "Flow Step 3 — Forms & Editing - WebComPy Docs"
    expect(page.get_by_role("heading", name="Flow Step 3 — Forms & Editing", level=1)).to_be_visible()
    expect(page.locator(".docs-toc a").first).to_be_visible()
    expect(page.locator(".docs-pager-prev a")).to_have_text("Flow Step 2: Tables & Charts")
    expect(page.locator(".docs-pager-next a")).to_have_text("Flow Step 4: Custom Components & Deploy")

    frame = _wait_for_demo_iframe(page, "flow_tutorial/step3")
    expect(frame.locator("body")).to_contain_text("No edits applied yet")
    expect(frame.locator("body")).not_to_contain_text("run-03 (Vision): 96%")
    expect(frame.locator(".webcompy-stat-value").nth(0)).to_have_text("4")
    expect(frame.locator(".webcompy-stat-value").nth(1)).to_have_text("88.8%")
    expect(frame.locator(".webcompy-stat-value").nth(2)).to_have_text("94%")

    accuracy_input = frame.locator("tr", has_text="run-03").locator('input[type="number"]').first
    accuracy_input.fill("96")
    accuracy_input.blur()
    expect(frame.get_by_role("alert").filter(has_text="Unapplied parameter edits")).to_be_visible()
    expect(frame.locator("body")).not_to_contain_text("run-03 (Vision): 96%")
    expect(frame.locator(".webcompy-stat-value").nth(0)).to_have_text("4")
    expect(frame.locator(".webcompy-stat-value").nth(1)).to_have_text("88.8%")
    expect(frame.locator(".webcompy-stat-value").nth(2)).to_have_text("94%")

    frame.get_by_role("button", name="Apply Parameters").click()
    expect(frame.locator("body")).to_contain_text("Applied: family=All, minimum accuracy 80%")
    expect(frame.get_by_role("alert").filter(has_text="Unapplied parameter edits")).not_to_be_visible()
    expect(frame.locator("body")).to_contain_text("run-03 (Vision): 96%")
    expect(frame.locator(".webcompy-stat-value").nth(0)).to_have_text("5")
    expect(frame.locator(".webcompy-stat-value").nth(1)).to_have_text("90.2%")
    expect(frame.locator(".webcompy-stat-value").nth(2)).to_have_text("96%")

    _set_slider(frame, "90")
    expect(frame.get_by_role("alert").filter(has_text="Unapplied parameter edits")).to_be_visible()
    expect(frame.locator(".webcompy-stat-value").nth(0)).to_have_text("5")

    _assert_theme_contrast(
        page,
        frame,
        "#webcompy-app button, #webcompy-app h1, #webcompy-app h2, #webcompy-app p, #webcompy-app label, "
        '#webcompy-app input[type="number"], #webcompy-app .webcompy-stat-label, '
        '#webcompy-app .webcompy-stat-value, #webcompy-app [role="alert"]',
        '#webcompy-app input[type="range"], #webcompy-app input[type="checkbox"]',
    )

    frame.get_by_role("button", name="Apply Parameters").click()
    expect(frame.locator("body")).to_contain_text("Applied: family=All, minimum accuracy 90%")
    expect(frame.get_by_role("alert").filter(has_text="Unapplied parameter edits")).not_to_be_visible()
    expect(frame.locator(".webcompy-stat-value").nth(0)).to_have_text("3")
    expect(frame.locator(".webcompy-stat-value").nth(1)).to_have_text("93.7%")
    expect(frame.locator(".webcompy-stat-value").nth(2)).to_have_text("96%")
    expect(frame.locator("body")).to_contain_text("run-05 (NLP): 94%")
    expect(frame.locator("body")).to_contain_text("run-03 (Vision): 96%")
    expect(frame.locator("body")).not_to_contain_text("run-01 (Vision): 82%")

    source_block = page.locator(".demo-display-root pre.code-block").first
    expect(source_block).to_be_visible()
    expect(source_block).to_contain_text("ExperimentStep3App")

    assert [m for m in docs_console_messages if "Hydration mismatches detected" in m.text] == []
    assert page.locator(".py-error").count() == 0
    assert failed_requests == []


def test_guides_flow_step4_custom_components_and_deploy(
    page, docs_page_on, docs_console_messages, assert_no_console_errors
):
    failed_requests = _track_failed_requests(page)

    docs_page_on("/documents/guides/flow-custom-components-and-deploy")
    assert page.title() == "Flow Step 4 — Custom Components & Deploy - WebComPy Docs"
    expect(page.get_by_role("heading", name="Flow Step 4 — Custom Components & Deploy", level=1)).to_be_visible()
    expect(page.locator(".docs-toc a").first).to_be_visible()
    expect(page.locator(".docs-pager-prev a")).to_have_text("Flow Step 3: Forms & Editing")
    expect(page.locator(".docs-pager-next a")).to_have_text("Components")

    frame = _wait_for_demo_iframe(page, "flow_tutorial/step4")
    expect(frame.locator(".run-health-badge")).to_be_visible()
    expect(frame.locator(".run-health-badge")).to_have_text("Target met")

    _set_slider(frame, "95")
    frame.get_by_role("button", name="Apply Parameters").click()
    expect(frame.locator(".run-health-badge")).to_have_text("Below target")

    _set_slider(frame, "80")
    frame.get_by_role("button", name="Apply Parameters").click()
    expect(frame.locator(".run-health-badge")).to_have_text("Target met")

    source_block = page.locator(".demo-display-root pre.code-block").first
    expect(source_block).to_be_visible()
    expect(source_block).to_contain_text("ExperimentStep4App")
    expect(source_block).to_contain_text("RunHealthBadge")

    _assert_theme_contrast(
        page,
        frame,
        "#webcompy-app button, #webcompy-app h1, #webcompy-app h2, #webcompy-app p, #webcompy-app label, "
        "#webcompy-app .webcompy-stat-label, #webcompy-app .webcompy-stat-value, #webcompy-app .run-health-badge",
        '#webcompy-app input[type="range"], #webcompy-app input[type="checkbox"]',
        required_cls="run-health-badge",
    )

    assert [m for m in docs_console_messages if "Hydration mismatches detected" in m.text] == []
    assert page.locator(".py-error").count() == 0
    assert failed_requests == []
