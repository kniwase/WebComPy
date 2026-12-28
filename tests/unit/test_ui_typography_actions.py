"""Unit tests for typography, avatar, button, and theme switch components."""

from __future__ import annotations

from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.signal import Signal
from webcompy.ui.theme._theme import THEME_KEY, Theme
from webcompy_testing import TestRenderer

_LAYOUT_COMPONENTS = ("AppShell", "Container", "Divider", "Grid", "Sidebar", "Stack")
_TYPOGRAPHY_ACTION_COMPONENTS = (
    "Avatar",
    "Button",
    "ButtonGroup",
    "Code",
    "Heading",
    "IconButton",
    "Kbd",
    "Text",
    "ThemeSwitch",
)
_ALL_COMPONENTS = _LAYOUT_COMPONENTS + _TYPOGRAPHY_ACTION_COMPONENTS

_KEBAB_NAMES = {
    "AppShell": "app-shell",
    "Avatar": "avatar",
    "Button": "button",
    "ButtonGroup": "button-group",
    "Code": "code",
    "Container": "container",
    "Divider": "divider",
    "Grid": "grid",
    "Heading": "heading",
    "IconButton": "icon-button",
    "Kbd": "kbd",
    "Sidebar": "sidebar",
    "Stack": "stack",
    "Text": "text",
    "ThemeSwitch": "theme-switch",
}

_page_counter = 0


def _next_page_name(prefix: str) -> str:
    global _page_counter
    _page_counter += 1
    return f"{prefix}-{_page_counter}"


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if predicate(current):
            found.append(current)
        for i in range(current.childNodes.length - 1, -1, -1):
            child = current.childNodes[i]
            if child is not None and hasattr(child, "childNodes"):
                stack.append(child)
    return found


def _by_role(root: Any, role: str) -> list[Any]:
    return _find_all(root, lambda n: n.getAttribute("role") == role)


def _by_tag(root: Any, tag: str) -> list[Any]:
    return _find_all(root, lambda n: getattr(n, "nodeName", "") == tag.upper())


def _by_class_substring(root: Any, fragment: str) -> list[Any]:
    return _find_all(root, lambda n: fragment in (n.getAttribute("class") or ""))


def _attrs_text(node: Any) -> str:
    names_fn = getattr(node, "getAttributeNames", None)
    if callable(names_fn):
        names = list(names_fn())
    else:
        names = [
            "class",
            "type",
            "role",
            "disabled",
            "aria-label",
            "aria-busy",
            "data-variant",
            "data-size",
            "src",
            "alt",
        ]
    return " ".join(f"{name}={node.getAttribute(name) or ''}" for name in names)


def _any_attr_contains(root: Any, fragment: str) -> bool:
    return any(fragment in _attrs_text(node) for node in _find_all(root, lambda n: True))


def _has_attr(node: Any, name: str) -> bool:
    names_fn = getattr(node, "getAttributeNames", None)
    if callable(names_fn) and name in list(names_fn()):
        return True
    return node.getAttribute(name) is not None


def _dispatch(node: Any, event_type: str) -> None:
    from webcompy_server.ports._virtual_dom import VirtualDOMEvent

    node.dispatchEvent(VirtualDOMEvent(event_type, bubbles=True, cancelable=True))


def _click(node: Any) -> None:
    _dispatch(node, "click")


def _button(result: Any) -> Any:
    buttons = result.query_selector_all("button")
    assert buttons, "expected a <button> element"
    return buttons[0]


class _FakeThemeApp:
    def __init__(self) -> None:
        self.styles: list[Any] = []

    def append_style(self, content: Any) -> None:
        self.styles.append(content)


def _make_theme_manager(initial: Theme = Theme.LIGHT) -> Any:
    from webcompy.ui.theme._manager import ThemeManager

    app = _FakeThemeApp()
    return ThemeManager(cast("Any", app), cast("Any", app), cast("Any", initial))


def _assert_no_theme_attr(root: Any, html_text: str) -> None:
    forbidden = "data" + "-theme"
    assert forbidden not in html_text
    for node in _find_all(root, lambda n: True):
        names_fn = getattr(node, "getAttributeNames", None)
        if callable(names_fn):
            assert forbidden not in list(names_fn())
        assert node.getAttribute(forbidden) is None


def _render_html(
    component: Any,
    props: Any,
    slots: Any,
    prefix: str = "test-uilayout-page",
    theme_manager: Any = None,
) -> str:
    @define_component(custom_element_name=_next_page_name(prefix))
    def Page(
        context: ComponentContext[None],
        _component: Any = component,
        _props: Any = props,
        _slots: Any = slots,
        _manager: Any = theme_manager,
    ) -> Any:
        if _manager is not None:
            context.provide(THEME_KEY, _manager)
        if _slots is None:
            return _component(_props)
        return _component(_props, slots=_slots)

    with TestRenderer.render(Page) as result:
        return result.to_html()


class TestUiLayout004Typography:
    """Heading, Text, Code, and Kbd semantic rendering and validation."""

    def test_heading_renders_h1_through_h6(self) -> None:
        for level in range(1, 7):

            @define_component(custom_element_name=_next_page_name(f"test-uilayout004-heading-{level}"))
            def Page(ctx: ComponentContext[None], _level: int = level) -> Any:
                from webcompy.ui import Heading

                return Heading({"level": _level}, slots={"default": lambda: f"HEADING{_level}"})

            with TestRenderer.render(Page) as result:
                assert result.query_selector(f"h{level}") is not None
                assert f"HEADING{level}" in result.to_html()

    def test_heading_rejects_out_of_range_and_bool_levels(self) -> None:
        for invalid in (0, 7, True, False):

            @define_component(custom_element_name=_next_page_name("test-uilayout004-heading-invalid"))
            def Page(ctx: ComponentContext[None], _level: Any = invalid) -> Any:
                from webcompy.ui import Heading

                return Heading(cast("Any", {"level": _level}), slots={"default": lambda: "HEADING"})

            with pytest.raises(ValueError, match="level"), TestRenderer.render(Page):
                pass

    def test_text_renders_valid_variants(self) -> None:
        for variant in ("body", "muted", "caption"):

            @define_component(custom_element_name=_next_page_name(f"test-uilayout004-text-{variant}"))
            def Page(ctx: ComponentContext[None], _variant: str = variant) -> Any:
                from webcompy.ui import Text

                return Text(cast("Any", {"variant": _variant}), slots={"default": lambda: "Content"})

            with TestRenderer.render(Page) as result:
                root = result.body_node
                assert root is not None
                assert _any_attr_contains(root, variant)
                assert "Content" in result.to_html()

    def test_text_rejects_invalid_variant(self) -> None:
        @define_component(custom_element_name=_next_page_name("test-uilayout004-text-invalid"))
        def Page(ctx: ComponentContext[None]) -> Any:
            from webcompy.ui import Text

            return Text(cast("Any", {"variant": "loud"}), slots={"default": lambda: "Content"})

        with pytest.raises(ValueError, match="variant"), TestRenderer.render(Page):
            pass

    def test_code_renders_code_element(self) -> None:
        @define_component(custom_element_name=_next_page_name("test-uilayout004-code"))
        def Page(ctx: ComponentContext[None]) -> Any:
            from webcompy.ui import Code

            return Code({}, slots={"default": lambda: "x = 1"})

        with TestRenderer.render(Page) as result:
            assert result.query_selector("code") is not None
            assert "x = 1" in result.to_html()

    def test_kbd_renders_kbd_element(self) -> None:
        @define_component(custom_element_name=_next_page_name("test-uilayout004-kbd"))
        def Page(ctx: ComponentContext[None]) -> Any:
            from webcompy.ui import Kbd

            return Kbd({}, slots={"default": lambda: "Ctrl+K"})

        with TestRenderer.render(Page) as result:
            assert result.query_selector("kbd") is not None
            assert "Ctrl+K" in result.to_html()


class TestUiLayout005Avatar:
    """Avatar image rendering and deterministic initials fallback."""

    def test_avatar_renders_img_when_src_provided(self) -> None:
        @define_component(custom_element_name=_next_page_name("test-uilayout005-avatar-src"))
        def Page(ctx: ComponentContext[None]) -> Any:
            from webcompy.ui import Avatar

            return Avatar({"src": "/ada.png", "name": "Ada Lovelace", "alt": "Ada portrait"})

        with TestRenderer.render(Page) as result:
            img = result.query_selector("img")
            assert img is not None
            assert img.getAttribute("src") == "/ada.png"
            assert img.getAttribute("alt") == "Ada portrait"

    def test_avatar_fallback_initials_without_src(self) -> None:
        cases = (
            ("  Ada   Lovelace ", "AL"),
            ("Ada", "AD"),
            ("A", "A"),
            ("   ", "?"),
        )
        for name, expected in cases:

            @define_component(custom_element_name=_next_page_name("test-uilayout005-avatar-fallback"))
            def Page(ctx: ComponentContext[None], _name: str = name) -> Any:
                from webcompy.ui import Avatar

                return Avatar({"name": _name})

            with TestRenderer.render(Page) as result:
                root = result.body_node
                assert root is not None
                assert result.query_selector_all("img") == []
                assert expected in result.to_html()
                candidates = [
                    node
                    for node in _find_all(root, lambda n: n.getAttribute("aria-label") is not None)
                    if expected in (node.textContent or "")
                ]
                assert candidates, (name, expected)

    def test_avatar_falls_back_when_img_error_fires(self) -> None:
        @define_component(custom_element_name=_next_page_name("test-uilayout005-avatar-error"))
        def Page(ctx: ComponentContext[None]) -> Any:
            from webcompy.ui import Avatar

            return Avatar({"src": "/ada.png", "name": "Ada Lovelace"})

        with TestRenderer.render(Page) as result:
            root = result.body_node
            assert root is not None
            img = result.query_selector("img")
            assert img is not None
            _dispatch(img, "error")
            assert "AL" in result.to_html()
            candidates = [
                node
                for node in _find_all(root, lambda n: n.getAttribute("aria-label") is not None)
                if "AL" in (node.textContent or "")
            ]
            assert candidates

    def test_avatar_renders_sizes(self) -> None:
        for size in ("sm", "md", "lg"):

            @define_component(custom_element_name=_next_page_name(f"test-uilayout005-avatar-{size}"))
            def Page(ctx: ComponentContext[None], _size: str = size) -> Any:
                from webcompy.ui import Avatar

                return Avatar(cast("Any", {"name": "Ada Lovelace", "size": _size}))

            with TestRenderer.render(Page) as result:
                root = result.body_node
                assert root is not None
                avatars = _by_class_substring(root, "avatar")
                assert avatars
                assert any(size in _attrs_text(node) for node in avatars)


class TestUiLayout006Buttons:
    """Button, IconButton, and ButtonGroup interaction semantics."""

    def test_button_and_icon_button_types_default_and_explicit(self) -> None:
        import webcompy.ui as ui_ns

        cases: tuple[tuple[str | None, str], ...] = (
            (None, "button"),
            ("button", "button"),
            ("submit", "submit"),
            ("reset", "reset"),
        )
        for name in ("Button", "IconButton"):
            component = getattr(ui_ns, name)
            for given, expected in cases:
                props: dict[str, Any] = {}
                if given is not None:
                    props["type"] = given
                if name == "IconButton":
                    props["aria_label"] = "Settings"

                @define_component(custom_element_name=_next_page_name(f"test-uilayout006-type-{name.lower()}"))
                def Page(
                    ctx: ComponentContext[None],
                    _component: Any = component,
                    _props: dict[str, Any] = props,
                ) -> Any:
                    return _component(dict(_props), slots={"default": lambda: "ACT"})

                with TestRenderer.render(Page) as result:
                    assert _button(result).getAttribute("type") == expected

    def test_button_and_icon_button_variants_and_sizes(self) -> None:
        import webcompy.ui as ui_ns

        for name in ("Button", "IconButton"):
            component = getattr(ui_ns, name)
            for variant in ("primary", "secondary", "ghost", "danger"):
                props: dict[str, Any] = {"variant": variant}
                if name == "IconButton":
                    props["aria_label"] = "Settings"

                @define_component(custom_element_name=_next_page_name(f"test-uilayout006-variant-{name.lower()}"))
                def VariantPage(
                    ctx: ComponentContext[None],
                    _component: Any = component,
                    _props: dict[str, Any] = props,
                ) -> Any:
                    return _component(dict(_props), slots={"default": lambda: "ACT"})

                with TestRenderer.render(VariantPage) as result:
                    assert variant in _attrs_text(_button(result))

            for size in ("sm", "md", "lg"):
                props = {"size": size}
                if name == "IconButton":
                    props["aria_label"] = "Settings"

                @define_component(custom_element_name=_next_page_name(f"test-uilayout006-size-{name.lower()}"))
                def SizePage(
                    ctx: ComponentContext[None],
                    _component: Any = component,
                    _props: dict[str, Any] = props,
                ) -> Any:
                    return _component(dict(_props), slots={"default": lambda: "ACT"})

                with TestRenderer.render(SizePage) as result:
                    assert size in _attrs_text(_button(result))

    def test_button_and_icon_button_disabled_and_loading_block_clicks(self) -> None:
        import webcompy.ui as ui_ns

        for name in ("Button", "IconButton"):
            component = getattr(ui_ns, name)
            base_props: dict[str, Any] = {}
            if name == "IconButton":
                base_props["aria_label"] = "Settings"

            calls: list[Any] = []

            def handler(event: Any, _calls: list[Any] = calls) -> None:
                _calls.append(event)

            @define_component(custom_element_name=_next_page_name(f"test-uilayout006-enabled-{name.lower()}"))
            def EnabledPage(
                ctx: ComponentContext[None],
                _component: Any = component,
                _base: dict[str, Any] = base_props,
            ) -> Any:
                props = dict(_base)
                props["on_click"] = handler
                return _component(props, slots={"default": lambda: "ACT"})

            with TestRenderer.render(EnabledPage) as result:
                _click(_button(result))
                assert len(calls) == 1

            @define_component(custom_element_name=_next_page_name(f"test-uilayout006-disabled-{name.lower()}"))
            def DisabledPage(
                ctx: ComponentContext[None],
                _component: Any = component,
                _base: dict[str, Any] = base_props,
            ) -> Any:
                props = dict(_base)
                props["disabled"] = True
                props["on_click"] = handler
                return _component(cast("Any", props), slots={"default": lambda: "ACT"})

            with TestRenderer.render(DisabledPage) as result:
                button = _button(result)
                assert _has_attr(button, "disabled")
                _click(button)
                assert len(calls) == 1

            @define_component(custom_element_name=_next_page_name(f"test-uilayout006-loading-{name.lower()}"))
            def LoadingPage(
                ctx: ComponentContext[None],
                _component: Any = component,
                _base: dict[str, Any] = base_props,
            ) -> Any:
                props = dict(_base)
                props["loading"] = True
                props["on_click"] = handler
                return _component(cast("Any", props), slots={"default": lambda: "ACT"})

            with TestRenderer.render(LoadingPage) as result:
                button = _button(result)
                assert button.getAttribute("aria-busy") == "true"
                assert _has_attr(button, "disabled")
                assert button.getAttribute("type") == "button"
                _click(button)
                assert len(calls) == 1

    def test_button_signal_disabled_blocks_click(self) -> None:
        calls: list[Any] = []
        disabled_signal = Signal(False)

        def handler(event: Any, _calls: list[Any] = calls) -> None:
            _calls.append(event)

        @define_component(custom_element_name=_next_page_name("test-uilayout006-button-signal"))
        def Page(ctx: ComponentContext[None]) -> Any:
            from webcompy.ui import Button

            return Button(
                {"disabled": disabled_signal, "on_click": handler},
                slots={"default": lambda: "ACT"},
            )

        with TestRenderer.render(Page) as result:
            button = _button(result)
            _click(button)
            assert len(calls) == 1
            disabled_signal.value = True
            _click(button)
            assert len(calls) == 1

    def test_button_group_sets_role_group(self) -> None:
        @define_component(custom_element_name=_next_page_name("test-uilayout006-button-group"))
        def Page(ctx: ComponentContext[None]) -> Any:
            from webcompy.ui import Button, ButtonGroup

            return ButtonGroup(
                {"aria_label": "Actions"},
                slots={"default": lambda: Button({}, slots={"default": lambda: "ONE"})},
            )

        with TestRenderer.render(Page) as result:
            root = result.body_node
            assert root is not None
            groups = _by_role(root, "group")
            assert len(groups) == 1
            assert groups[0].getAttribute("aria-label") == "Actions"
            assert result.query_selector("button") is not None


class TestUiLayout007ThemeSwitch:
    """ThemeSwitch toggle and cycle behavior via the DI-provided theme manager."""

    def test_theme_switch_toggle_updates_manager_without_theme_attr(self) -> None:
        manager = _make_theme_manager(Theme.LIGHT)

        @define_component(custom_element_name=_next_page_name("test-uilayout007-toggle"))
        def Page(ctx: ComponentContext[None], _manager: Any = manager) -> Any:
            from webcompy.ui import ThemeSwitch

            ctx.provide(THEME_KEY, _manager)
            return ThemeSwitch({"mode": "toggle", "aria_label": "Theme"})

        with TestRenderer.render(Page) as result:
            root = result.body_node
            assert root is not None
            assert manager.value is Theme.LIGHT
            button = _button(result)
            _click(button)
            assert manager.value is Theme.DARK
            _click(button)
            assert manager.value is Theme.LIGHT
            _assert_no_theme_attr(root, result.to_html())

    def test_theme_switch_cycle_updates_manager_without_theme_attr(self) -> None:
        manager = _make_theme_manager(Theme.LIGHT)

        @define_component(custom_element_name=_next_page_name("test-uilayout007-cycle"))
        def Page(ctx: ComponentContext[None], _manager: Any = manager) -> Any:
            from webcompy.ui import ThemeSwitch

            ctx.provide(THEME_KEY, _manager)
            return ThemeSwitch({"mode": "cycle", "aria_label": "Theme"})

        with TestRenderer.render(Page) as result:
            root = result.body_node
            assert root is not None
            button = _button(result)
            _click(button)
            assert manager.value is Theme.DARK
            _click(button)
            assert manager.value is Theme.SYSTEM
            _click(button)
            assert manager.value is Theme.LIGHT
            _assert_no_theme_attr(root, result.to_html())


class TestUiLayout008ValidationParity:
    """API validation and three-namespace parity for all 15 components."""

    def test_icon_button_blank_aria_label_rejected(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.headless as headless_ns

        for namespace in (headless_ns, ui_ns):
            component = namespace.IconButton
            for blank in ("", "   "):

                @define_component(custom_element_name=_next_page_name("test-uilayout008-icon-blank"))
                def Page(ctx: ComponentContext[None], _component: Any = component, _blank: str = blank) -> Any:
                    return _component(cast("Any", {"aria_label": _blank}))

                with pytest.raises(ValueError, match="aria_label"), TestRenderer.render(Page):
                    pass

    def test_button_and_icon_button_invalid_variant_and_size_rejected(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.headless as headless_ns

        for namespace in (headless_ns, ui_ns):
            for name in ("Button", "IconButton"):
                component = getattr(namespace, name)
                base: dict[str, Any] = {}
                if name == "IconButton":
                    base["aria_label"] = "Settings"

                @define_component(custom_element_name=_next_page_name("test-uilayout008-bad-variant"))
                def VariantPage(
                    ctx: ComponentContext[None],
                    _component: Any = component,
                    _base: dict[str, Any] = base,
                ) -> Any:
                    return _component(cast("Any", {**_base, "variant": "neon"}))

                with pytest.raises(ValueError, match="variant"), TestRenderer.render(VariantPage):
                    pass

                @define_component(custom_element_name=_next_page_name("test-uilayout008-bad-size"))
                def SizePage(
                    ctx: ComponentContext[None],
                    _component: Any = component,
                    _base: dict[str, Any] = base,
                ) -> Any:
                    return _component(cast("Any", {**_base, "size": "xl"}))

                with pytest.raises(ValueError, match="size"), TestRenderer.render(SizePage):
                    pass

    def test_theme_switch_without_theme_manager_raises_lookup_error(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.headless as headless_ns

        for namespace in (headless_ns, ui_ns):
            component = namespace.ThemeSwitch

            @define_component(custom_element_name=_next_page_name("test-uilayout008-theme-no-manager"))
            def Page(ctx: ComponentContext[None], _component: Any = component) -> Any:
                return _component({"mode": "toggle"})

            with pytest.raises(LookupError, match="ThemeManager"), TestRenderer.render(Page):
                pass

    def test_three_namespace_identity_for_all_components(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        for name in _ALL_COMPONENTS:
            assert getattr(ui_ns, name) is getattr(components_ns, name), name
            assert getattr(ui_ns, name) is not getattr(headless_ns, name), name

    def test_custom_element_names_for_all_components(self) -> None:
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        for name in _ALL_COMPONENTS:
            kebab = _KEBAB_NAMES[name]
            assert getattr(headless_ns, name).custom_element_name == f"headless-{kebab}", name
            assert getattr(components_ns, name).custom_element_name == f"webcompy-{kebab}", name

    def test_cls_and_part_cls_append_after_defaults_for_all_components(self) -> None:
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        minimal_props: dict[str, dict[str, Any]] = {
            "AppShell": {},
            "Avatar": {"name": "Ada Lovelace"},
            "Button": {},
            "ButtonGroup": {"aria_label": "Actions"},
            "Code": {},
            "Container": {"size": "md"},
            "Divider": {"orientation": "horizontal"},
            "Grid": {"columns": 2, "gap": "1rem"},
            "Heading": {"level": 2},
            "IconButton": {"aria_label": "Settings"},
            "Kbd": {},
            "Sidebar": {"aria_label": "Primary"},
            "Stack": {"direction": "vertical", "gap": "1rem"},
            "Text": {"variant": "body"},
            "ThemeSwitch": {"mode": "toggle", "aria_label": "Theme"},
        }
        part_props: dict[str, dict[str, str]] = {
            "AppShell": {
                "cls_header": "user-appshell-header",
                "cls_sidebar": "user-appshell-sidebar",
                "cls_main": "user-appshell-main",
            },
            "Avatar": {"cls_fallback": "user-avatar-fallback"},
            "Button": {},
            "ButtonGroup": {},
            "Code": {},
            "Container": {},
            "Divider": {},
            "Grid": {},
            "Heading": {},
            "IconButton": {},
            "Kbd": {},
            "Sidebar": {"cls_toggle": "user-sidebar-toggle", "cls_region": "user-sidebar-region"},
            "Stack": {},
            "Text": {},
            "ThemeSwitch": {},
        }
        slots_by_name: dict[str, Any] = {
            "AppShell": {
                "header": lambda: "HDR",
                "sidebar": lambda: "SIDE",
                "main": lambda: "MAIN",
            },
            "Avatar": {"default": lambda: "BODY"},
            "Button": {"default": lambda: "BODY"},
            "ButtonGroup": {"default": lambda: "BODY"},
            "Code": {"default": lambda: "BODY"},
            "Container": {"default": lambda: "BODY"},
            "Divider": None,
            "Grid": {"default": lambda: "BODY"},
            "Heading": {"default": lambda: "BODY"},
            "IconButton": {"default": lambda: "BODY", "icon": lambda: "BODY"},
            "Kbd": {"default": lambda: "BODY"},
            "Sidebar": {"default": lambda: "NAV"},
            "Stack": {"default": lambda: "BODY"},
            "Text": {"default": lambda: "BODY"},
            "ThemeSwitch": None,
        }
        for namespace_label, namespace in (("headless", headless_ns), ("themed", components_ns)):
            for name in _ALL_COMPONENTS:
                root_token = f"user-{_KEBAB_NAMES[name]}-root"
                props: dict[str, Any] = {**minimal_props[name], **part_props[name], "cls": root_token}
                manager = _make_theme_manager(Theme.LIGHT) if name == "ThemeSwitch" else None
                html_text = _render_html(
                    getattr(namespace, name),
                    props,
                    slots_by_name[name],
                    f"test-uilayout008-cls-{namespace_label}-{_KEBAB_NAMES[name]}",
                    theme_manager=manager,
                )
                for token in props.values():
                    if isinstance(token, str) and token.startswith("user-"):
                        assert token in html_text, (namespace_label, name, token)
                prefix = "webcompy-headless-" if namespace_label == "headless" else "webcompy-"
                framework_class = f"{prefix}{_KEBAB_NAMES[name]}"
                assert html_text.index(framework_class) < html_text.index(root_token), (namespace_label, name)

    def test_avatar_cls_img_and_cls_fallback_append_after_defaults(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.headless as headless_ns

        for namespace_label, namespace in (("headless", headless_ns), ("themed", ui_ns)):
            prefix = "webcompy-headless-" if namespace_label == "headless" else "webcompy-"
            framework_class = f"{prefix}avatar"
            img_html = _render_html(
                namespace.Avatar,
                {"src": "/ada.png", "name": "Ada Lovelace", "cls_img": "user-avatar-img"},
                {"default": lambda: "BODY"},
                f"test-uilayout008-avatar-img-{namespace_label}",
            )
            assert "user-avatar-img" in img_html, namespace_label
            assert img_html.index(framework_class) < img_html.index("user-avatar-img"), namespace_label
            fallback_html = _render_html(
                namespace.Avatar,
                {"name": "Ada Lovelace", "cls_fallback": "user-avatar-fallback"},
                {"default": lambda: "BODY"},
                f"test-uilayout008-avatar-fallback-{namespace_label}",
            )
            assert "user-avatar-fallback" in fallback_html, namespace_label
            assert fallback_html.index(framework_class) < fallback_html.index("user-avatar-fallback"), namespace_label

    def test_legacy_class_name_rejected_for_all_components(self) -> None:
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        for namespace in (headless_ns, components_ns):
            for name in _ALL_COMPONENTS:
                component = getattr(namespace, name)

                @define_component(custom_element_name=_next_page_name("test-uilayout008-legacy"))
                def Page(ctx: ComponentContext[None], _component: Any = component) -> Any:
                    return _component(cast("Any", {"class_name": "legacy"}))

                with pytest.raises(TypeError, match="class_name"), TestRenderer.render(Page):
                    pass

    def test_legacy_part_class_props_rejected_for_multipart_components(self) -> None:
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        cases = (
            ("AppShell", "class_header"),
            ("Avatar", "class_img"),
            ("Avatar", "class_fallback"),
            ("Sidebar", "class_toggle"),
            ("Sidebar", "class_region"),
        )
        for namespace in (headless_ns, components_ns):
            for name, key in cases:
                component = getattr(namespace, name)

                @define_component(custom_element_name=_next_page_name("test-uilayout008-legacy-part"))
                def Page(
                    ctx: ComponentContext[None],
                    _component: Any = component,
                    _key: str = key,
                ) -> Any:
                    return _component(cast("Any", {_key: "legacy"}))

                with pytest.raises(TypeError, match=key), TestRenderer.render(Page):
                    pass

    @pytest.mark.parametrize("name", ["Code", "Container", "Grid", "Heading", "Kbd", "Stack", "Text"])
    def test_headless_components_flatten_tuple_slots(self, name: str) -> None:
        import webcompy.ui.headless as headless_ns
        from webcompy.elements import span

        component = getattr(headless_ns, name)

        @define_component(custom_element_name=_next_page_name(f"test-tuple-slot-{name.lower()}"))
        def Page(ctx: ComponentContext[None], _component: Any = component) -> Any:
            return _component({}, slots={"default": lambda: (span["a"], span["b"])})

        with TestRenderer.render(Page) as result:
            spans = _find_all(result.body_node, lambda n: getattr(n, "nodeName", "") == "SPAN")
            assert len(spans) == 2
            assert spans[0].textContent == "a"
            assert spans[1].textContent == "b"
