"""Unit tests for Combobox and RangeSlider (browserless via TestRenderer)."""

from __future__ import annotations

import contextlib
import re
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY
from webcompy.signal import Signal
from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing import TestRenderer, create_test_app, render_app_html, run_sync

_page_counter = 0

_OPTIONS: list[dict[str, Any]] = [
    {"value": "apple", "label": "Apple"},
    {"value": "banana", "label": "Banana"},
    {"value": "apricot", "label": "Apricot"},
    {"value": "cherry", "label": "Cherry"},
]

_KEYBOARD_OPTIONS: list[dict[str, Any]] = [
    {"value": "apple", "label": "Apple"},
    {"value": "banana", "label": "Banana", "disabled": True},
    {"value": "apricot", "label": "Apricot"},
    {"value": "cherry", "label": "Cherry"},
]


def _next_page_name(prefix: str) -> str:
    global _page_counter
    _page_counter += 1
    return f"{prefix}-{_page_counter}"


@pytest.fixture
def live_client(monkeypatch: pytest.MonkeyPatch):
    """Enable Teleport relocation against the fake document body."""
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    if node is None:
        return found
    stack: list[Any] = [node]
    while stack:
        current = stack.pop()
        if current is None:
            continue
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for i in range(children.length - 1, -1, -1):
                stack.append(children[i])
    return found


def _all_nodes(result: Any) -> list[Any]:
    seen: set[int] = set()
    nodes: list[Any] = []
    roots: list[Any] = []
    body = result.body_node
    if body is not None:
        roots.append(body)
    roots.append(result._root_node)
    for root in roots:
        for node in _find_all(root, lambda _n: True):
            if id(node) not in seen:
                seen.add(id(node))
                nodes.append(node)
    return nodes


def _find_all_result(result: Any, predicate: Any) -> list[Any]:
    return [node for node in _all_nodes(result) if predicate(node)]


def _by_role(result: Any, role: str) -> list[Any]:
    return _find_all_result(result, lambda n: n.getAttribute("role") == role)


def _combobox(result: Any) -> Any:
    found = _by_role(result, "combobox")
    assert found, "expected an element with role='combobox'"
    return found[0]


def _listbox(result: Any) -> Any:
    found = _by_role(result, "listbox")
    return found[0] if found else None


def _options(result: Any) -> list[Any]:
    return _by_role(result, "option")


def _option_labels(result: Any) -> list[str]:
    return [(node.textContent or "").strip() for node in _options(result)]


def _option_by_label(result: Any, label: str) -> Any:
    for node in _options(result):
        if (node.textContent or "").strip() == label:
            return node
    raise AssertionError(f"expected an option labelled {label!r}")


def _is_descendant(node: Any, ancestor: Any) -> bool:
    current = getattr(node, "parentNode", None)
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        if current is ancestor:
            return True
        seen.add(id(current))
        current = getattr(current, "parentNode", None)
    return False


def _search_input(result: Any) -> Any:
    combo = _combobox(result)
    if getattr(combo, "nodeName", "").upper() == "INPUT":
        return combo
    inputs = _find_all(combo, lambda n: getattr(n, "nodeName", "").upper() == "INPUT")
    return inputs[0] if inputs else combo


def _active_option(result: Any) -> Any:
    combo = _combobox(result)
    active_id = combo.getAttribute("aria-activedescendant")
    options = _options(result)
    if active_id:
        for node in options:
            if node.getAttribute("id") == active_id:
                return node
    for node in options:
        if node.getAttribute("data-active") == "true":
            return node
    for node in options:
        if node.getAttribute("aria-selected") == "true":
            return node
    return None


def _dispatch(node: Any, event_type: str, key: str | None = None) -> None:
    event = VirtualDOMEvent(event_type, bubbles=True, cancelable=True)
    if key is not None:
        cast("Any", event).key = key
    node.dispatchEvent(event)


def _press_key(result: Any, key: str) -> None:
    _dispatch(_search_input(result), "keydown", key=key)


def _type_query(result: Any, text: str) -> None:
    node = _search_input(result)
    node.value = text
    _dispatch(node, "input")


def _drain(result: Any) -> None:
    scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    if scheduler is not None:
        run_sync(scheduler.drain())
    transition_port = result.transition_port
    if transition_port is not None:
        with contextlib.suppress(Exception):
            transition_port.flush_frame()
    if scheduler is not None:
        run_sync(scheduler.drain())


def _page(factory: Any) -> Any:
    @define_component(custom_element_name=_next_page_name("test-uiadv-page"))
    def Page(ctx: ComponentContext[Any], _factory: Any = factory) -> Any:
        return _factory()

    return Page


def _render(factory: Any) -> Any:
    return TestRenderer.render(_page(factory))


def _element(component: Any, props: dict[str, Any]) -> Any:
    return lambda: component(cast("Any", dict(props)))


def _render_raises(factory: Any, exc_type: Any, match: str) -> None:
    with pytest.raises(exc_type, match=match), _render(factory):
        pass


def _classes(node: Any) -> list[str]:
    raw = (node.getAttribute("class") or "") if node is not None else ""
    return str(raw).split()


def _assert_user_after_framework(node: Any, user: str, framework: str | None = None) -> None:
    classes = _classes(node)
    assert user in classes, f"expected user class {user!r} in {classes!r}"
    user_index = classes.index(user)
    assert user_index > 0, f"user class {user!r} must follow default classes in {classes!r}"
    if framework is not None:
        assert framework in classes, f"expected framework class {framework!r} in {classes!r}"
        assert classes.index(framework) < user_index
    else:
        assert any(token.startswith("webcompy-") for token in classes[:user_index])


def _by_user_class(result: Any, user: str) -> Any:
    found = _find_all_result(result, lambda n: user in _classes(n))
    assert found, f"expected an element carrying user class {user!r}"
    return found[0]


def _is_disabled(node: Any) -> bool:
    return (
        node.getAttribute("disabled") is not None
        or bool(getattr(node, "disabled", False))
        or node.getAttribute("aria-disabled") == "true"
    )


def _close_callbacks(open_sig: Any, closes: list[str], open_changes: list[bool]) -> tuple[Any, Any]:
    def _on_close() -> None:
        closes.append("close")
        open_sig.value = False

    def _on_open_change(value: bool) -> None:
        open_changes.append(bool(value))
        open_sig.value = bool(value)

    return _on_close, _on_open_change


def _ssr_html(component: Any, props: dict[str, Any]) -> str:
    @define_component(custom_element_name=_next_page_name("test-uiadv-ssr-page"))
    def Page(ctx: ComponentContext[Any], _component: Any = component, _props: Any = props) -> Any:
        return _component(cast("Any", dict(_props)))

    app = create_test_app(root_component=Page)
    return render_app_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
    )


def _tags_with_role(html_text: str, role: str) -> list[str]:
    return re.findall(r"<[^>]*role=\"" + re.escape(role) + r"\"[^>]*>", html_text)


@pytest.mark.spec("TEST-UIADV-001")
class TestCombobox:
    """Combobox ARIA, Teleport listbox, search modes, keyboard, Chips, cleanup."""

    def test_closed_combobox_omits_listbox_refs_and_reports_collapsed(self) -> None:
        from webcompy.ui.headless import Combobox

        open_sig: Signal[bool] = Signal(False)
        value_sig: Signal[str] = Signal("")
        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": value_sig,
            "open": open_sig,
            "placeholder": "Pick a fruit",
            "aria_label": "Fruit",
            "id": "fruit-picker",
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            combo = _combobox(result)
            assert combo.getAttribute("aria-expanded") == "false"
            assert combo.getAttribute("aria-controls") is None
            assert combo.getAttribute("aria-activedescendant") is None
            assert _listbox(result) is None
            search_input = _search_input(result)
            assert search_input.getAttribute("placeholder") == "Pick a fruit"
            labelled = search_input if search_input.getAttribute("aria-label") else combo
            assert labelled.getAttribute("aria-label") == "Fruit"
            identified = search_input if search_input.getAttribute("id") == "fruit-picker" else combo
            assert identified.getAttribute("id") == "fruit-picker"

    def test_open_listbox_teleports_to_body_and_wires_aria_controls(self, live_client) -> None:
        from webcompy.ui.headless import Combobox

        open_sig: Signal[bool] = Signal(True)
        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": Signal(""),
            "open": open_sig,
            "placement": "bottom",
            "align": "start",
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            listbox = _listbox(result)
            assert listbox is not None, "expected a teleported role='listbox'"
            assert result.body_node is not None
            assert _is_descendant(listbox, result.body_node)
            assert not _is_descendant(listbox, result._root_node)
            combo = _combobox(result)
            assert combo.getAttribute("aria-expanded") == "true"
            listbox_id = listbox.getAttribute("id")
            assert listbox_id
            assert combo.getAttribute("aria-controls") == listbox_id
            assert _option_labels(result) == ["Apple", "Banana", "Apricot", "Cherry"]

    def test_placement_and_align_reflected_on_listbox(self, live_client) -> None:
        from webcompy.ui import Combobox

        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": Signal(""),
            "open": Signal(True),
            "placement": "top",
            "align": "end",
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            listbox = _listbox(result)
            assert listbox is not None
            assert listbox.getAttribute("data-placement") == "top"
            assert listbox.getAttribute("data-align") == "end"

    def test_positioning_none_emits_no_inline_style(self, live_client) -> None:
        from webcompy.ui.headless import Combobox

        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": Signal(""),
            "open": Signal(True),
            "placement": "bottom",
            "align": "start",
            "positioning": "none",
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            listbox = _listbox(result)
            assert listbox is not None
            assert listbox.getAttribute("style") is None

    def test_ssr_closed_combobox_and_open_listbox_have_no_anchor_styles(self) -> None:
        from webcompy.ui.headless import Combobox

        closed_html = _ssr_html(
            Combobox,
            {
                "options": list(_OPTIONS),
                "value": Signal(""),
                "open": Signal(False),
                "positioning": "anchor",
                "placement": "bottom",
                "align": "start",
            },
        )
        combo_tags = _tags_with_role(closed_html, "combobox")
        assert combo_tags, "expected SSR output to contain role='combobox'"
        assert 'aria-expanded="false"' in combo_tags[0]
        assert "aria-controls" not in combo_tags[0]
        assert "aria-activedescendant" not in combo_tags[0]
        assert "style=" not in combo_tags[0]

        open_html = _ssr_html(
            Combobox,
            {
                "options": list(_OPTIONS),
                "value": Signal(""),
                "open": Signal(True),
                "positioning": "anchor",
                "placement": "bottom",
                "align": "start",
            },
        )
        for tag in _tags_with_role(open_html, "listbox"):
            assert "style=" not in tag

    def test_client_search_filters_case_insensitive_substring(self, live_client) -> None:
        from webcompy.ui.headless import Combobox

        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": Signal(""),
            "open": Signal(True),
            "search_mode": "client",
            "empty_text": "No matches",
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            assert _option_labels(result) == ["Apple", "Banana", "Apricot", "Cherry"]
            _type_query(result, "AP")
            _drain(result)
            assert _option_labels(result) == ["Apple", "Apricot"]
            _type_query(result, "ban")
            _drain(result)
            assert _option_labels(result) == ["Banana"]
            _type_query(result, "zzz")
            _drain(result)
            assert _option_labels(result) == []
            listbox = _listbox(result)
            assert listbox is not None
            assert "No matches" in (listbox.textContent or "")
            _type_query(result, "")
            _drain(result)
            assert _option_labels(result) == ["Apple", "Banana", "Apricot", "Cherry"]

    def test_external_search_leaves_options_unfiltered_and_notifies(self, live_client) -> None:
        from webcompy.ui.headless import Combobox

        options_sig: Signal[Any] = Signal(list(_OPTIONS))
        searches: list[str] = []
        props: dict[str, Any] = {
            "options": options_sig,
            "value": Signal(""),
            "open": Signal(True),
            "search_mode": "external",
            "on_search": searches.append,
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            assert _option_labels(result) == ["Apple", "Banana", "Apricot", "Cherry"]
            _type_query(result, "ap")
            _drain(result)
            assert searches == ["ap"]
            assert _option_labels(result) == ["Apple", "Banana", "Apricot", "Cherry"]
            options_sig.value = [_OPTIONS[0], _OPTIONS[2]]
            _drain(result)
            assert _option_labels(result) == ["Apple", "Apricot"]

    def test_keyboard_navigation_skips_disabled_and_enter_selects(self, live_client) -> None:
        from webcompy.ui.headless import Combobox

        open_sig: Signal[bool] = Signal(True)
        value_sig: Signal[str] = Signal("")
        changes: list[Any] = []
        closes: list[str] = []
        open_changes: list[bool] = []
        on_close, on_open_change = _close_callbacks(open_sig, closes, open_changes)

        def _on_change(value: Any) -> None:
            changes.append(value)
            value_sig.value = value

        props: dict[str, Any] = {
            "options": list(_KEYBOARD_OPTIONS),
            "value": value_sig,
            "on_change": _on_change,
            "open": open_sig,
            "on_close": on_close,
            "on_open_change": on_open_change,
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            _press_key(result, "ArrowDown")
            _drain(result)
            assert _active_option(result) is _option_by_label(result, "Apple")
            _press_key(result, "ArrowDown")
            _drain(result)
            assert _active_option(result) is _option_by_label(result, "Apricot")
            _press_key(result, "ArrowDown")
            _drain(result)
            assert _active_option(result) is _option_by_label(result, "Cherry")
            _press_key(result, "ArrowUp")
            _drain(result)
            assert _active_option(result) is _option_by_label(result, "Apricot")
            _press_key(result, "Home")
            _drain(result)
            assert _active_option(result) is _option_by_label(result, "Apple")
            _press_key(result, "End")
            _drain(result)
            assert _active_option(result) is _option_by_label(result, "Cherry")
            combo = _combobox(result)
            active_id = combo.getAttribute("aria-activedescendant")
            assert active_id == _option_by_label(result, "Cherry").getAttribute("id")
            _press_key(result, "Enter")
            _drain(result)
            assert changes == ["cherry"]
            assert value_sig.value == "cherry"
            assert open_sig.value is False
            assert _listbox(result) is None
            assert _combobox(result).getAttribute("aria-expanded") == "false"

    def test_escape_closes_listbox_once(self, live_client) -> None:
        from webcompy.ui.headless import Combobox

        open_sig: Signal[bool] = Signal(True)
        closes: list[str] = []
        open_changes: list[bool] = []
        on_close, on_open_change = _close_callbacks(open_sig, closes, open_changes)
        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": Signal(""),
            "open": open_sig,
            "on_close": on_close,
            "on_open_change": on_open_change,
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            assert _listbox(result) is not None
            _press_key(result, "Escape")
            _drain(result)
            assert closes == ["close"]
            assert open_changes == [False]
            assert open_sig.value is False
            assert _listbox(result) is None
            combo = _combobox(result)
            assert combo.getAttribute("aria-expanded") == "false"
            assert combo.getAttribute("aria-controls") is None
            assert combo.getAttribute("aria-activedescendant") is None

    def test_clicking_option_selects_single_value_and_closes(self, live_client) -> None:
        from webcompy.ui import Combobox

        open_sig: Signal[bool] = Signal(True)
        value_sig: Signal[str] = Signal("")
        changes: list[Any] = []
        closes: list[str] = []
        open_changes: list[bool] = []
        on_close, on_open_change = _close_callbacks(open_sig, closes, open_changes)

        def _on_change(value: Any) -> None:
            changes.append(value)
            value_sig.value = value

        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": value_sig,
            "on_change": _on_change,
            "open": open_sig,
            "on_close": on_close,
            "on_open_change": on_open_change,
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            _dispatch(_option_by_label(result, "Banana"), "click")
            _drain(result)
            assert changes == ["banana"]
            assert value_sig.value == "banana"
            assert open_sig.value is False
            assert _listbox(result) is None

    def test_disabled_option_click_does_not_select(self, live_client) -> None:
        from webcompy.ui.headless import Combobox

        open_sig: Signal[bool] = Signal(True)
        value_sig: Signal[str] = Signal("")
        changes: list[Any] = []
        props: dict[str, Any] = {
            "options": list(_KEYBOARD_OPTIONS),
            "value": value_sig,
            "on_change": changes.append,
            "open": open_sig,
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            _dispatch(_option_by_label(result, "Banana"), "click")
            _drain(result)
            assert changes == []
            assert value_sig.value == ""
            assert _listbox(result) is not None

    def test_multiple_chips_select_two_and_remove_one(self, live_client) -> None:
        from webcompy.ui.headless import Combobox

        open_sig: Signal[bool] = Signal(True)
        value_sig: Signal[Any] = Signal(["apple"])
        changes: list[Any] = []

        def _on_change(value: Any) -> None:
            copied = list(value) if isinstance(value, (list, tuple)) else value
            changes.append(copied)
            value_sig.value = copied

        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": value_sig,
            "on_change": _on_change,
            "multiple": True,
            "open": open_sig,
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)

            def _remove_buttons() -> list[Any]:
                buttons = _find_all(
                    result._root_node,
                    lambda n: getattr(n, "nodeName", "").upper() == "BUTTON",
                )
                return [
                    button
                    for button in buttons
                    if "remove" in ((button.getAttribute("aria-label") or "").lower())
                    or (button.textContent or "").strip() in {"\u00d7", "\u2715", "x", "X"}
                ]

            assert len(_remove_buttons()) == 1
            _dispatch(_option_by_label(result, "Banana"), "click")
            _drain(result)
            assert value_sig.value == ["apple", "banana"]
            assert changes[-1] == ["apple", "banana"]
            assert len(_remove_buttons()) == 2
            root_text = result._root_node.textContent or ""
            assert "Apple" in root_text
            assert "Banana" in root_text
            _dispatch(_remove_buttons()[0], "click")
            _drain(result)
            assert value_sig.value == ["banana"]
            assert changes[-1] == ["banana"]
            assert len(_remove_buttons()) == 1

    def test_simulated_outside_click_closes_and_tears_down_listeners(self, live_client) -> None:
        from webcompy.ui.headless import Combobox
        from webcompy_testing._dom import FakeDOMNode

        open_sig: Signal[bool] = Signal(True)
        closes: list[str] = []
        open_changes: list[bool] = []
        on_close, on_open_change = _close_callbacks(open_sig, closes, open_changes)
        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": Signal(""),
            "open": open_sig,
            "on_close": on_close,
            "on_open_change": on_open_change,
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            assert _listbox(result) is not None
            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom_port is not None
            open_click_listeners = len(getattr(dom_port, "_document_listeners", {}).get("click", []))
            assert open_click_listeners >= 1
            outsider = FakeDOMNode("div")
            outsider.setAttribute("id", "combobox-outsider")
            dom_port.dispatch_document_event("click", {"target": outsider})
            _drain(result)
            assert closes == ["close"]
            assert open_changes == [False]
            assert open_sig.value is False
            assert _listbox(result) is None
            combo = _combobox(result)
            assert combo.getAttribute("aria-expanded") == "false"
            assert combo.getAttribute("aria-controls") is None
            closed_click_listeners = len(getattr(dom_port, "_document_listeners", {}).get("click", []))
            assert closed_click_listeners < open_click_listeners
            dom_port.dispatch_document_event("click", {"target": outsider})
            _drain(result)
            assert closes == ["close"]

    def test_listeners_tear_down_on_unmount(self, live_client) -> None:
        from webcompy.ui.headless import Combobox
        from webcompy_testing._dom import FakeDOMNode

        open_sig: Signal[bool] = Signal(True)
        closes: list[str] = []
        open_changes: list[bool] = []
        on_close, on_open_change = _close_callbacks(open_sig, closes, open_changes)
        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": Signal(""),
            "open": open_sig,
            "on_close": on_close,
            "on_open_change": on_open_change,
        }
        dom_port_holder: dict[str, Any] = {}
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom_port is not None
            dom_port_holder["port"] = dom_port
            open_click_listeners = len(getattr(dom_port, "_document_listeners", {}).get("click", []))
            assert open_click_listeners >= 1
            result._instance._remove_element()
            _drain(result)
            unmounted_click_listeners = len(getattr(dom_port, "_document_listeners", {}).get("click", []))
            assert unmounted_click_listeners < open_click_listeners
            outsider = FakeDOMNode("div")
            outsider.setAttribute("id", "combobox-unmount-outsider")
            dom_port.dispatch_document_event("click", {"target": outsider})
            _drain(result)
            assert closes == []

    def test_clicking_control_opens_uncontrolled_combobox(self, live_client) -> None:
        from webcompy.ui.headless import Combobox

        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": Signal(""),
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            assert _combobox(result).getAttribute("aria-expanded") == "false"
            assert _listbox(result) is None
            _dispatch(_search_input(result), "click")
            _drain(result)
            assert _combobox(result).getAttribute("aria-expanded") == "true"
            assert _listbox(result) is not None

    def test_controlled_parent_declining_close_receives_second_escape(self, live_client) -> None:
        from webcompy.ui.headless import Combobox

        open_sig: Signal[bool] = Signal(True)
        closes: list[str] = []
        open_changes: list[bool] = []

        def _on_close() -> None:
            closes.append("close")

        def _on_open_change(value: bool) -> None:
            open_changes.append(bool(value))

        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": Signal(""),
            "open": open_sig,
            "on_close": _on_close,
            "on_open_change": _on_open_change,
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            assert _listbox(result) is not None
            _press_key(result, "Escape")
            _drain(result)
            assert closes == ["close"]
            assert open_changes == [False]
            assert open_sig.value is True
            _press_key(result, "Escape")
            _drain(result)
            assert closes == ["close", "close"]
            assert open_changes == [False, False]
            assert open_sig.value is True

    def test_filtered_keyboard_navigation_and_enter_select_correct_option(self, live_client) -> None:
        from webcompy.ui.headless import Combobox

        open_sig: Signal[bool] = Signal(True)
        value_sig: Signal[str] = Signal("")
        changes: list[Any] = []
        closes: list[str] = []
        open_changes: list[bool] = []
        on_close, on_open_change = _close_callbacks(open_sig, closes, open_changes)

        def _on_change(value: Any) -> None:
            changes.append(value)
            value_sig.value = value

        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": value_sig,
            "on_change": _on_change,
            "open": open_sig,
            "on_close": on_close,
            "on_open_change": on_open_change,
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            _type_query(result, "ap")
            _drain(result)
            assert _option_labels(result) == ["Apple", "Apricot"]
            _press_key(result, "ArrowDown")
            _drain(result)
            apple = _option_by_label(result, "Apple")
            apricot = _option_by_label(result, "Apricot")
            assert _combobox(result).getAttribute("aria-activedescendant") == apple.getAttribute("id")
            assert apple.getAttribute("data-active") == "true"
            assert apricot.getAttribute("data-active") == "false"
            _press_key(result, "ArrowDown")
            _drain(result)
            assert _combobox(result).getAttribute("aria-activedescendant") == apricot.getAttribute("id")
            assert apricot.getAttribute("data-active") == "true"
            assert apple.getAttribute("data-active") == "false"
            _press_key(result, "Enter")
            _drain(result)
            assert changes == ["apricot"]
            assert value_sig.value == "apricot"
            assert open_sig.value is False
            assert _listbox(result) is None

        rich_options: list[dict[str, Any]] = [
            {"value": "banana", "label": "Banana"},
            {"value": "alpha", "label": "Alpha"},
            {"value": "cherry", "label": "Cherry"},
            {"value": "alpaca", "label": "Alpaca", "disabled": True},
            {"value": "alps", "label": "Alps"},
            {"value": "almond", "label": "Almond"},
        ]
        open_sig2: Signal[bool] = Signal(True)
        value_sig2: Signal[str] = Signal("")
        changes2: list[Any] = []
        closes2: list[str] = []
        open_changes2: list[bool] = []
        on_close2, on_open_change2 = _close_callbacks(open_sig2, closes2, open_changes2)

        def _on_change2(value: Any) -> None:
            changes2.append(value)
            value_sig2.value = value

        props2: dict[str, Any] = {
            "options": rich_options,
            "value": value_sig2,
            "on_change": _on_change2,
            "open": open_sig2,
            "on_close": on_close2,
            "on_open_change": on_open_change2,
        }
        with _render(_element(Combobox, props2)) as result:
            _drain(result)
            _type_query(result, "al")
            _drain(result)
            assert _option_labels(result) == ["Alpha", "Alpaca", "Alps", "Almond"]
            alpha = _option_by_label(result, "Alpha")
            alps = _option_by_label(result, "Alps")
            almond = _option_by_label(result, "Almond")
            _press_key(result, "ArrowDown")
            _drain(result)
            assert _combobox(result).getAttribute("aria-activedescendant") == alpha.getAttribute("id")
            assert alpha.getAttribute("data-active") == "true"
            _press_key(result, "ArrowDown")
            _drain(result)
            assert _combobox(result).getAttribute("aria-activedescendant") == alps.getAttribute("id")
            assert alps.getAttribute("data-active") == "true"
            assert almond.getAttribute("data-active") == "false"
            _press_key(result, "End")
            _drain(result)
            assert _combobox(result).getAttribute("aria-activedescendant") == almond.getAttribute("id")
            assert almond.getAttribute("data-active") == "true"
            _press_key(result, "Home")
            _drain(result)
            assert _combobox(result).getAttribute("aria-activedescendant") == alpha.getAttribute("id")
            assert alpha.getAttribute("data-active") == "true"
            _press_key(result, "ArrowDown")
            _drain(result)
            assert _combobox(result).getAttribute("aria-activedescendant") == alps.getAttribute("id")
            assert alps.getAttribute("data-active") == "true"
            _press_key(result, "Enter")
            _drain(result)
            assert changes2 == ["alps"]
            assert value_sig2.value == "alps"
            assert open_sig2.value is False

    def test_setup_overlay_anchor_stops_retrying_after_cleanup_even_when_reopened(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from webcompy.ui.headless import _overlay_utils

        monkeypatch.setattr(_overlay_utils, "_overlay_live_client", lambda: True)
        open_state: list[bool] = [True]
        target_available: list[bool] = [False]
        style_calls: list[tuple[str, str]] = []
        queued: list[Any] = []

        class _StubRect:
            top = 10.0
            bottom = 40.0
            left = 20.0
            right = 120.0
            width = 100.0
            height = 30.0

        class _StubTrigger:
            def getBoundingClientRect(self) -> Any:
                return _StubRect()

        class _StubTarget:
            def setAttribute(self, name: str, value: str) -> None:
                style_calls.append((name, value))

        class _StubDom:
            def get_element_by_id(self, element_id: str) -> Any:
                if element_id == "combo-trigger":
                    return _StubTrigger()
                if element_id == "combo-target" and target_available[0]:
                    return _StubTarget()
                return None

            def add_document_event_listener(self, event_type: str, handler: Any, *, capture: bool = False) -> Any:
                del event_type, handler, capture
                return lambda: None

        class _StubHost:
            def schedule_macro_task(self, callback: Any) -> None:
                queued.append(callback)

            def add_window_event_listener(self, event_type: str, handler: Any) -> Any:
                del event_type, handler
                return lambda: None

        cleanup = _overlay_utils.setup_overlay_anchor(
            trigger_id="combo-trigger",
            target_id="combo-target",
            placement="bottom",
            align="start",
            positioning="anchor",
            is_open=lambda: open_state[0],
            dom=_StubDom(),
            host=_StubHost(),
        )
        assert len(queued) == 1
        cleanup()
        open_state[0] = True
        target_available[0] = True
        executed = 0
        while queued:
            cb = queued.pop(0)
            cb()
            executed += 1
        assert executed == 1
        assert style_calls == []
        assert queued == []

    def test_single_select_displays_selected_label_and_reverts_on_cancel(self, live_client) -> None:
        from webcompy.ui import Combobox

        value_sig: Signal[str] = Signal("banana")
        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": value_sig,
            "placeholder": "Pick a fruit",
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            inp = _search_input(result)
            assert inp.getAttribute("value") == "Banana"

            _dispatch(inp, "click")
            _drain(result)
            assert _option_labels(result) == ["Apple", "Banana", "Apricot", "Cherry"]

            _type_query(result, "ap")
            _drain(result)
            assert _option_labels(result) == ["Apple", "Apricot"]

            _press_key(result, "Escape")
            _drain(result)
            assert _listbox(result) is None
            assert inp.getAttribute("value") == "Banana"
            assert inp.value == "Banana"

            _dispatch(inp, "click")
            _drain(result)
            _type_query(result, "ch")
            _drain(result)
            assert _option_labels(result) == ["Cherry"]
            _dispatch(inp, "blur")
            _drain(result)
            assert inp.getAttribute("value") == "Banana"
            assert inp.value == "Banana"

            _dispatch(_option_by_label(result, "Cherry"), "click")
            _drain(result)
            assert value_sig.value == "cherry"
            assert inp.getAttribute("value") == "Cherry"
            assert inp.value == "Cherry"

    def test_multiple_and_external_query_keep_query_display(self, live_client) -> None:
        from webcompy.ui import Combobox

        with _render(
            _element(
                Combobox,
                {"options": list(_OPTIONS), "value": Signal(["apple"]), "multiple": True, "open": Signal(True)},
            )
        ) as result:
            _drain(result)
            assert _search_input(result).getAttribute("value") == ""

        with _render(
            _element(
                Combobox,
                {"options": list(_OPTIONS), "value": Signal("banana"), "query": "zzz", "open": Signal(True)},
            )
        ) as result:
            _drain(result)
            assert _search_input(result).getAttribute("value") == "zzz"
            assert _option_labels(result) == []


def _range_inputs(result: Any) -> list[Any]:
    return _find_all_result(
        result,
        lambda n: getattr(n, "nodeName", "").upper() == "INPUT" and n.getAttribute("type") == "range",
    )


def _thumb_by_label(result: Any, label: str) -> Any:
    for node in _range_inputs(result):
        if node.getAttribute("aria-label") == label:
            return node
    raise AssertionError(f"expected a range thumb labelled {label!r}")


def _set_range(node: Any, value: Any) -> None:
    node.value = str(value)
    _dispatch(node, "input")


def _is_elevated(node: Any) -> bool:
    style = (node.getAttribute("style") or "").lower()
    return (
        "z-index" in style
        or node.getAttribute("data-active") == "true"
        or any("active" in token.lower() for token in _classes(node))
    )


@pytest.mark.spec("TEST-UIADV-002")
class TestRangeSlider:
    """RangeSlider dual thumbs, non-crossing clamps, bounds, overlapping access."""

    def test_dual_thumbs_expose_aria_value_attributes(self) -> None:
        from webcompy.ui.headless import RangeSlider

        value_sig: Signal[Any] = Signal((20, 80))
        props: dict[str, Any] = {
            "value": value_sig,
            "min": 0,
            "max": 100,
            "step": 1,
            "aria_label": "Score range",
            "aria_label_low": "Low",
            "aria_label_high": "High",
        }
        with _render(_element(RangeSlider, props)) as result:
            _drain(result)
            inputs = _range_inputs(result)
            assert len(inputs) == 2
            low = _thumb_by_label(result, "Low")
            high = _thumb_by_label(result, "High")
            assert low.getAttribute("aria-valuemin") == "0"
            assert low.getAttribute("aria-valuemax") == "80"
            assert low.getAttribute("aria-valuenow") == "20"
            assert high.getAttribute("aria-valuemin") == "20"
            assert high.getAttribute("aria-valuemax") == "100"
            assert high.getAttribute("aria-valuenow") == "80"
            assert low.getAttribute("min") == "0"
            assert low.getAttribute("max") == "100"
            assert high.getAttribute("min") == "0"
            assert high.getAttribute("max") == "100"
            group_labels = [
                n.getAttribute("aria-label")
                for n in _all_nodes(result)
                if n.getAttribute("aria-label") == "Score range"
            ]
            assert group_labels

    def test_low_above_high_clamps_to_high(self) -> None:
        from webcompy.ui import RangeSlider

        value_sig: Signal[Any] = Signal((20, 60))
        changes: list[Any] = []
        props: dict[str, Any] = {
            "value": value_sig,
            "on_change": changes.append,
            "min": 0,
            "max": 100,
            "step": 1,
            "aria_label_low": "Low",
            "aria_label_high": "High",
        }
        with _render(_element(RangeSlider, props)) as result:
            _drain(result)
            _set_range(_thumb_by_label(result, "Low"), 80)
            _drain(result)
            assert value_sig.value == (60, 60)
            assert changes == [(60, 60)]
            assert _thumb_by_label(result, "Low").getAttribute("aria-valuenow") == "60"
            assert _thumb_by_label(result, "High").getAttribute("aria-valuenow") == "60"

    def test_high_below_low_clamps_to_low(self) -> None:
        from webcompy.ui.headless import RangeSlider

        value_sig: Signal[Any] = Signal((50, 90))
        changes: list[Any] = []
        props: dict[str, Any] = {
            "value": value_sig,
            "on_change": changes.append,
            "min": 0,
            "max": 100,
            "step": 1,
            "aria_label_low": "Low",
            "aria_label_high": "High",
        }
        with _render(_element(RangeSlider, props)) as result:
            _drain(result)
            _set_range(_thumb_by_label(result, "High"), 20)
            _drain(result)
            assert value_sig.value == (50, 50)
            assert changes == [(50, 50)]

    def test_thumbs_clamp_to_min_and_max_bounds(self) -> None:
        from webcompy.ui.headless import RangeSlider

        value_sig: Signal[Any] = Signal((20, 80))
        changes: list[Any] = []
        props: dict[str, Any] = {
            "value": value_sig,
            "on_change": changes.append,
            "min": 10,
            "max": 90,
            "step": 1,
            "aria_label_low": "Low",
            "aria_label_high": "High",
        }
        with _render(_element(RangeSlider, props)) as result:
            _drain(result)
            _set_range(_thumb_by_label(result, "Low"), 0)
            _drain(result)
            assert value_sig.value == (10, 80)
            _set_range(_thumb_by_label(result, "High"), 999)
            _drain(result)
            assert value_sig.value == (10, 90)
            assert changes == [(10, 80), (10, 90)]

    def test_equal_thumbs_both_operable_with_focus_elevation(self) -> None:
        from webcompy.ui.headless import RangeSlider

        def _props(value_sig: Signal[Any]) -> dict[str, Any]:
            return {
                "value": value_sig,
                "min": 0,
                "max": 100,
                "step": 1,
                "aria_label_low": "Low",
                "aria_label_high": "High",
            }

        low_sig: Signal[Any] = Signal((50, 50))
        with _render(_element(RangeSlider, _props(low_sig))) as result:
            _drain(result)
            low = _thumb_by_label(result, "Low")
            high = _thumb_by_label(result, "High")
            assert not _is_disabled(low)
            assert not _is_disabled(high)
            assert _is_elevated(low) or _is_elevated(high)
            _dispatch(low, "focus")
            _drain(result)
            assert _is_elevated(_thumb_by_label(result, "Low"))
            _set_range(_thumb_by_label(result, "Low"), 40)
            _drain(result)
            assert low_sig.value == (40, 50)

        high_sig: Signal[Any] = Signal((50, 50))
        with _render(_element(RangeSlider, _props(high_sig))) as result:
            _drain(result)
            _dispatch(_thumb_by_label(result, "High"), "focus")
            _drain(result)
            assert _is_elevated(_thumb_by_label(result, "High"))
            _set_range(_thumb_by_label(result, "High"), 70)
            _drain(result)
            assert high_sig.value == (50, 70)

    def test_atomic_tuple_update_and_single_on_change(self) -> None:
        from webcompy.ui import RangeSlider

        value_sig: Signal[Any] = Signal((20, 80))
        changes: list[Any] = []
        props: dict[str, Any] = {
            "value": value_sig,
            "on_change": changes.append,
            "min": 0,
            "max": 100,
            "step": 1,
            "aria_label_low": "Low",
            "aria_label_high": "High",
        }
        with _render(_element(RangeSlider, props)) as result:
            _drain(result)
            _set_range(_thumb_by_label(result, "Low"), 30)
            _drain(result)
            assert isinstance(value_sig.value, tuple)
            assert value_sig.value == (30, 80)
            assert changes == [(30, 80)]
            assert _thumb_by_label(result, "Low").getAttribute("aria-valuenow") == "30"
            assert _thumb_by_label(result, "High").getAttribute("aria-valuenow") == "80"
            _set_range(_thumb_by_label(result, "High"), 70)
            _drain(result)
            assert value_sig.value == (30, 70)
            assert changes == [(30, 80), (30, 70)]

    def test_format_value_readout_and_disabled_thumbs(self) -> None:
        from webcompy.ui.headless import RangeSlider

        props: dict[str, Any] = {
            "value": Signal((20, 80)),
            "min": 0,
            "max": 100,
            "step": 1,
            "aria_label_low": "Low",
            "aria_label_high": "High",
            "format_value": lambda v: f"${v}",
            "cls_readout": "user-range-readout",
        }
        with _render(_element(RangeSlider, props)) as result:
            _drain(result)
            readout = _by_user_class(result, "user-range-readout")
            assert "$20" in (readout.textContent or "")
            assert "$80" in (readout.textContent or "")

        disabled_props: dict[str, Any] = {
            "value": Signal((20, 80)),
            "min": 0,
            "max": 100,
            "step": 1,
            "aria_label_low": "Low",
            "aria_label_high": "High",
            "disabled": True,
        }
        with _render(_element(RangeSlider, disabled_props)) as result:
            _drain(result)
            assert _is_disabled(_thumb_by_label(result, "Low"))
            assert _is_disabled(_thumb_by_label(result, "High"))

    def test_signal_backed_bounds_shift_sequentially_without_raising(self) -> None:
        from webcompy.ui.headless import RangeSlider

        value_sig: Signal[Any] = Signal((20, 80))
        min_sig: Signal[Any] = Signal(0)
        max_sig: Signal[Any] = Signal(100)
        props: dict[str, Any] = {
            "value": value_sig,
            "min": min_sig,
            "max": max_sig,
            "step": 1,
            "aria_label_low": "Low",
            "aria_label_high": "High",
        }
        with _render(_element(RangeSlider, props)) as result:
            _drain(result)
            min_sig.value = 200
            _drain(result)
            low = _thumb_by_label(result, "Low")
            high = _thumb_by_label(result, "High")
            assert low.getAttribute("min") == "0"
            assert low.getAttribute("max") == "100"
            assert high.getAttribute("min") == "0"
            assert high.getAttribute("max") == "100"
            assert low.getAttribute("aria-valuemin") == "0"
            assert low.getAttribute("aria-valuemax") == "80"
            assert high.getAttribute("aria-valuemin") == "20"
            assert high.getAttribute("aria-valuemax") == "100"

            max_sig.value = 300
            _drain(result)
            low = _thumb_by_label(result, "Low")
            high = _thumb_by_label(result, "High")
            assert low.getAttribute("min") == "200"
            assert low.getAttribute("max") == "300"
            assert high.getAttribute("min") == "200"
            assert high.getAttribute("max") == "300"
            assert low.getAttribute("aria-valuemin") == "200"
            assert low.getAttribute("aria-valuenow") == "200"
            assert high.getAttribute("aria-valuemax") == "300"
            assert high.getAttribute("aria-valuenow") == "200"

    def test_signal_backed_bounds_update_clamping_after_mount(self) -> None:
        from webcompy.ui.headless import RangeSlider

        value_sig: Signal[Any] = Signal((20, 80))
        min_sig: Signal[Any] = Signal(0)
        max_sig: Signal[Any] = Signal(100)
        changes: list[Any] = []
        props: dict[str, Any] = {
            "value": value_sig,
            "on_change": changes.append,
            "min": min_sig,
            "max": max_sig,
            "step": 1,
            "aria_label_low": "Low",
            "aria_label_high": "High",
        }
        with _render(_element(RangeSlider, props)) as result:
            _drain(result)
            min_sig.value = 10
            max_sig.value = 90
            _drain(result)
            _set_range(_thumb_by_label(result, "Low"), 0)
            _drain(result)
            assert value_sig.value == (10, 80)
            _set_range(_thumb_by_label(result, "High"), 999)
            _drain(result)
            assert value_sig.value == (10, 90)
            assert changes == [(10, 80), (10, 90)]


@pytest.mark.spec("TEST-UIADV-007")
class TestAdvancedControlsValidationAndParity:
    """RangeSlider validation, cls hooks, legacy rejection, namespace parity."""

    @pytest.mark.parametrize(("minimum", "maximum"), [(10, 5), (10, 10)])
    def test_range_slider_min_not_below_max_raises_value_error(self, minimum: int, maximum: int) -> None:
        from webcompy.ui import RangeSlider

        factory = _element(
            RangeSlider,
            {"value": Signal((0, 0)), "min": minimum, "max": maximum, "step": 1},
        )
        _render_raises(factory, ValueError, r"min.*max|max.*min")

    @pytest.mark.parametrize("step", [0, -1])
    def test_range_slider_non_positive_step_raises_value_error(self, step: int) -> None:
        from webcompy.ui.headless import RangeSlider

        factory = _element(
            RangeSlider,
            {"value": Signal((0, 10)), "min": 0, "max": 100, "step": step},
        )
        _render_raises(factory, ValueError, "step")

    @pytest.mark.parametrize("layer", ["headless", "themed"])
    def test_combobox_cls_hooks_append_after_defaults(self, layer: str, live_client) -> None:
        if layer == "headless":
            from webcompy.ui.headless import Combobox

            framework_root = "webcompy-headless-combobox"
        else:
            from webcompy.ui.components import Combobox  # type: ignore[assignment]

            framework_root = "webcompy-combobox"

        props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": Signal(["apple"]),
            "multiple": True,
            "open": Signal(True),
            "placeholder": "Pick",
            "cls": "user-combobox-root",
            "cls_control": "user-combobox-control",
            "cls_input": "user-combobox-input",
            "cls_chips": "user-combobox-chips",
            "cls_chip": "user-combobox-chip",
            "cls_listbox": "user-combobox-listbox",
            "cls_option": "user-combobox-option",
            "cls_empty": "user-combobox-empty",
        }
        with _render(_element(Combobox, props)) as result:
            _drain(result)
            _assert_user_after_framework(
                _by_user_class(result, "user-combobox-root"), "user-combobox-root", framework_root
            )
            _assert_user_after_framework(_by_user_class(result, "user-combobox-control"), "user-combobox-control")
            _assert_user_after_framework(_search_input(result), "user-combobox-input")
            _assert_user_after_framework(_by_user_class(result, "user-combobox-chips"), "user-combobox-chips")
            _assert_user_after_framework(_by_user_class(result, "user-combobox-chip"), "user-combobox-chip")
            _assert_user_after_framework(_by_user_class(result, "user-combobox-listbox"), "user-combobox-listbox")
            _assert_user_after_framework(_by_user_class(result, "user-combobox-option"), "user-combobox-option")

        empty_props = dict(props)
        empty_props.update({"value": Signal(""), "multiple": False, "query": "zzz", "empty_text": "No matches"})
        with _render(_element(Combobox, empty_props)) as result:
            _drain(result)
            empty_node = _by_user_class(result, "user-combobox-empty")
            _assert_user_after_framework(empty_node, "user-combobox-empty")
            assert "No matches" in (empty_node.textContent or "")

    @pytest.mark.parametrize("layer", ["headless", "themed"])
    def test_range_slider_cls_hooks_append_after_defaults(self, layer: str) -> None:
        if layer == "headless":
            from webcompy.ui.headless import RangeSlider

            framework_root = "webcompy-headless-range-slider"
        else:
            from webcompy.ui.components import RangeSlider  # type: ignore[assignment]

            framework_root = "webcompy-range-slider"

        props: dict[str, Any] = {
            "value": Signal((20, 80)),
            "min": 0,
            "max": 100,
            "step": 1,
            "aria_label_low": "Low",
            "aria_label_high": "High",
            "format_value": lambda v: str(v),
            "cls": "user-range-root",
            "cls_track": "user-range-track",
            "cls_range": "user-range-range",
            "cls_thumb": "user-range-thumb",
            "cls_thumb_low": "user-range-thumb-low",
            "cls_thumb_high": "user-range-thumb-high",
            "cls_readout": "user-range-readout",
        }
        with _render(_element(RangeSlider, props)) as result:
            _drain(result)
            _assert_user_after_framework(_by_user_class(result, "user-range-root"), "user-range-root", framework_root)
            _assert_user_after_framework(_by_user_class(result, "user-range-track"), "user-range-track")
            _assert_user_after_framework(_by_user_class(result, "user-range-range"), "user-range-range")
            low = _thumb_by_label(result, "Low")
            high = _thumb_by_label(result, "High")
            _assert_user_after_framework(low, "user-range-thumb")
            _assert_user_after_framework(high, "user-range-thumb")
            _assert_user_after_framework(low, "user-range-thumb-low")
            _assert_user_after_framework(high, "user-range-thumb-high")
            _assert_user_after_framework(_by_user_class(result, "user-range-readout"), "user-range-readout")

    @pytest.mark.parametrize(
        ("component_name", "key"),
        [
            ("Combobox", "class_name"),
            ("Combobox", "class_input"),
            ("Combobox", "class_listbox"),
            ("RangeSlider", "class_name"),
            ("RangeSlider", "class_track"),
            ("RangeSlider", "class_thumb"),
        ],
    )
    def test_legacy_class_props_raise_type_error(self, component_name: str, key: str) -> None:
        if component_name == "Combobox":
            from webcompy.ui.headless import Combobox as Component

            base_props: dict[str, Any] = {"options": list(_OPTIONS), "value": Signal("")}
        else:
            from webcompy.ui.headless import RangeSlider as Component  # type: ignore[assignment]

            base_props: dict[str, Any] = {"value": Signal((0, 10)), "min": 0, "max": 100, "step": 1}
        base_props[key] = "legacy"
        factory = _element(Component, base_props)
        _render_raises(factory, TypeError, re.escape(key))

    def test_three_namespace_identity_and_custom_element_names(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns
        from webcompy.ui.components._combobox import ThemedComboboxProps
        from webcompy.ui.components._range_slider import ThemedRangeSliderProps

        expectations = {
            "Combobox": ("headless-combobox", "webcompy-combobox", "ComboboxProps"),
            "RangeSlider": ("headless-range-slider", "webcompy-range-slider", "RangeSliderProps"),
        }
        for name, (headless_tag, themed_tag, props_name) in expectations.items():
            assert getattr(ui_ns, name) is getattr(components_ns, name), name
            assert getattr(ui_ns, name) is not getattr(headless_ns, name), name
            assert getattr(headless_ns, name).custom_element_name == headless_tag, name
            assert getattr(components_ns, name).custom_element_name == themed_tag, name
            assert getattr(ui_ns, name).custom_element_name == themed_tag, name
            assert getattr(ui_ns, props_name) is getattr(components_ns, props_name), props_name
            for namespace in (ui_ns, components_ns, headless_ns):
                assert name in namespace.__all__, name
                assert props_name in namespace.__all__, props_name
                assert "ComboboxOption" in namespace.__all__

        assert ui_ns.ComboboxOption is components_ns.ComboboxOption
        assert ui_ns.ComboboxProps is ThemedComboboxProps
        assert components_ns.ComboboxProps is ThemedComboboxProps
        assert ui_ns.RangeSliderProps is ThemedRangeSliderProps
        assert components_ns.RangeSliderProps is ThemedRangeSliderProps


class TestUrlUtilsHelpers:
    """Shared URL safety helpers reject dangerous schemes after normalization."""

    @pytest.mark.parametrize(
        "url",
        [
            "https://example.com/avatar.png",
            "http://example.com/avatar.png",
            "/local/avatar.png",
            "mailto:someone@example.com",
        ],
    )
    def test_safe_urls_pass_through(self, url: str) -> None:
        from webcompy.ui.headless._url_utils import is_safe_url, sanitize_safe_url

        assert is_safe_url(url) is True
        assert sanitize_safe_url(url) == url
        assert sanitize_safe_url(Signal(url)) == url

    @pytest.mark.parametrize(
        "url",
        [
            "javascript:alert(1)",
            "JaVaScRiPt:alert(1)",
            " data:text/html;base64,PHNjcmlwdD4=",
            "vbscript:msgbox(1)",
            "&#106;avascript:alert(1)",
            "&amp;#106;avascript:alert(1)",
            "&Tab;javascript:alert(1)",
            "java\tscript:alert(1)",
            "java\\script:alert(1)",
            "\x00javascript:alert(1)",
            "jav&#x09;ascript:alert(1)",
            "",
            "   ",
            "\x00\x1f",
        ],
    )
    def test_dangerous_or_empty_urls_are_rejected(self, url: str) -> None:
        from webcompy.ui.headless._url_utils import is_safe_url, sanitize_safe_url

        assert is_safe_url(url) is False
        assert sanitize_safe_url(url) is None

    def test_sanitize_rejects_missing_and_non_string_values(self) -> None:
        from webcompy.ui.headless._url_utils import is_safe_url, sanitize_safe_url

        assert sanitize_safe_url(None) is None
        assert sanitize_safe_url(Signal(None)) is None
        assert sanitize_safe_url(Signal("javascript:alert(1)")) is None
        assert sanitize_safe_url(123) is None
        assert is_safe_url(cast("Any", None)) is False
