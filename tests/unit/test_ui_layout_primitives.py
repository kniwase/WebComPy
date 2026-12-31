"""Unit tests for layout stylesheet delivery and layout primitive components."""

from __future__ import annotations

import contextlib
import re
from pathlib import Path
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.elements import raw as html
from webcompy.ports._keys import DOM_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import use_state
from webcompy_testing import TestRenderer

STYLES_DIR = (
    Path(__file__).resolve().parent.parent.parent / "packages" / "webcompy" / "src" / "webcompy" / "ui" / "_styles"
)

_LAYOUT_COMPONENTS = ("AppShell", "Container", "Divider", "Grid", "Sidebar", "Stack")

_KEBAB_NAMES = {
    "AppShell": "app-shell",
    "Container": "container",
    "Divider": "divider",
    "Grid": "grid",
    "Sidebar": "sidebar",
    "Stack": "stack",
}


def _find_all(node: Any, predicate: Any) -> list[Any]:
    from webcompy_server.ports import VirtualDOMNode

    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if predicate(current):
            found.append(current)
        for i in range(current.childNodes.length - 1, -1, -1):
            child = current.childNodes[i]
            if isinstance(child, VirtualDOMNode):
                stack.append(child)
    return found


def _by_role(root: Any, role: str) -> list[Any]:
    return _find_all(root, lambda n: n.getAttribute("role") == role)


def _by_id(root: Any, element_id: str) -> list[Any]:
    return _find_all(root, lambda n: n.getAttribute("id") == element_id)


def _by_tag(root: Any, tag: str) -> list[Any]:
    return _find_all(root, lambda n: getattr(n, "nodeName", "") == tag)


def _by_class_substring(root: Any, fragment: str) -> list[Any]:
    return _find_all(root, lambda n: fragment in (n.getAttribute("class") or ""))


def _attrs_text(node: Any) -> str:
    names_fn = getattr(node, "getAttributeNames", None)
    if callable(names_fn):
        names = list(names_fn())
    else:
        names = [
            "class",
            "style",
            "data-size",
            "data-direction",
            "data-columns",
            "data-gap",
            "data-align",
            "data-justify",
        ]
    return " ".join(f"{name}={node.getAttribute(name) or ''}" for name in names)


def _click(node: Any) -> None:
    from webcompy_server.ports._virtual_dom import VirtualDOMEvent

    node.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))


def _toggle(root: Any) -> Any:
    toggles = _find_all(root, lambda n: n.getAttribute("aria-expanded") is not None)
    assert toggles, "expected an element carrying aria-expanded"
    return toggles[0]


def _active_element(result: Any) -> Any:
    host_port = result._scope.inject(HOST_PORT_KEY, default=None)
    if host_port is None:
        return None
    getter = host_port.create_js_global_getter(
        "document",
        wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
    )
    return getter()


def _render_html(component: Any, props: Any, slots: Any, page_name: str) -> str:
    @define_component(custom_element_name=page_name)
    def Page(context: ComponentContext[None]) -> Any:
        if slots is None:
            return component(props)
        return component(props, slots=slots)

    with TestRenderer.render(Page) as result:
        return result.to_html()


class TestUiLayout001Stylesheet:
    """Layout stylesheet cascade placement and in-process delivery."""

    def test_index_css_declares_layers_and_imports_layout_in_order(self) -> None:
        css = (STYLES_DIR / "index.css").read_text(encoding="utf-8")
        assert "@layer reset, tokens, layout, components, prose, app;" in css
        assert '@import url("./layout.css");' in css
        tokens_at = css.index('@import url("./tokens.css");')
        reset_at = css.index('@import url("./reset.css");')
        layout_at = css.index('@import url("./layout.css");')
        components_at = css.index('@import url("./components.css");')
        assert tokens_at < layout_at
        assert reset_at < layout_at
        assert layout_at < components_at
        assert "prose.css" not in css

    def test_layout_css_exists_wraps_layer_uses_tokens_and_is_registered(self) -> None:
        from webcompy.ui._styles import _STYLES_FILES, get_styles_file

        layout_path = STYLES_DIR / "layout.css"
        assert layout_path.is_file()
        css = layout_path.read_text(encoding="utf-8")
        assert "@layer layout" in css
        assert "var(--" in css
        assert re.search(r"#[0-9a-fA-F]{3,8}\b", css) is None
        assert "layout.css" in _STYLES_FILES
        assert get_styles_file("layout.css") is not None

    def test_in_process_delivery_and_single_file_inlining(self) -> None:
        from webcompy.ui._styles import get_styles_file, get_styles_files
        from webcompy_server._html import _inline_framework_index_css

        raw = get_styles_file("layout.css")
        assert raw is not None
        assert b"@layer layout" in raw
        assert "layout.css" in get_styles_files()
        inlined = _inline_framework_index_css()
        assert "@layer layout" in inlined
        assert '@import url("./layout.css");' not in inlined
        index_css = (STYLES_DIR / "index.css").read_text(encoding="utf-8")
        assert "prose.css" not in index_css


class TestUiLayout002AppShellSidebar:
    """AppShell slot omission and Sidebar collapse behavior."""

    def test_appshell_renders_supplied_header_sidebar_and_main_regions(self) -> None:
        @define_component(custom_element_name="test-uilayout-appshell-all")
        def Page(ctx):
            from webcompy.ui import AppShell

            return AppShell(
                {},
                slots={
                    "header": lambda: html.SPAN({}, "SHELLHDR"),
                    "sidebar": lambda: html.SPAN({}, "SHELLSIDE"),
                    "main": lambda: html.SPAN({}, "SHELLMAIN"),
                },
            )

        with TestRenderer.render(Page) as result:
            root = result.body_node
            html_text = result.to_html()
            assert "SHELLHDR" in html_text
            assert "SHELLSIDE" in html_text
            assert "SHELLMAIN" in html_text
            assert len(_by_class_substring(root, "app-shell-header")) == 1
            assert len(_by_class_substring(root, "app-shell-sidebar")) == 1
            assert len(_by_class_substring(root, "app-shell-main")) == 1

    def test_appshell_omits_absent_header_and_sidebar_regions(self) -> None:
        @define_component(custom_element_name="test-uilayout-appshell-main-only")
        def Page(ctx):
            from webcompy.ui import AppShell

            return AppShell({}, slots={"main": lambda: html.SPAN({}, "ONLYMAIN")})

        with TestRenderer.render(Page) as result:
            root = result.body_node
            assert "ONLYMAIN" in result.to_html()
            assert _by_class_substring(root, "app-shell-header") == []
            assert _by_class_substring(root, "app-shell-sidebar") == []
            assert _by_tag(root, "HEADER") == []
            assert _by_tag(root, "ASIDE") == []

    def test_appshell_omits_absent_sidebar_and_main_regions(self) -> None:
        @define_component(custom_element_name="test-uilayout-appshell-header-only")
        def Page(ctx):
            from webcompy.ui import AppShell

            return AppShell({}, slots={"header": lambda: html.SPAN({}, "ONLYHDR")})

        with TestRenderer.render(Page) as result:
            root = result.body_node
            assert "ONLYHDR" in result.to_html()
            assert _by_class_substring(root, "app-shell-sidebar") == []
            assert _by_class_substring(root, "app-shell-main") == []
            assert _by_tag(root, "ASIDE") == []
            assert _by_tag(root, "MAIN") == []

    def test_sidebar_uncontrolled_toggle_updates_aria_expanded_and_controls(self) -> None:
        @define_component(custom_element_name="test-uilayout-sidebar-uncontrolled")
        def Page(ctx):
            from webcompy.ui import Sidebar

            return Sidebar({"aria_label": "Primary"}, slots={"default": lambda: html.SPAN({}, "NAV")})

        with TestRenderer.render(Page) as result:
            root = result.body_node
            toggle = _toggle(root)
            assert toggle.getAttribute("aria-expanded") == "true"
            region_id = toggle.getAttribute("aria-controls")
            assert region_id
            regions = _by_id(root, region_id)
            assert len(regions) == 1
            region = regions[0]
            assert region is not toggle
            assert region.getAttribute("aria-label") == "Primary" or toggle.getAttribute("aria-label") == "Primary"
            assert "NAV" in result.to_html()
            _click(toggle)
            assert toggle.getAttribute("aria-expanded") == "false"
            assert toggle.getAttribute("aria-controls") == region_id
            assert len(_by_id(root, region_id)) == 1
            _click(toggle)
            assert toggle.getAttribute("aria-expanded") == "true"
            assert toggle.getAttribute("aria-controls") == region_id

    def test_sidebar_controlled_signal_toggle_updates_state_and_callback(self) -> None:
        captured: dict[str, Any] = {}
        toggles: list[bool] = []

        @define_component(custom_element_name="test-uilayout-sidebar-signal")
        def Page(ctx):
            from webcompy.ui import Sidebar

            sig = use_state(lambda: False)
            captured["sig"] = sig
            return Sidebar(
                {"collapsed": sig, "on_toggle": lambda v: toggles.append(v), "aria_label": "Primary"},
                slots={"default": lambda: html.SPAN({}, "NAV")},
            )

        with TestRenderer.render(Page) as result:
            root = result.body_node
            toggle = _toggle(root)
            region_id = toggle.getAttribute("aria-controls")
            assert region_id
            assert len(_by_id(root, region_id)) == 1
            assert toggle.getAttribute("aria-expanded") == "true"
            captured["sig"].value = True
            assert toggle.getAttribute("aria-expanded") == "false"
            captured["sig"].value = False
            assert toggle.getAttribute("aria-expanded") == "true"
            _click(toggle)
            assert captured["sig"].value is True
            assert toggles == [True]
            assert toggle.getAttribute("aria-expanded") == "false"
            _click(toggle)
            assert captured["sig"].value is False
            assert toggles == [True, False]
            assert toggle.getAttribute("aria-expanded") == "true"

    def test_sidebar_plain_boolean_collapsed_initial_state(self) -> None:
        @define_component(custom_element_name="test-uilayout-sidebar-plain-bool")
        def Page(ctx):
            from webcompy.ui import Sidebar

            return html.DIV(
                {},
                Sidebar({"collapsed": True, "aria_label": "Closed"}, slots={"default": lambda: "A"}),
                Sidebar({"collapsed": False, "aria_label": "Open"}, slots={"default": lambda: "B"}),
            )

        with TestRenderer.render(Page) as result:
            toggles = _find_all(result.body_node, lambda n: n.getAttribute("aria-expanded") is not None)
            assert len(toggles) == 2
            assert [t.getAttribute("aria-expanded") for t in toggles] == ["false", "true"]

    def test_sidebar_drawer_escape_closes_and_restores_toggle_focus(self) -> None:
        @define_component(custom_element_name="test-uilayout-sidebar-drawer-escape")
        def Page(ctx):
            from webcompy.ui import Sidebar

            return Sidebar(
                {"drawer_mode": True, "aria_label": "Primary"},
                slots={"default": lambda: html.SPAN({}, "NAV")},
            )

        with TestRenderer.render(Page) as result:
            root = result.body_node
            toggle = _toggle(root)
            with contextlib.suppress(Exception):
                toggle.focus()
            if toggle.getAttribute("aria-expanded") == "false":
                _click(toggle)
                with contextlib.suppress(Exception):
                    toggle.focus()
            assert toggle.getAttribute("aria-expanded") == "true"
            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom_port is not None
            assert len(dom_port._document_listeners.get("keydown", [])) > 0
            dom_port.dispatch_document_event("keydown", {"key": "Enter"})
            assert toggle.getAttribute("aria-expanded") == "true"
            dom_port.dispatch_document_event("keydown", {"key": "Escape"})
            assert toggle.getAttribute("aria-expanded") == "false"
            assert _active_element(result) is toggle


class TestUiLayout003Primitives:
    """Container, Stack, Grid, and Divider validation and rendering."""

    def test_container_renders_valid_sizes(self) -> None:
        for size in ("sm", "md", "lg", "xl", "full"):

            @define_component(custom_element_name=f"test-uilayout-container-{size}")
            def Page(ctx, _size: str = size):
                from webcompy.ui import Container

                return Container(cast("Any", {"size": _size}), slots={"default": lambda: "BODY"})

            with TestRenderer.render(Page) as result:
                root = result.body_node
                containers = _by_class_substring(root, "webcompy-container")
                assert containers, size
                classes = (containers[0].getAttribute("class") or "").split()
                assert (
                    containers[0].getAttribute("data-size") == size
                    or f"webcompy-container--{size}" in classes
                    or f"webcompy-container-{size}" in classes
                ), size
                assert "BODY" in result.to_html()

    def test_container_rejects_invalid_size(self) -> None:
        @define_component(custom_element_name="test-uilayout-container-invalid")
        def Page(ctx):
            from webcompy.ui import Container

            return Container(cast("Any", {"size": "xxl"}), slots={"default": lambda: "BODY"})

        with pytest.raises(ValueError, match="size"), TestRenderer.render(Page):
            pass

    def test_stack_renders_directions_with_gap_align_and_justify(self) -> None:
        cases = [
            ("vertical", "1rem", "center", "space-between"),
            ("horizontal", "0.5rem", "stretch", "flex-start"),
        ]
        for index, (direction, gap, align, justify) in enumerate(cases):

            @define_component(custom_element_name=f"test-uilayout-stack-{index}")
            def Page(ctx, _direction: str = direction, _gap: str = gap, _align: str = align, _justify: str = justify):
                from webcompy.ui import Stack

                return Stack(
                    cast("Any", {"direction": _direction, "gap": _gap, "align": _align, "justify": _justify}),
                    slots={"default": lambda: "BODY"},
                )

            with TestRenderer.render(Page) as result:
                root = result.body_node
                stacks = _by_class_substring(root, "webcompy-stack")
                assert stacks, direction
                blob = _attrs_text(stacks[0])
                direction_ok = direction in blob or ("column" in blob if direction == "vertical" else "row" in blob)
                assert direction_ok, blob
                assert gap in blob, blob
                assert align in blob, blob
                assert justify in blob, blob
                assert "BODY" in result.to_html()

    def test_stack_rejects_invalid_direction(self) -> None:
        @define_component(custom_element_name="test-uilayout-stack-invalid")
        def Page(ctx):
            from webcompy.ui import Stack

            return Stack(cast("Any", {"direction": "diagonal"}), slots={"default": lambda: "BODY"})

        with pytest.raises(ValueError, match="direction"), TestRenderer.render(Page):
            pass

    def test_grid_renders_positive_columns_with_gap(self) -> None:
        for columns in (1, 3, 12):

            @define_component(custom_element_name=f"test-uilayout-grid-{columns}")
            def Page(ctx, _columns: int = columns):
                from webcompy.ui import Grid

                return Grid({"columns": _columns, "gap": "1.5rem"}, slots={"default": lambda: "BODY"})

            with TestRenderer.render(Page) as result:
                root = result.body_node
                grids = _by_class_substring(root, "webcompy-grid")
                assert grids, columns
                blob = _attrs_text(grids[0])
                columns_ok = (
                    f"data-columns={columns}" in blob
                    or f"repeat({columns}" in blob
                    or f"columns-{columns}" in blob
                    or f"cols-{columns}" in blob
                    or f"--{columns}" in blob
                )
                assert columns_ok, blob
                assert "1.5rem" in blob, blob
                assert "BODY" in result.to_html()

    def test_grid_rejects_non_positive_and_bool_columns(self) -> None:
        for index, columns in enumerate((0, -2, True)):

            @define_component(custom_element_name=f"test-uilayout-grid-invalid-{index}")
            def Page(ctx, _columns: Any = columns):
                from webcompy.ui import Grid

                return Grid(cast("Any", {"columns": _columns}), slots={"default": lambda: "BODY"})

            with pytest.raises(ValueError, match="columns"), TestRenderer.render(Page):
                pass

    def test_divider_renders_separator_with_aria_orientation(self) -> None:
        for orientation in ("horizontal", "vertical"):

            @define_component(custom_element_name=f"test-uilayout-divider-{orientation}")
            def Page(ctx, _orientation: str = orientation):
                from webcompy.ui import Divider

                return Divider(cast("Any", {"orientation": _orientation}))

            with TestRenderer.render(Page) as result:
                root = result.body_node
                separators = _by_role(root, "separator")
                assert len(separators) == 1
                assert separators[0].getAttribute("aria-orientation") == orientation
                assert "webcompy-divider" in (separators[0].getAttribute("class") or "")

        @define_component(custom_element_name="test-uilayout-divider-default")
        def DefaultPage(ctx):
            from webcompy.ui import Divider

            return Divider({})

        with TestRenderer.render(DefaultPage) as result:
            separators = _by_role(result.body_node, "separator")
            assert len(separators) == 1
            assert separators[0].getAttribute("aria-orientation") == "horizontal"

    def test_divider_rejects_invalid_orientation(self) -> None:
        @define_component(custom_element_name="test-uilayout-divider-invalid")
        def Page(ctx):
            from webcompy.ui import Divider

            return Divider(cast("Any", {"orientation": "diagonal"}))

        with pytest.raises(ValueError, match="orientation"), TestRenderer.render(Page):
            pass


class TestUiLayoutNamespaceAndClsParity:
    """Three-namespace identity and unified class hook parity."""

    def test_three_namespace_identity_for_all_layout_components(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        for name in _LAYOUT_COMPONENTS:
            assert getattr(ui_ns, name) is getattr(components_ns, name), name
            assert getattr(ui_ns, name) is not getattr(headless_ns, name), name

    def test_cls_and_part_cls_pass_through_headless_and_themed(self) -> None:
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        minimal_props: dict[str, dict[str, Any]] = {
            "AppShell": {},
            "Container": {"size": "md"},
            "Divider": {"orientation": "horizontal"},
            "Grid": {"columns": 2, "gap": "1rem"},
            "Sidebar": {"aria_label": "Primary"},
            "Stack": {"direction": "vertical", "gap": "1rem"},
        }
        part_props: dict[str, dict[str, str]] = {
            "AppShell": {
                "cls_header": "user-appshell-header",
                "cls_sidebar": "user-appshell-sidebar",
                "cls_main": "user-appshell-main",
            },
            "Container": {},
            "Divider": {},
            "Grid": {},
            "Sidebar": {"cls_toggle": "user-sidebar-toggle", "cls_region": "user-sidebar-region"},
            "Stack": {},
        }
        slots_by_name: dict[str, Any] = {
            "AppShell": {
                "header": lambda: "HDR",
                "sidebar": lambda: "SIDE",
                "main": lambda: "MAIN",
            },
            "Container": {"default": lambda: "BODY"},
            "Divider": None,
            "Grid": {"default": lambda: "BODY"},
            "Sidebar": {"default": lambda: "NAV"},
            "Stack": {"default": lambda: "BODY"},
        }
        for namespace_label, namespace in (("headless", headless_ns), ("themed", components_ns)):
            for name in _LAYOUT_COMPONENTS:
                root_token = f"user-{_KEBAB_NAMES[name]}-root"
                props: dict[str, Any] = {**minimal_props[name], **part_props[name], "cls": root_token}
                html_text = _render_html(
                    getattr(namespace, name),
                    props,
                    slots_by_name[name],
                    f"test-uilayout-cls-{namespace_label}-{_KEBAB_NAMES[name]}",
                )
                for token in props.values():
                    if isinstance(token, str) and token.startswith("user-"):
                        assert token in html_text, (namespace_label, name, token)
                prefix = "webcompy-headless-" if namespace_label == "headless" else "webcompy-"
                framework_class = f"{prefix}{_KEBAB_NAMES[name]}"
                assert html_text.index(framework_class) < html_text.index(root_token), (namespace_label, name)

    def test_legacy_class_name_rejected_for_all_layout_components(self) -> None:
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        index = 0
        for namespace in (headless_ns, components_ns):
            for name in _LAYOUT_COMPONENTS:
                component = getattr(namespace, name)
                index += 1

                @define_component(custom_element_name=f"test-uilayout-legacy-{index}")
                def Page(context: ComponentContext[None], _component: Any = component) -> Any:
                    return _component(cast("Any", {"class_name": "legacy"}))

                with pytest.raises(TypeError, match="class_name"), TestRenderer.render(Page):
                    pass

    def test_legacy_part_class_props_rejected_for_multipart_components(self) -> None:
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        cases = (("AppShell", "class_header"), ("Sidebar", "class_toggle"), ("Sidebar", "class_region"))
        index = 0
        for namespace in (headless_ns, components_ns):
            for name, key in cases:
                component = getattr(namespace, name)
                index += 1

                @define_component(custom_element_name=f"test-uilayout-legacy-part-{index}")
                def Page(context: ComponentContext[None], _component: Any = component, _key: str = key) -> Any:
                    return _component(cast("Any", {_key: "legacy"}))

                with pytest.raises(TypeError, match=key), TestRenderer.render(Page):
                    pass


class TestRound1ReviewRegressions:
    def test_layout_css_keeps_sidebar_toggle_reachable_and_combined_app_shell_rules(self) -> None:
        css = (STYLES_DIR / "layout.css").read_text(encoding="utf-8")
        assert ".webcompy-sidebar[data-drawer='true'][data-state='closed'] .webcompy-sidebar-toggle" in css
        assert ".webcompy-sidebar[data-drawer='true'][data-state='closed'] .webcompy-sidebar-region" in css
        assert "pointer-events: none;" in css
        assert ".webcompy-app-shell[data-has-header='false'][data-has-main='false']" in css
        assert ".webcompy-app-shell[data-has-sidebar='false'][data-has-main='false']" in css
        drawer_closed = re.search(
            r"\.webcompy-sidebar\[data-drawer='true'\]\[data-state='closed'\]\s*\{([^}]*)\}",
            css,
        )
        assert drawer_closed is not None
        assert "translateX(-100%)" not in drawer_closed.group(1)

    def test_sidebar_controlled_plain_bool_keeps_escape_listener_while_open(self) -> None:
        from webcompy.ui.headless import Sidebar as HeadlessSidebar

        events: list[bool] = []

        @define_component(custom_element_name="test-sidebar-esc-persist")
        def Page(context: ComponentContext[None]) -> Any:
            return HeadlessSidebar(
                {"collapsed": False, "drawer_mode": True, "on_toggle": events.append},
                slots={"default": lambda: "Nav"},
            )

        with TestRenderer.render(Page) as result:
            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom_port is not None
            assert len(dom_port._document_listeners.get("keydown", [])) == 1
            dom_port.dispatch_document_event("keydown", {"key": "Escape"})
            dom_port.dispatch_document_event("keydown", {"key": "Escape"})
            assert events == [True, True]
            assert len(dom_port._document_listeners.get("keydown", [])) == 1

    def test_sidebar_drawer_unmount_cleans_document_listener_and_consumer(self) -> None:
        from webcompy.elements import div, switch
        from webcompy.signal import Signal
        from webcompy.ui.headless import Sidebar as HeadlessSidebar

        show = Signal(True)
        collapsed = Signal(False)

        @define_component(custom_element_name="test-sidebar-unmount-page")
        def Page(context: ComponentContext[None]) -> Any:
            return switch(
                {"case": show, "generator": lambda: HeadlessSidebar({"collapsed": collapsed, "drawer_mode": True})},
                default=lambda: div["gone"],
            )

        with TestRenderer.render(Page) as result:
            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom_port is not None
            assert len(dom_port._document_listeners.get("keydown", [])) == 1
            show.value = False
            assert len(dom_port._document_listeners.get("keydown", [])) == 0
            collapsed.value = True
            collapsed.value = False
            assert len(dom_port._document_listeners.get("keydown", [])) == 0

    def test_layout_css_collapses_app_shell_grid_on_desktop_when_sidebar_closed(self) -> None:
        css = (STYLES_DIR / "layout.css").read_text(encoding="utf-8")
        assert "@media (min-width: 769px)" in css
        assert (
            ".webcompy-app-shell:has(> .webcompy-app-shell-sidebar "
            ".webcompy-sidebar[data-state='closed']:not([data-drawer='true']))" in css
        )
        assert "grid-template-columns: var(--wc-sidebar-collapsed-width, 3rem) 1fr;" in css

    def test_appshell_sidebar_toggle_updates_aria_and_data_state(self) -> None:
        @define_component(custom_element_name="test-appshell-sidebar-collapse")
        def Page(ctx: ComponentContext[None]) -> Any:
            from webcompy.ui import AppShell, Sidebar

            collapsed = use_state(lambda: False)
            return AppShell(
                {},
                slots={
                    "sidebar": lambda: Sidebar({"collapsed": collapsed}, slots={"default": lambda: "Nav"}),
                    "main": lambda: html.DIV({}, "Main"),
                },
            )

        with TestRenderer.render(Page) as result:
            root = result.body_node
            toggle = _toggle(root)
            sidebar = _by_class_substring(root, "webcompy-sidebar")[0]
            region = _by_class_substring(root, "webcompy-sidebar-region")[0]
            assert toggle.getAttribute("aria-expanded") == "true"
            assert sidebar.getAttribute("data-state") == "open"
            assert region.getAttribute("data-state") == "open"
            _click(toggle)
            assert toggle.getAttribute("aria-expanded") == "false"
            assert sidebar.getAttribute("data-state") == "closed"
            assert region.getAttribute("data-state") == "closed"
