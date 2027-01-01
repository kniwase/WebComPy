from __future__ import annotations

import ast
import asyncio
import importlib
import sys
from pathlib import Path
from typing import Any, cast

import pytest

import webcompy.ui.components as ui_components
from docs_app.docs_manifest import DOCS_SECTIONS, DocsPageEntry, validate_manifest
from webcompy.components import ComponentGenerator
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy_server.ports import VirtualDOMEvent, VirtualDOMNode
from webcompy_testing import TestRenderer, mock_app_run
from webcompy_testing import TestRendererResult as RendererResult

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_APP_DIR = REPO_ROOT / "docs_app"

DEMO_APP_PATHS: list[Path] = [
    DOCS_APP_DIR / "static" / "_demos" / "ui_analytics_workbench" / "app.py",
    DOCS_APP_DIR / "static" / "_demos" / "ui_streaming_chat" / "app.py",
]

SHOWCASE_DEMOS: dict[str, tuple[str, str]] = {
    "docs_app.pages.document.ui_primitives": ("SpinnerShowcase", "Buttons"),
    "docs_app.pages.document.ui_layout": ("LayoutDemo", "Container size: md"),
    "docs_app.pages.document.ui_overlay": ("OverlayDemo", "Tooltip placement: bottom"),
    "docs_app.pages.document.ui_disclosure": ("DisclosureDemo", "No feedback recorded yet."),
    "docs_app.pages.document.ui_inputs": ("InputsDemo", "Basic Controls"),
    "docs_app.pages.document.ui_navigation": ("NavigationDemo", "Showing items 1-8 of 96"),
    "docs_app.pages.document.ui_data": ("DataDemo", "Editor rows: 3"),
    "docs_app.pages.document.ui_charts_and_science": ("ChartsAndScienceDemo", "LineChart"),
    "docs_app.pages.document.ui_media_and_chat": ("MediaAndChatDemo", "AudioPlayer"),
}


@pytest.fixture(autouse=True)
def _add_docs_app_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(DOCS_APP_DIR), *sys.path])


def _ui_components_pages() -> list[DocsPageEntry]:
    section = next(section for section in DOCS_SECTIONS if section["title"] == "UI Components")
    return section["pages"]


def _showcase_module_paths() -> list[str]:
    return [page["component"].split(":")[0] for page in _ui_components_pages()]


def _showcase_file_paths() -> list[Path]:
    return [REPO_ROOT.joinpath(*module_path.split(".")).with_suffix(".py") for module_path in _showcase_module_paths()]


def _expected_ui_components() -> set[str]:
    return {
        name for name in ui_components.__all__ if isinstance(getattr(ui_components, name, None), ComponentGenerator)
    }


def _imported_and_used_ui_components(tree: ast.Module) -> tuple[set[str], set[str]]:
    aliases: dict[str, str] = {}
    used_local_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in {"webcompy.ui", "webcompy.ui.components"}:
            for alias in node.names:
                aliases[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            used_local_names.add(node.func.id)
        elif isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
            used_local_names.add(node.value.id)
    used = {aliases[name] for name in used_local_names if name in aliases}
    return set(aliases.values()), used


def _raw_import_violations(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    violations: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.module == "webcompy.elements.raw" or (
                node.module == "webcompy.elements" and any(alias.name == "raw" for alias in node.names)
            ):
                violations.append(f"{path}:{node.lineno}")
        elif isinstance(node, ast.Import) and any(
            alias.name == "webcompy.elements.raw" or alias.name.startswith("webcompy.elements.raw.")
            for alias in node.names
        ):
            violations.append(f"{path}:{node.lineno}")
    return violations


def _demo_component(module_path: str, symbol: str) -> ComponentGenerator:
    return cast("ComponentGenerator", getattr(importlib.import_module(module_path), symbol))


def _button_by_text(result: RendererResult, text: str) -> VirtualDOMNode:
    for node in result.query_selector_all("button"):
        if (node.textContent or "").strip() == text:
            return node
    raise AssertionError(f"No button with text {text!r}")


def _button_by_aria_label(result: RendererResult, label: str) -> VirtualDOMNode:
    for node in result.query_selector_all("button"):
        if node.getAttribute("aria-label") == label:
            return node
    raise AssertionError(f"No button with aria-label {label!r}")


def _click(node: VirtualDOMNode) -> None:
    node.dispatchEvent(VirtualDOMEvent("click"))


def test_ui_components_export_at_least_84_generators() -> None:
    assert len(_expected_ui_components()) >= 84


def test_ui_components_section_has_nine_showcase_pages() -> None:
    paths = _showcase_file_paths()
    assert len(paths) == 9
    assert "ui_headless_contract" not in {path.stem for path in paths}
    for path in paths:
        assert path.is_file(), f"Showcase page module is missing: {path}"


def test_every_ui_component_is_imported_and_used_in_showcase_pages() -> None:
    expected = _expected_ui_components()
    imported: set[str] = set()
    used: set[str] = set()
    for path in _showcase_file_paths():
        file_imported, file_used = _imported_and_used_ui_components(ast.parse(path.read_text(encoding="utf-8")))
        imported.update(file_imported)
        used.update(file_used)
    assert sorted(expected - imported) == []
    assert sorted(expected - used) == []


def test_showcase_pages_and_new_demo_apps_do_not_import_raw_elements() -> None:
    violations: list[str] = []
    for path in [*_showcase_file_paths(), *DEMO_APP_PATHS]:
        violations.extend(_raw_import_violations(path))
    assert violations == []


def test_validate_manifest_passes() -> None:
    validate_manifest(DOCS_SECTIONS)


def test_docs_markdown_contains_no_legacy_ui_paths() -> None:
    legacy_paths = [
        "/documents/basic/ui-primitives",
        "/documents/basic/overlay",
        "/documents/basic/disclosure",
    ]
    offenders: list[str] = []
    for path in sorted((DOCS_APP_DIR / "documents").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for legacy_path in legacy_paths:
            if legacy_path in text:
                offenders.append(f"{path}: {legacy_path}")
    assert offenders == []


def test_redirects_contain_all_six_legacy_301_rules() -> None:
    lines = {
        line.strip()
        for line in (DOCS_APP_DIR / "static" / "_redirects").read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    expected = {
        "/documents/basic/ui-primitives /documents/ui/primitives 301",
        "/documents/basic/ui-primitives/ /documents/ui/primitives 301",
        "/documents/basic/overlay /documents/ui/overlay 301",
        "/documents/basic/overlay/ /documents/ui/overlay 301",
        "/documents/basic/disclosure /documents/ui/disclosure 301",
        "/documents/basic/disclosure/ /documents/ui/disclosure 301",
    }
    assert expected <= lines


def test_headers_define_ui_css_cache_rule() -> None:
    headers_text = (DOCS_APP_DIR / "static" / "_headers").read_text(encoding="utf-8")
    lines = headers_text.splitlines()
    assert "/_webcompy-ui/index.css" not in headers_text
    for prefix in ("/_webcompy-ui/*", "/_webcompy-static/*"):
        path_index = lines.index(prefix)
        following = [line.strip() for line in lines[path_index + 1 :] if line.strip()]
        assert following[:1] == [
            "Cache-Control: public, max-age=31536000, immutable",
        ]


def test_standard_html_registers_new_ui_demos() -> None:
    shell_html = (DOCS_APP_DIR / "static" / "_demos" / "standard.html").read_text(encoding="utf-8")
    assert "ui_analytics_workbench: []" in shell_html
    assert "ui_streaming_chat: []" in shell_html


def test_media_assets_exist_and_are_non_empty() -> None:
    for relative_path in ("media/video-poster.svg", "media/sample-captions.vtt"):
        asset = DOCS_APP_DIR / "static" / relative_path
        assert asset.is_file(), f"Missing media asset: {asset}"
        assert asset.stat().st_size > 0, f"Empty media asset: {asset}"


def test_showcase_demo_map_matches_ui_components_section() -> None:
    assert set(SHOWCASE_DEMOS) == set(_showcase_module_paths())


@pytest.mark.parametrize(
    ("module_path", "symbol", "marker"),
    [(module_path, symbol, marker) for module_path, (symbol, marker) in SHOWCASE_DEMOS.items()],
)
def test_showcase_demo_renders(module_path: str, symbol: str, marker: str) -> None:
    with mock_app_run():
        component = _demo_component(module_path, symbol)
        with TestRenderer.render(component) as result:
            html = result.to_html()
            assert html
            assert marker in html


def test_analytics_workbench_initial_kpis_render() -> None:
    with mock_app_run():
        component = _demo_component("static._demos.ui_analytics_workbench.app", "AnalyticsWorkbenchDemo")
        with TestRenderer.render(component) as result:
            html = result.to_html()
            assert "Total Revenue" in html
            assert "$1,445" in html
            assert "Active Rows" in html
            assert "Showing 6 active of 8 filtered orders (of 8 total rows)" in html


def test_analytics_workbench_editing_amount_updates_total_revenue() -> None:
    with mock_app_run():
        component = _demo_component("static._demos.ui_analytics_workbench.app", "AnalyticsWorkbenchDemo")
        with TestRenderer.render(component) as result:
            assert "$1,445" in result.to_html()
            amount_inputs = [
                node for node in result.query_selector_all("input") if node.getAttribute("type") == "number"
            ]
            assert len(amount_inputs) == 8
            assert amount_inputs[0].getAttribute("value") == "120"
            amount_inputs[0].value = "200"
            amount_inputs[0].dispatchEvent(VirtualDOMEvent("input"))
            html = result.to_html()
            assert "$1,525" in html
            assert "$1,445" not in html


def test_analytics_workbench_add_row_increments_active_rows() -> None:
    with mock_app_run():
        component = _demo_component("static._demos.ui_analytics_workbench.app", "AnalyticsWorkbenchDemo")
        with TestRenderer.render(component) as result:
            assert "Showing 6 active of 8 filtered orders (of 8 total rows)" in result.to_html()
            _click(_button_by_text(result, "Add row"))
            html = result.to_html()
            assert "Showing 7 active of 9 filtered orders (of 9 total rows)" in html
            assert "$1,545" in html


def test_streaming_chat_initial_render() -> None:
    with mock_app_run():
        component = _demo_component("static._demos.ui_streaming_chat.app", "StreamingChatDemo")
        with TestRenderer.render(component) as result:
            html = result.to_html()
            assert "Streaming Chat Assistant" in html
            assert "Helpful: 0 | Needs work: 0" in html
            assert html.count("Copy response") == 1
            assert "Searching docs..." not in html


@pytest.mark.asyncio
async def test_streaming_chat_preset_streams_to_complete_with_copy_button() -> None:
    with mock_app_run():
        component = _demo_component("static._demos.ui_streaming_chat.app", "StreamingChatDemo")
        with TestRenderer.render(component) as result:
            _click(_button_by_text(result, "Reactive state example"))
            running_html = result.to_html()
            assert 'data-state="running"' in running_html
            assert "Searching docs..." in running_html
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            await asyncio.sleep(0)
            html = result.to_html()
            assert "Response ready" in html
            assert "reactive pattern" in html
            assert html.count("Copy response") == 2


@pytest.mark.asyncio
async def test_streaming_chat_stop_cancels_cleanly() -> None:
    with mock_app_run():
        component = _demo_component("static._demos.ui_streaming_chat.app", "StreamingChatDemo")
        with TestRenderer.render(component) as result:
            _click(_button_by_text(result, "Form validation snippet"))
            await asyncio.sleep(0)
            _click(_button_by_text(result, "Stop"))
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            await asyncio.sleep(0)
            html = result.to_html()
            assert "Streaming stopped." in html
            assert "Stopped" in html
            assert "Response ready" not in html


def test_streaming_chat_feedback_thumbs_updates_rating_summary() -> None:
    with mock_app_run():
        component = _demo_component("static._demos.ui_streaming_chat.app", "StreamingChatDemo")
        with TestRenderer.render(component) as result:
            assert "Helpful: 0 | Needs work: 0" in result.to_html()
            _click(_button_by_aria_label(result, "Thumbs up"))
            assert "Helpful: 1 | Needs work: 0" in result.to_html()


def test_navigation_pagination_page_button_updates_displayed_range() -> None:
    with mock_app_run():
        component = _demo_component("docs_app.pages.document.ui_navigation", "NavigationDemo")
        with TestRenderer.render(component) as result:
            assert "Showing items 1-8 of 96 — page 1 of 12" in result.to_html()
            _click(_button_by_aria_label(result, "Page 2"))
            assert "Showing items 9-16 of 96 — page 2 of 12" in result.to_html()


def test_disclosure_feedback_option_updates_readout() -> None:
    with mock_app_run():
        component = _demo_component("docs_app.pages.document.ui_disclosure", "DisclosureDemo")
        with TestRenderer.render(component) as result:
            assert "Thumbs selected: none" in result.to_html()
            assert "No feedback recorded yet." in result.to_html()
            _click(_button_by_text(result, "👍"))
            html = result.to_html()
            assert "Thumbs selected: 1" in html
            assert "Feedback recorded — thank you!" in html


def test_overlay_tooltip_and_popover_toggles_work() -> None:
    with mock_app_run():
        component = _demo_component("docs_app.pages.document.ui_overlay", "OverlayDemo")
        with TestRenderer.render(component) as result:
            assert "Tooltip placement: bottom" in result.to_html()
            _click(_button_by_text(result, "Top"))
            assert "Tooltip placement: top" in result.to_html()
            _click(_button_by_text(result, "Bottom"))
            assert "Tooltip placement: bottom" in result.to_html()
            popover_trigger = _button_by_text(result, "Open Popover")
            assert popover_trigger.getAttribute("aria-expanded") == "false"
            _click(popover_trigger)
            assert popover_trigger.getAttribute("aria-expanded") == "true"
            _click(popover_trigger)
            assert popover_trigger.getAttribute("aria-expanded") == "false"


def test_data_demo_empty_state_toggle_and_restore() -> None:
    with mock_app_run():
        component = _demo_component("docs_app.pages.document.ui_data", "DataDemo")
        with TestRenderer.render(component) as result:
            assert "Ada Lovelace — Admin" in result.to_html()
            assert "No records yet" not in result.to_html()
            _click(_button_by_text(result, "Clear sample rows"))
            empty_html = result.to_html()
            assert "No records yet" in empty_html
            assert "Ada Lovelace — Admin" not in empty_html
            _click(_button_by_text(result, "Restore sample data"))
            restored_html = result.to_html()
            assert "Ada Lovelace — Admin" in restored_html
            assert "No records yet" not in restored_html


@pytest.mark.asyncio
async def test_media_and_chat_stop_then_resubmit_keeps_new_reply_streaming() -> None:
    def _submit_via_enter(textarea: VirtualDOMNode, text: str) -> None:
        textarea.value = text
        textarea.dispatchEvent(VirtualDOMEvent("input"))
        enter_ev = VirtualDOMEvent("keydown", cancelable=True)
        cast("Any", enter_ev).key = "Enter"
        textarea.dispatchEvent(enter_ev)

    with mock_app_run():
        component = _demo_component("docs_app.pages.document.ui_media_and_chat", "MediaAndChatDemo")
        with TestRenderer.render(component) as result:
            textarea = result.query_selector("textarea")
            assert textarea is not None
            _submit_via_enter(textarea, "First prompt")
            await asyncio.sleep(0)
            _click(_button_by_text(result, "Stop"))
            _submit_via_enter(textarea, "Second prompt")
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            await asyncio.sleep(0)
            html = result.to_html()
            assert "Echoing locally (no network call): Second prompt" in html
            assert "This demo ends cleanly when streaming finishes." in html


@pytest.mark.asyncio
async def test_streaming_chat_mid_stream_stop_does_not_deadlock_drain() -> None:
    with mock_app_run():
        component = _demo_component("static._demos.ui_streaming_chat.app", "StreamingChatDemo")
        with TestRenderer.render(component) as result:
            scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            _click(_button_by_text(result, "Reactive state example"))
            drain_task = asyncio.create_task(scheduler.drain())
            await asyncio.sleep(0.05)
            _click(_button_by_text(result, "Stop"))
            await asyncio.wait_for(drain_task, timeout=2.5)
            html = result.to_html()
            assert "Streaming stopped." in html
            assert "Stopped" in html
