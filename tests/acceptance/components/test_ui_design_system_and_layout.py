"""Acceptance tests for 2nd-gen design tokens, theme presets, layout.css, and UI primitives."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

import webcompy.ui as ui
import webcompy.ui.components as ui_components
import webcompy.ui.headless as ui_headless
from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope, inject
from webcompy.elements import raw as html
from webcompy.ports import DOM_PORT_KEY
from webcompy.signal import Signal, use_state
from webcompy.ui.theme import THEME_KEY, Theme, ThemeManager
from webcompy.ui.tokens import Tokens
from webcompy_testing import (
    TestRenderer,
    VirtualDOMEvent,
    create_test_app,
    render_app_html,
)

_STYLES_DIR = Path(__file__).resolve().parents[3] / "packages" / "webcompy" / "src" / "webcompy" / "ui" / "_styles"

_ALL_COMPONENTS = (
    "AppShell",
    "Avatar",
    "Button",
    "ButtonGroup",
    "Code",
    "Container",
    "Divider",
    "Grid",
    "Heading",
    "IconButton",
    "Kbd",
    "Sidebar",
    "Stack",
    "Text",
    "ThemeSwitch",
)

_EXPECTED_Z_TOKENS = (
    "--z-base",
    "--z-dropdown",
    "--z-sticky",
    "--z-overlay",
    "--z-modal",
    "--z-popover",
    "--z-toast",
    "--z-tooltip",
)


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if predicate(current):
            found.append(current)
        if hasattr(current, "childNodes"):
            for i in range(current.childNodes.length - 1, -1, -1):
                child = current.childNodes[i]
                if child is not None and hasattr(child, "childNodes"):
                    stack.append(child)
    return found


def _by_tag(root: Any, tag: str) -> list[Any]:
    upper = tag.upper()
    return _find_all(root, lambda n: getattr(n, "nodeName", "") == upper)


def _by_role(root: Any, role: str) -> list[Any]:
    return _find_all(root, lambda n: hasattr(n, "getAttribute") and n.getAttribute("role") == role)


def _parse_css_vars(css_text: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for match in re.finditer(r"(--[a-zA-Z0-9-]+)\s*:\s*([^;!}]+)", css_text):
        result[match.group(1)] = match.group(2).strip()
    return result


def _hex_to_rgb(value: str) -> tuple[float, float, float]:
    hex_str = value.strip().lstrip("#")
    if len(hex_str) == 3:
        hex_str = "".join(ch * 2 for ch in hex_str)
    r = int(hex_str[0:2], 16) / 255.0
    g = int(hex_str[2:4], 16) / 255.0
    b = int(hex_str[4:6], 16) / 255.0
    return r, g, b


def _relative_luminance(hex_color: str) -> float:
    def _channel(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = _hex_to_rgb(hex_color)
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def _contrast_ratio(fg: str, bg: str) -> float:
    l1 = _relative_luminance(fg)
    l2 = _relative_luminance(bg)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def _collect_token_vars(tokens_cls: type[Any]) -> set[str]:
    names: set[str] = set()
    for ns_name in ("color", "space", "radius", "shadow", "font", "z", "control", "chart", "syntax"):
        ns = getattr(tokens_cls, ns_name)
        for attr_name in dir(ns):
            if attr_name.startswith("_"):
                continue
            val = getattr(ns, attr_name)
            if isinstance(val, str):
                match = re.fullmatch(r"var\((--[a-zA-Z0-9-]+)\)", val)
                assert match is not None, f"Tokens.{ns_name}.{attr_name} has unexpected value: {val!r}"
                names.add(match.group(1))
    return names


@pytest.mark.spec("TEST-TOKENS-006")
def test_semantic_tokens_and_python_accessor_parity() -> None:
    tokens_css = (_STYLES_DIR / "tokens.css").read_text(encoding="utf-8")
    css_vars = _parse_css_vars(tokens_css)
    python_vars = _collect_token_vars(Tokens)
    assert python_vars == set(css_vars)
    for z_name in _EXPECTED_Z_TOKENS:
        assert z_name in css_vars
        assert z_name in python_vars

    for status in ("info", "success", "warning", "danger"):
        fg = css_vars[f"--color-{status}-fg"]
        subtle = css_vars[f"--color-{status}-subtle"]
        assert _contrast_ratio(fg, subtle) >= 4.5, f"{status} contrast below 4.5:1"

    probe = subprocess.run(
        [sys.executable, "-c", "import sys, webcompy.ui; print('webcompy.ui.tokens' in sys.modules)"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert probe.stdout.strip() == "False"


@pytest.mark.spec("TEST-THEME-009")
def test_theme_presets_density_modes_and_wcag_contrast() -> None:
    base_tokens = _parse_css_vars((_STYLES_DIR / "tokens.css").read_text(encoding="utf-8"))

    class Sink:
        def __init__(self) -> None:
            self.styles: list[Any] = []

        def append_style(self, style: Any) -> None:
            self.styles.append(style)

    def _render(theme: Theme, preset: Any, density: Any) -> str:
        sink: Any = Sink()
        mgr = ThemeManager(sink, sink, theme, preset=preset, density=density)
        mgr.register_style()
        return "\n".join(s.value if hasattr(s, "value") else str(s) for s in sink.styles)

    with pytest.raises(ValueError):
        sink_err: Any = Sink()
        bad_preset: Any = "nonexistent-preset"
        ThemeManager(sink_err, sink_err, Theme.LIGHT, preset=bad_preset)
    with pytest.raises(ValueError):
        sink_err2: Any = Sink()
        bad_density: Any = "nonexistent-density"
        ThemeManager(sink_err2, sink_err2, Theme.LIGHT, density=bad_density)

    default_light = _render(Theme.LIGHT, "default", "comfortable")
    assert "color-scheme: light;" in default_light
    assert "data-theme" not in default_light

    default_system = _render(Theme.SYSTEM, "default", "comfortable")
    assert "color-scheme: light;" not in default_system
    assert "@media (prefers-color-scheme: dark)" in default_system

    for preset in ("default", "slate", "scientific"):
        light_css = _render(Theme.LIGHT, preset, "comfortable")
        dark_css = _render(Theme.DARK, preset, "comfortable")
        system_css = _render(Theme.SYSTEM, preset, "compact")

        assert "data-theme" not in light_css
        assert "data-theme" not in dark_css
        assert "color-scheme: light;" not in system_css
        assert "@media (prefers-color-scheme: dark)" in system_css

        light_map = {**base_tokens, **_parse_css_vars(light_css)}
        dark_map = {**base_tokens, **_parse_css_vars(dark_css)}

        for label, tokens in (("light", light_map), ("dark", dark_map)):
            text_pairs = (
                ("--color-fg", "--color-bg"),
                ("--color-fg", "--color-bg-card"),
                ("--color-fg-muted", "--color-bg"),
                ("--color-link", "--color-bg"),
                ("--color-on-accent", "--color-accent"),
                ("--tok-comment", "--color-bg-code"),
                ("--color-info-fg", "--color-info-subtle"),
                ("--color-success-fg", "--color-success-subtle"),
                ("--color-warning-fg", "--color-warning-subtle"),
                ("--color-danger-fg", "--color-danger-subtle"),
            )
            for fg_key, bg_key in text_pairs:
                ratio = _contrast_ratio(tokens[fg_key], tokens[bg_key])
                assert ratio >= 4.5, f"{preset}/{label} {fg_key} vs {bg_key}: {ratio:.2f}:1"
            for bg_key in ("--color-bg", "--color-bg-card"):
                ratio = _contrast_ratio(tokens["--color-focus-ring"], tokens[bg_key])
                assert ratio >= 3.0, f"{preset}/{label} focus vs {bg_key}: {ratio:.2f}:1"


@pytest.mark.spec("TEST-UILAYOUT-001")
def test_layout_css_delivery_and_single_file_inlining() -> None:
    @define_component(custom_element_name="acc-uilayout-001")
    def Root(_context: ComponentContext[None]) -> Any:
        return html.DIV({}, "layout")

    app = create_test_app(root_component=Root, base_url="/")

    index_css = (_STYLES_DIR / "index.css").read_text(encoding="utf-8")
    assert "@layer reset, tokens, layout, components, prose, app;" in index_css
    assert '@import url("./layout.css");' in index_css
    assert "prose.css" not in index_css

    layout_css = (_STYLES_DIR / "layout.css").read_text(encoding="utf-8")
    assert "@layer layout" in layout_css

    single_html = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        single_file=True,
        app_package_files={"test_pkg-0.0.0-py3-none-any.whl": (b"PK\x03\x04app", "application/zip")},
    )
    assert "@layer layout" in single_html
    assert '@import url("./layout.css");' not in single_html
    assert "prose.css" not in single_html


@pytest.mark.spec("TEST-UILAYOUT-002")
def test_app_shell_and_sidebar_navigation_and_drawer_escape() -> None:
    @define_component(custom_element_name="acc-uilayout-002-shell")
    def ShellPage(_context: ComponentContext[None]) -> Any:
        return ui.AppShell({}, slots={"main": lambda: html.SPAN({}, "ONLYMAIN")})

    with TestRenderer.render(ShellPage) as result:
        body = result.body_node
        assert body is not None
        assert "ONLYMAIN" in result.to_html()
        assert _by_tag(body, "header") == []
        assert _by_tag(body, "aside") == []

    toggles: list[bool] = []
    collapsed_holder: dict[str, Signal[bool]] = {}
    dom_holder: dict[str, Any] = {}

    @define_component(custom_element_name="acc-uilayout-002-sidebar")
    def SidebarPage(_context: ComponentContext[None]) -> Any:
        dom_holder["dom"] = inject(DOM_PORT_KEY)
        sig = use_state(lambda: False)
        collapsed_holder["sig"] = sig
        return ui.Sidebar(
            {
                "collapsed": sig,
                "drawer_mode": True,
                "on_toggle": toggles.append,
                "aria_label": "Primary navigation",
            },
            slots={"default": lambda: html.SPAN({}, "NAV")},
        )

    with TestRenderer.render(SidebarPage) as result:
        body = result.body_node
        assert body is not None
        toggles_found = _find_all(
            body, lambda n: hasattr(n, "getAttribute") and n.getAttribute("aria-expanded") is not None
        )
        assert len(toggles_found) == 1
        toggle_btn = toggles_found[0]
        controls_id = toggle_btn.getAttribute("aria-controls")
        assert controls_id
        assert len(_find_all(body, lambda n: hasattr(n, "getAttribute") and n.getAttribute("id") == controls_id)) == 1
        assert toggle_btn.getAttribute("aria-expanded") == "true"

        toggle_btn.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
        assert collapsed_holder["sig"].value is True
        assert toggle_btn.getAttribute("aria-expanded") == "false"
        assert toggles == [True]

        toggle_btn.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
        assert collapsed_holder["sig"].value is False
        assert toggle_btn.getAttribute("aria-expanded") == "true"

        dom_holder["dom"].dispatch_document_event("keydown", {"key": "Escape"})
        assert collapsed_holder["sig"].value is True
        assert toggle_btn.getAttribute("aria-expanded") == "false"


@pytest.mark.spec("TEST-UILAYOUT-003")
def test_container_stack_grid_and_divider_primitives() -> None:
    @define_component(custom_element_name="acc-uilayout-003")
    def Page(_context: ComponentContext[None]) -> Any:
        return html.DIV(
            {},
            ui.Container({"size": "md"}, slots={"default": lambda: "C"}),
            ui.Stack({"direction": "horizontal", "gap": "2"}, slots={"default": lambda: "S"}),
            ui.Grid({"columns": 3, "gap": "4"}, slots={"default": lambda: "G"}),
            ui.Divider({"orientation": "vertical"}),
        )

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        seps = _by_role(body, "separator")
        assert len(seps) == 1
        assert seps[0].getAttribute("aria-orientation") == "vertical"

    container_bad: Any = {"size": "invalid"}
    divider_bad: Any = {"orientation": "diagonal"}
    for invalid_fn in (
        lambda: ui.Container(container_bad),
        lambda: ui.Grid({"columns": 0}),
        lambda: ui.Divider(divider_bad),
    ):

        @define_component(custom_element_name=f"acc-uilayout-003-err-{abs(hash(invalid_fn)) % 100000}")
        def ErrPage(_context: ComponentContext[None], fn: Any = invalid_fn) -> Any:
            return fn()

        with pytest.raises(ValueError), TestRenderer.render(ErrPage):
            pass


@pytest.mark.spec("TEST-UILAYOUT-004")
def test_typography_primitives_heading_text_code_kbd() -> None:
    @define_component(custom_element_name="acc-uilayout-004")
    def Page(_context: ComponentContext[None]) -> Any:
        return html.DIV(
            {},
            *(ui.Heading({"level": level}, slots={"default": lambda n=level: f"H{n}"}) for level in range(1, 7)),
            ui.Text({"variant": "muted"}, slots={"default": lambda: "M"}),
            ui.Code({}, slots={"default": lambda: "x = 1"}),
            ui.Kbd({}, slots={"default": lambda: "Ctrl"}),
        )

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        for level in range(1, 7):
            assert len(_by_tag(body, f"h{level}")) == 1
        assert len(_by_tag(body, "code")) == 1
        assert len(_by_tag(body, "kbd")) == 1

    text_bad: Any = {"variant": "unknown"}
    for bad_call in (
        lambda: ui.Heading({"level": 0}),
        lambda: ui.Heading({"level": 7}),
        lambda: ui.Heading({"level": True}),
        lambda: ui.Text(text_bad),
    ):

        @define_component(custom_element_name=f"acc-uilayout-004-err-{abs(hash(bad_call)) % 100000}")
        def ErrPage(_context: ComponentContext[None], fn: Any = bad_call) -> Any:
            return fn()

        with pytest.raises(ValueError), TestRenderer.render(ErrPage):
            pass


@pytest.mark.spec("TEST-UILAYOUT-005")
def test_avatar_initials_and_image_error_fallback() -> None:
    @define_component(custom_element_name="acc-uilayout-005")
    def Page(_context: ComponentContext[None]) -> Any:
        return html.DIV(
            {},
            ui.Avatar({"name": "  Ada   Lovelace  "}),
            ui.Avatar({"name": "Ada"}),
            ui.Avatar({"name": "A"}),
            ui.Avatar({"name": "   "}),
            ui.Avatar({"name": "Grace Hopper", "src": "https://example.com/grace.png"}),
        )

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        text_content = result.to_html()
        for expected in ("AL", "AD", "A", "?"):
            assert expected in text_content
        imgs = _by_tag(body, "img")
        assert len(imgs) == 1
        imgs[0].dispatchEvent(VirtualDOMEvent("error", bubbles=False, cancelable=False))
        assert "GH" in result.to_html()


@pytest.mark.spec("TEST-UILAYOUT-006")
def test_button_icon_button_and_button_group() -> None:
    clicks: list[str] = []
    blocked: list[str] = []

    @define_component(custom_element_name="acc-uilayout-006")
    def Page(_context: ComponentContext[None]) -> Any:
        group_slots: Any = {
            "default": lambda: [
                ui.Button({"on_click": lambda _e: clicks.append("btn")}, slots={"default": lambda: "Go"}),
                ui.Button(
                    {"disabled": True, "on_click": lambda _e: blocked.append("btn-disabled")},
                    slots={"default": lambda: "Off"},
                ),
                ui.Button(
                    {"loading": True, "on_click": lambda _e: blocked.append("btn-loading")},
                    slots={"default": lambda: "Wait"},
                ),
                ui.IconButton(
                    {"aria_label": "Icon go", "on_click": lambda _e: clicks.append("icon")},
                    slots={"default": lambda: "+"},
                ),
                ui.IconButton(
                    {
                        "aria_label": "Icon loading",
                        "loading": True,
                        "on_click": lambda _e: blocked.append("icon-loading"),
                    },
                    slots={"default": lambda: "x"},
                ),
            ]
        }
        return ui.ButtonGroup({}, slots=group_slots)

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        assert len(_by_role(body, "group")) == 1
        buttons = _by_tag(body, "button")
        assert len(buttons) == 5
        assert all(btn.getAttribute("type") == "button" for btn in buttons)
        assert buttons[2].getAttribute("aria-busy") == "true"
        assert buttons[4].getAttribute("aria-busy") == "true"
        for btn in buttons:
            btn.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
        assert clicks == ["btn", "icon"]
        assert blocked == []


@pytest.mark.spec("TEST-UILAYOUT-007")
def test_theme_switch_toggle_and_cycle_modes() -> None:
    class Sink:
        def append_style(self, _style: Any) -> None:
            pass

    sink: Any = Sink()
    manager = ThemeManager(sink, sink, Theme.LIGHT, preset="default", density="comfortable")
    parent_scope = DIScope()
    parent_scope.provide(THEME_KEY, manager)

    @define_component(custom_element_name="acc-uilayout-007")
    def Page(_context: ComponentContext[None]) -> Any:
        return html.DIV(
            {},
            ui.ThemeSwitch({"mode": "toggle"}),
            ui.ThemeSwitch({"mode": "cycle"}),
        )

    with TestRenderer.render(Page, parent_scope=parent_scope) as result:
        body = result.body_node
        assert body is not None
        buttons = _by_tag(body, "button")
        assert len(buttons) == 2
        assert "data-theme" not in result.to_html()

        buttons[0].dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
        assert manager.value is Theme.DARK
        buttons[0].dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
        assert manager.value is Theme.LIGHT

        buttons[1].dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
        assert manager.value is Theme.DARK
        buttons[1].dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
        assert manager.value is Theme.SYSTEM
        buttons[1].dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
        assert manager.value is Theme.LIGHT
        assert "data-theme" not in result.to_html()


@pytest.mark.spec("TEST-UILAYOUT-008")
def test_api_validation_cls_ordering_and_three_namespace_parity() -> None:
    for name in _ALL_COMPONENTS:
        assert getattr(ui, name) is getattr(ui_components, name)
        assert callable(getattr(ui_headless, name))

    @define_component(custom_element_name="acc-uilayout-008-cls")
    def ClsPage(_context: ComponentContext[None]) -> Any:
        return ui.Button({"cls": "custom-extra"}, slots={"default": lambda: "Click"})

    with TestRenderer.render(ClsPage) as result:
        body = result.body_node
        assert body is not None
        btn = _by_tag(body, "button")[0]
        classes = (btn.getAttribute("class") or "").split()
        assert classes[-1] == "custom-extra"
        assert len(classes) >= 2

    for name in _ALL_COMPONENTS:
        comp = getattr(ui, name)

        @define_component(custom_element_name=f"acc-uilayout-008-leg-{name.lower()}")
        def LegacyPage(_context: ComponentContext[None], c: Any = comp) -> Any:
            return c({"class_name": "legacy"})

        with pytest.raises(TypeError), TestRenderer.render(LegacyPage):
            pass

    bad_variant: Any = {"variant": "bad"}
    bad_size: Any = {"size": "bad"}
    for exc_type, bad_call in (
        (ValueError, lambda: ui.IconButton({"aria_label": "   "})),
        (ValueError, lambda: ui.Button(bad_variant)),
        (ValueError, lambda: ui.Button(bad_size)),
        (LookupError, lambda: ui.ThemeSwitch({})),
    ):

        @define_component(custom_element_name=f"acc-uilayout-008-err-{abs(hash(bad_call)) % 100000}")
        def ErrPage(_context: ComponentContext[None], fn: Any = bad_call) -> Any:
            return fn()

        with pytest.raises(exc_type), TestRenderer.render(ErrPage):
            pass
