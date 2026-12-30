"""Acceptance tests for advanced selection controls and chat views."""

from __future__ import annotations

import contextlib
import re
from collections.abc import Callable
from typing import Any

import pytest

import webcompy.ui as ui
import webcompy.ui.components as ui_components
import webcompy.ui.headless as ui_headless
from webcompy.components import ComponentContext, define_component
from webcompy.di import inject, provide
from webcompy.elements import raw as html
from webcompy.elements import switch
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY, FFI_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import Signal
from webcompy_testing import (
    FakeBrowserFFIPort,
    FakeBrowserHostPort,
    FakeDOMNode,
    TestRenderer,
    VirtualDOMEvent,
    create_test_app,
    render_app_html,
    run_sync,
)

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
_TREE_ITEMS: list[dict[str, Any]] = [
    {
        "id": "docs",
        "label": "Docs",
        "children": [
            {
                "id": "guides",
                "label": "Guides",
                "children": [
                    {"id": "intro", "label": "Introduction"},
                    {"id": "advanced", "label": "Advanced"},
                ],
            },
            {"id": "readme", "label": "Readme"},
        ],
    },
    {
        "id": "src",
        "label": "Source",
        "children": [
            {"id": "main", "label": "Main"},
        ],
    },
]
_TREE_LABELS: list[str] = ["Docs", "Guides", "Introduction", "Advanced", "Readme", "Source", "Main"]
_ADVANCED_KEBAB: dict[str, str] = {
    "Combobox": "combobox",
    "RangeSlider": "range-slider",
    "TreeView": "tree-view",
    "Breadcrumb": "breadcrumb",
    "Stepper": "stepper",
    "CodeInput": "code-input",
}
_CHAT_KEBAB: dict[str, str] = {
    "ChatMessage": "chat-message",
    "ChatInput": "chat-input",
    "ChatThread": "chat-thread",
}

_page_counter: list[int] = [0]


def _next_name(prefix: str) -> str:
    _page_counter[0] += 1
    return f"{prefix}-{_page_counter[0]}"


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack: list[Any] = [node]
    while stack:
        current = stack.pop()
        if current is None:
            continue
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for index in range(children.length - 1, -1, -1):
                child = children[index]
                if child is not None:
                    stack.append(child)
    return found


def _attr(node: Any, name: str) -> str | None:
    getter = getattr(node, "getAttribute", None)
    if not callable(getter):
        return None
    value = getter(name)
    return None if value is None else str(value)


def _text(node: Any) -> str:
    return str(getattr(node, "textContent", "") or "")


def _by_tag(root: Any, tag: str) -> list[Any]:
    upper = tag.upper()
    return _find_all(root, lambda node: (getattr(node, "nodeName", "") or "").upper() == upper)


def _by_role(root: Any, role: str) -> list[Any]:
    return _find_all(root, lambda node: _attr(node, "role") == role)


def _by_class_token(root: Any, token: str) -> list[Any]:
    return _find_all(root, lambda node: token in (_attr(node, "class") or "").split())


def _first_by_class_token(root: Any, token: str) -> Any:
    nodes = _by_class_token(root, token)
    return nodes[0] if nodes else None


def _search_root(result: Any) -> Any:
    body = result.body_node
    assert body is not None
    return body


def _dispatch(node: Any, event_type: str, **attrs: Any) -> Any:
    event = VirtualDOMEvent(event_type, bubbles=True, cancelable=True)
    for name, value in attrs.items():
        setattr(event, name, value)
    node.dispatchEvent(event)
    return event


def _click(node: Any) -> None:
    _dispatch(node, "click")


def _flush(holder: dict[str, Any], result: Any = None) -> None:
    scheduler = holder.get("scheduler")
    if scheduler is not None:
        run_sync(scheduler.drain())
    if result is not None:
        transition_port = result.transition_port
        if transition_port is not None:
            with contextlib.suppress(Exception):
                transition_port.flush_frame()
    if scheduler is not None:
        run_sync(scheduler.drain())


def _render_ssr(page: Any) -> str:
    app = create_test_app(root_component=page, base_url="/")
    return render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )


def _page_for(
    component: Any,
    props: Any,
    *,
    slots: dict[str, Any] | None = None,
    holder: dict[str, Any] | None = None,
    host: Any = None,
    ffi: Any = None,
    show_signal: Any = None,
) -> Any:
    @define_component(custom_element_name=_next_name("acc-uiadv-chat-inner"))
    def Inner(
        _context: ComponentContext[None],
        _component: Any = component,
        _props: Any = props,
        _slots: Any = slots,
        _host: Any = host,
        _ffi: Any = ffi,
    ) -> Any:
        if _host is not None:
            provide(HOST_PORT_KEY, _host)
        if _ffi is not None:
            provide(FFI_PORT_KEY, _ffi)
        if _slots is not None:
            return _component(_props, slots=_slots)
        return _component(_props)

    @define_component(custom_element_name=_next_name("acc-uiadv-chat"))
    def Page(
        _context: ComponentContext[None],
        _component: Any = component,
        _props: Any = props,
        _slots: Any = slots,
        _holder: Any = holder,
        _host: Any = host,
        _ffi: Any = ffi,
        _show: Any = show_signal,
    ) -> Any:
        if _host is not None:
            provide(HOST_PORT_KEY, _host)
        if _ffi is not None:
            provide(FFI_PORT_KEY, _ffi)
        if _holder is not None:
            _holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
            _holder["dom"] = inject(DOM_PORT_KEY)

        def _invoke() -> Any:
            if _slots is not None:
                return _component(_props, slots=_slots)
            return _component(_props)

        if _show is not None:
            return switch({"case": _show, "generator": lambda: Inner(None)}, default=lambda: html.DIV({}))
        return _invoke()

    return Page


def _assert_legacy_rejected(component: Any, props: dict[str, Any], slots: dict[str, Any] | None = None) -> None:
    for legacy_key in ("class_name", "class_legacy"):
        bad_props: dict[str, Any] = {**props, legacy_key: "legacy"}
        page = _page_for(component, bad_props, slots=slots)
        with pytest.raises(TypeError, match=legacy_key), TestRenderer.render(page):
            pass


def _assert_class_order(body: Any, base_token: str, expected_tokens: list[str]) -> None:
    node = _first_by_class_token(body, base_token)
    assert node is not None, f"missing node with class {base_token!r}"
    raw_class = _attr(node, "class") or ""
    classes: list[str] = list(raw_class.split())
    positions = [classes.index(token) for token in expected_tokens]
    assert positions == sorted(positions), (expected_tokens, classes)


def _is_descendant(node: Any, ancestor: Any) -> bool:
    current = getattr(node, "parentNode", None)
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        if current is ancestor:
            return True
        seen.add(id(current))
        current = getattr(current, "parentNode", None)
    return False


def _carries(node: Any, name: str, value: str) -> bool:
    if node is None:
        return False
    if _attr(node, name) == value:
        return True
    return any(
        _attr(descendant, name) == value
        for descendant in _find_all(node, lambda candidate: True)
        if descendant is not node
    )


def _button_by_label(root: Any, label: str) -> Any:
    needle = label.lower()
    for node in _by_tag(root, "button"):
        haystack = " ".join(
            [
                _text(node),
                _attr(node, "aria-label") or "",
                _attr(node, "title") or "",
            ]
        )
        if needle in haystack.lower():
            return node
    raise AssertionError(f"expected a button labelled {label!r}")


def _maybe_button(root: Any, label: str) -> Any:
    needle = label.lower()
    for node in _by_tag(root, "button"):
        haystack = " ".join(
            [
                _text(node),
                _attr(node, "aria-label") or "",
                _attr(node, "title") or "",
            ]
        )
        if needle in haystack.lower():
            return node
    return None


def _tags_with_role(html_text: str, role: str) -> list[str]:
    return re.findall(r"<[^>]*role=\"" + re.escape(role) + r"\"[^>]*>", html_text)


def _make_observer_ctor(host: Any, kind: str) -> Any:
    class ObserverStub:
        def __init__(self, callback: Any = None) -> None:
            self.callback = callback
            self.observed: list[Any] = []
            self.disconnect_calls = 0
            host.observers.append((kind, self))

        def observe(self, target: Any, options: Any = None) -> None:
            self.observed.append((target, options))

        def disconnect(self) -> None:
            self.disconnect_calls += 1

        def fire(self) -> None:
            if callable(self.callback):
                self.callback([], self)

    return ObserverStub


class ChatHostPort(FakeBrowserHostPort):
    """Fake host port serving synthetic growth observers and tracking windows."""

    def __init__(self) -> None:
        super().__init__()
        self.observers: list[tuple[str, Any]] = []
        self.requested_globals: list[str] = []
        self.window_handlers: dict[str, list[Any]] = {}
        self.window_removals: list[str] = []

    def add_window_event_listener(self, event_type: str, handler: Any) -> Callable[[], None]:
        self.window_handlers.setdefault(event_type, []).append(handler)
        remover = super().add_window_event_listener(event_type, handler)

        def remove_listener() -> None:
            handlers = self.window_handlers.get(event_type)
            if handlers is not None and handler in handlers:
                handlers.remove(handler)
            self.window_removals.append(event_type)
            remover()

        return remove_listener

    def create_js_global_getter(self, name: str, *, wrapper: Any = None, default: Any = None) -> Any:
        self.requested_globals.append(name)
        if name in ("MutationObserver", "ResizeObserver"):
            ctor = _make_observer_ctor(self, name)

            def getter(ctor_value: Any = ctor, wrapper_value: Any = wrapper) -> Any:
                if wrapper_value is not None:
                    return wrapper_value(ctor_value)
                return ctor_value

            return getter
        return super().create_js_global_getter(name, wrapper=wrapper, default=default)


class RecordingFFIPort(FakeBrowserFFIPort):
    """Fake FFI port recording proxy creation and destruction."""

    def __init__(self) -> None:
        super().__init__()
        self.created_proxies: list[Any] = []
        self.destroyed_proxies: list[Any] = []

    def create_proxy(self, obj: Any) -> Any:
        proxy = super().create_proxy(obj)
        self.created_proxies.append(proxy)
        return proxy

    def destroy_proxy(self, proxy: Any) -> None:
        self.destroyed_proxies.append(proxy)
        super().destroy_proxy(proxy)


def _fire_observers(host: Any) -> None:
    for _kind, observer in list(host.observers):
        observer.fire()


def _stub_scroll_metrics(node: Any, *, scroll_height: int, client_height: int, scroll_top: int) -> None:
    node.scrollHeight = scroll_height
    node.clientHeight = client_height
    node.scrollTop = scroll_top


def _log_element(body: Any) -> Any:
    logs = _by_role(body, "log")
    assert logs, "expected an element with role='log'"
    return logs[0]


def _find_textarea(body: Any) -> Any:
    areas = _by_tag(body, "textarea")
    assert areas, "expected a textarea element"
    return areas[0]


def _textarea_text(node: Any) -> str:
    value = getattr(node, "value", None)
    if isinstance(value, str) and value:
        return value
    return _text(node)


@pytest.mark.spec("TEST-UIADV-001")
def test_combobox_overlay_search_keyboard_chips_and_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

    def combobox_of(body: Any) -> Any:
        found = _by_role(body, "combobox")
        assert found, "expected an element with role='combobox'"
        return found[0]

    def listbox_of(body: Any) -> Any:
        found = _by_role(body, "listbox")
        return found[0] if found else None

    def option_labels(body: Any) -> list[str]:
        return [_text(node).strip() for node in _by_role(body, "option")]

    def option_by_label(body: Any, label: str) -> Any:
        for node in _by_role(body, "option"):
            if _text(node).strip() == label:
                return node
        raise AssertionError(f"expected an option labelled {label!r}")

    def active_label(body: Any) -> str | None:
        combo = combobox_of(body)
        active_id = _attr(combo, "aria-activedescendant")
        for node in _by_role(body, "option"):
            if active_id and _attr(node, "id") == active_id:
                return _text(node).strip()
        for node in _by_role(body, "option"):
            if _attr(node, "data-active") == "true":
                return _text(node).strip()
        return None

    def type_query(holder: dict[str, Any], result: Any, text: str) -> None:
        node = combobox_of(_search_root(result))
        node.value = text
        _dispatch(node, "input")
        _flush(holder, result)

    def press_key(holder: dict[str, Any], result: Any, key: str) -> None:
        _dispatch(combobox_of(_search_root(result)), "keydown", key=key)
        _flush(holder, result)

    def close_callbacks(
        open_sig: Signal[bool], closes: list[str], open_changes: list[bool]
    ) -> tuple[Callable[[], None], Callable[[bool], None]]:
        def on_close() -> None:
            closes.append("close")
            open_sig.value = False

        def on_open_change(value: bool) -> None:
            open_changes.append(bool(value))
            open_sig.value = bool(value)

        return on_close, on_open_change

    closed_holder: dict[str, Any] = {}
    closed_props: dict[str, Any] = {
        "options": list(_OPTIONS),
        "value": Signal(""),
        "open": Signal(False),
        "placeholder": "Pick a fruit",
        "aria_label": "Fruit",
        "id": "fruit-picker",
    }
    with TestRenderer.render(_page_for(ui_headless.Combobox, closed_props, holder=closed_holder)) as result:
        _flush(closed_holder, result)
        body = _search_root(result)
        combo = combobox_of(body)
        assert _attr(combo, "aria-expanded") == "false"
        assert _attr(combo, "aria-controls") is None
        assert _attr(combo, "aria-activedescendant") is None
        assert listbox_of(body) is None
        assert _attr(combo, "placeholder") == "Pick a fruit"
        assert _attr(combo, "aria-label") == "Fruit"
        assert _attr(combo, "id") == "fruit-picker"

    open_holder: dict[str, Any] = {}
    open_props: dict[str, Any] = {
        "options": list(_OPTIONS),
        "value": Signal(""),
        "open": Signal(True),
        "placement": "bottom",
        "align": "start",
    }
    with TestRenderer.render(_page_for(ui_headless.Combobox, open_props, holder=open_holder)) as result:
        _flush(open_holder, result)
        body = _search_root(result)
        listbox = listbox_of(body)
        assert listbox is not None
        assert _is_descendant(listbox, body)
        combo_root = _first_by_class_token(body, "webcompy-headless-combobox")
        assert combo_root is not None
        assert not _is_descendant(listbox, combo_root)
        combo = combobox_of(body)
        assert _attr(combo, "aria-expanded") == "true"
        assert _attr(combo, "aria-controls") == _attr(listbox, "id")
        assert option_labels(body) == ["Apple", "Banana", "Apricot", "Cherry"]

    placement_holder: dict[str, Any] = {}
    placement_props: dict[str, Any] = {
        "options": list(_OPTIONS),
        "value": Signal(""),
        "open": Signal(True),
        "placement": "top",
        "align": "end",
    }
    with TestRenderer.render(_page_for(ui.Combobox, placement_props, holder=placement_holder)) as result:
        _flush(placement_holder, result)
        listbox = listbox_of(_search_root(result))
        assert listbox is not None
        assert _attr(listbox, "data-placement") == "top"
        assert _attr(listbox, "data-align") == "end"

    none_holder: dict[str, Any] = {}
    none_props: dict[str, Any] = {
        "options": list(_OPTIONS),
        "value": Signal(""),
        "open": Signal(True),
        "placement": "bottom",
        "align": "start",
        "positioning": "none",
    }
    with TestRenderer.render(_page_for(ui_headless.Combobox, none_props, holder=none_holder)) as result:
        _flush(none_holder, result)
        listbox = listbox_of(_search_root(result))
        assert listbox is not None
        assert _attr(listbox, "style") is None

    closed_ssr = _render_ssr(
        _page_for(
            ui_headless.Combobox,
            {
                "options": list(_OPTIONS),
                "value": Signal(""),
                "open": Signal(False),
                "positioning": "anchor",
                "placement": "bottom",
                "align": "start",
            },
        )
    )
    closed_tags = _tags_with_role(closed_ssr, "combobox")
    assert closed_tags
    assert 'aria-expanded="false"' in closed_tags[0]
    assert "aria-controls" not in closed_tags[0]
    assert "aria-activedescendant" not in closed_tags[0]
    assert "style=" not in closed_tags[0]
    open_ssr = _render_ssr(
        _page_for(
            ui_headless.Combobox,
            {
                "options": list(_OPTIONS),
                "value": Signal(""),
                "open": Signal(True),
                "positioning": "anchor",
                "placement": "bottom",
                "align": "start",
            },
        )
    )
    for tag in _tags_with_role(open_ssr, "listbox"):
        assert "style=" not in tag

    client_holder: dict[str, Any] = {}
    client_props: dict[str, Any] = {
        "options": list(_OPTIONS),
        "value": Signal(""),
        "open": Signal(True),
        "search_mode": "client",
        "empty_text": "No matches",
    }
    with TestRenderer.render(_page_for(ui_headless.Combobox, client_props, holder=client_holder)) as result:
        _flush(client_holder, result)
        assert option_labels(_search_root(result)) == ["Apple", "Banana", "Apricot", "Cherry"]
        type_query(client_holder, result, "AP")
        assert option_labels(_search_root(result)) == ["Apple", "Apricot"]
        type_query(client_holder, result, "ban")
        assert option_labels(_search_root(result)) == ["Banana"]
        type_query(client_holder, result, "zzz")
        assert option_labels(_search_root(result)) == []
        client_listbox = listbox_of(_search_root(result))
        assert client_listbox is not None
        assert "No matches" in _text(client_listbox)
        type_query(client_holder, result, "")
        assert option_labels(_search_root(result)) == ["Apple", "Banana", "Apricot", "Cherry"]

    options_sig: Signal[Any] = Signal(list(_OPTIONS))
    searches: list[str] = []
    external_holder: dict[str, Any] = {}
    external_props: dict[str, Any] = {
        "options": options_sig,
        "value": Signal(""),
        "open": Signal(True),
        "search_mode": "external",
        "on_search": searches.append,
    }
    with TestRenderer.render(_page_for(ui_headless.Combobox, external_props, holder=external_holder)) as result:
        _flush(external_holder, result)
        assert option_labels(_search_root(result)) == ["Apple", "Banana", "Apricot", "Cherry"]
        type_query(external_holder, result, "ap")
        assert searches == ["ap"]
        assert option_labels(_search_root(result)) == ["Apple", "Banana", "Apricot", "Cherry"]
        options_sig.value = [_OPTIONS[0], _OPTIONS[2]]
        _flush(external_holder, result)
        assert option_labels(_search_root(result)) == ["Apple", "Apricot"]

    kb_open: Signal[bool] = Signal(True)
    kb_value: Signal[str] = Signal("")
    kb_changes: list[Any] = []
    kb_closes: list[str] = []
    kb_open_changes: list[bool] = []
    kb_on_close, kb_on_open_change = close_callbacks(kb_open, kb_closes, kb_open_changes)

    def kb_on_change(value: Any) -> None:
        kb_changes.append(value)
        kb_value.value = value

    kb_holder: dict[str, Any] = {}
    kb_props: dict[str, Any] = {
        "options": list(_KEYBOARD_OPTIONS),
        "value": kb_value,
        "on_change": kb_on_change,
        "open": kb_open,
        "on_close": kb_on_close,
        "on_open_change": kb_on_open_change,
    }
    with TestRenderer.render(_page_for(ui_headless.Combobox, kb_props, holder=kb_holder)) as result:
        _flush(kb_holder, result)
        body = _search_root(result)
        press_key(kb_holder, result, "ArrowDown")
        assert active_label(_search_root(result)) == "Apple"
        press_key(kb_holder, result, "ArrowDown")
        assert active_label(_search_root(result)) == "Apricot"
        press_key(kb_holder, result, "ArrowDown")
        assert active_label(_search_root(result)) == "Cherry"
        press_key(kb_holder, result, "ArrowUp")
        assert active_label(_search_root(result)) == "Apricot"
        press_key(kb_holder, result, "Home")
        assert active_label(_search_root(result)) == "Apple"
        press_key(kb_holder, result, "End")
        assert active_label(_search_root(result)) == "Cherry"
        combo = combobox_of(_search_root(result))
        assert _attr(combo, "aria-activedescendant") == _attr(option_by_label(_search_root(result), "Cherry"), "id")
        press_key(kb_holder, result, "Enter")
        assert kb_changes == ["cherry"]
        assert kb_value.value == "cherry"
        assert kb_open.value is False
        assert listbox_of(_search_root(result)) is None
        assert _attr(combobox_of(_search_root(result)), "aria-expanded") == "false"
        assert body is not None

    esc_open: Signal[bool] = Signal(True)
    esc_closes: list[str] = []
    esc_open_changes: list[bool] = []
    esc_on_close, esc_on_open_change = close_callbacks(esc_open, esc_closes, esc_open_changes)
    esc_holder: dict[str, Any] = {}
    esc_props: dict[str, Any] = {
        "options": list(_OPTIONS),
        "value": Signal(""),
        "open": esc_open,
        "on_close": esc_on_close,
        "on_open_change": esc_on_open_change,
    }
    with TestRenderer.render(_page_for(ui_headless.Combobox, esc_props, holder=esc_holder)) as result:
        _flush(esc_holder, result)
        assert listbox_of(_search_root(result)) is not None
        press_key(esc_holder, result, "Escape")
        assert esc_closes == ["close"]
        assert esc_open_changes == [False]
        assert esc_open.value is False
        assert listbox_of(_search_root(result)) is None
        combo = combobox_of(_search_root(result))
        assert _attr(combo, "aria-expanded") == "false"
        assert _attr(combo, "aria-controls") is None
        assert _attr(combo, "aria-activedescendant") is None

    multi_value: Signal[Any] = Signal(["apple"])
    multi_changes: list[Any] = []

    def multi_on_change(value: Any) -> None:
        copied = list(value) if isinstance(value, (list, tuple)) else value
        multi_changes.append(copied)
        multi_value.value = copied

    def chip_remove_buttons(body: Any) -> list[Any]:
        buttons: list[Any] = []
        for button in _by_tag(body, "button"):
            label_text = (_attr(button, "aria-label") or "").lower()
            if "remove" in label_text or _text(button).strip() in {"\u00d7", "\u2715", "x", "X"}:
                buttons.append(button)
        return buttons

    multi_holder: dict[str, Any] = {}
    multi_props: dict[str, Any] = {
        "options": list(_OPTIONS),
        "value": multi_value,
        "on_change": multi_on_change,
        "multiple": True,
        "open": Signal(True),
    }
    with TestRenderer.render(_page_for(ui_headless.Combobox, multi_props, holder=multi_holder)) as result:
        _flush(multi_holder, result)
        body = _search_root(result)
        assert len(chip_remove_buttons(body)) == 1
        _click(option_by_label(body, "Banana"))
        _flush(multi_holder, result)
        assert multi_value.value == ["apple", "banana"]
        assert multi_changes[-1] == ["apple", "banana"]
        body = _search_root(result)
        assert len(chip_remove_buttons(body)) == 2
        chips = _by_class_token(body, "webcompy-headless-chip")
        assert len(chips) == 2
        chip_text = " ".join(_text(chip) for chip in chips)
        assert "Apple" in chip_text
        assert "Banana" in chip_text
        _click(chip_remove_buttons(body)[0])
        _flush(multi_holder, result)
        assert multi_value.value == ["banana"]
        assert multi_changes[-1] == ["banana"]
        assert len(chip_remove_buttons(_search_root(result))) == 1

    outside_open: Signal[bool] = Signal(True)
    outside_closes: list[str] = []
    outside_open_changes: list[bool] = []
    outside_on_close, outside_on_open_change = close_callbacks(outside_open, outside_closes, outside_open_changes)
    outside_holder: dict[str, Any] = {}
    outside_props: dict[str, Any] = {
        "options": list(_OPTIONS),
        "value": Signal(""),
        "open": outside_open,
        "on_close": outside_on_close,
        "on_open_change": outside_on_open_change,
    }
    with TestRenderer.render(_page_for(ui_headless.Combobox, outside_props, holder=outside_holder)) as result:
        _flush(outside_holder, result)
        assert listbox_of(_search_root(result)) is not None
        dom_port = outside_holder["dom"]
        outsider = FakeDOMNode("div")
        outsider.setAttribute("id", "combobox-outsider")
        dom_port.dispatch_document_event("click", {"target": outsider})
        _flush(outside_holder, result)
        assert outside_closes == ["close"]
        assert outside_open_changes == [False]
        assert outside_open.value is False
        assert listbox_of(_search_root(result)) is None
        combo = combobox_of(_search_root(result))
        assert _attr(combo, "aria-expanded") == "false"
        assert _attr(combo, "aria-controls") is None
        dom_port.dispatch_document_event("click", {"target": outsider})
        _flush(outside_holder, result)
        assert outside_closes == ["close"]

    unmount_open: Signal[bool] = Signal(True)
    unmount_closes: list[str] = []
    unmount_open_changes: list[bool] = []
    unmount_on_close, unmount_on_open_change = close_callbacks(unmount_open, unmount_closes, unmount_open_changes)
    show_signal: Signal[bool] = Signal(True)
    unmount_holder: dict[str, Any] = {}
    unmount_props: dict[str, Any] = {
        "options": list(_OPTIONS),
        "value": Signal(""),
        "open": unmount_open,
        "on_close": unmount_on_close,
        "on_open_change": unmount_on_open_change,
    }
    with TestRenderer.render(
        _page_for(
            ui_headless.Combobox,
            unmount_props,
            holder=unmount_holder,
            show_signal=show_signal,
        )
    ) as result:
        _flush(unmount_holder, result)
        assert listbox_of(_search_root(result)) is not None
        show_signal.value = False
        _flush(unmount_holder, result)
        outsider = FakeDOMNode("div")
        outsider.setAttribute("id", "combobox-unmount-outsider")
        unmount_holder["dom"].dispatch_document_event("click", {"target": outsider})
        _flush(unmount_holder, result)
        assert unmount_closes == []
        assert unmount_open_changes == []


@pytest.mark.spec("TEST-UIADV-002")
def test_range_slider_dual_thumbs_clamps_bounds_and_overlap() -> None:
    def range_inputs(body: Any) -> list[Any]:
        return [node for node in _by_tag(body, "input") if _attr(node, "type") == "range"]

    def thumb_by_label(body: Any, label: str) -> Any:
        for node in range_inputs(body):
            if _attr(node, "aria-label") == label:
                return node
        raise AssertionError(f"expected a range thumb labelled {label!r}")

    def set_range(holder: dict[str, Any], result: Any, label: str, value: Any) -> None:
        node = thumb_by_label(_search_root(result), label)
        node.value = str(value)
        _dispatch(node, "input")
        _flush(holder, result)

    def is_elevated(node: Any) -> bool:
        style = (_attr(node, "style") or "").lower()
        return (
            "z-index" in style
            or _attr(node, "data-active") == "true"
            or any("active" in token.lower() for token in (_attr(node, "class") or "").split())
        )

    def is_disabled(node: Any) -> bool:
        return (
            _attr(node, "disabled") is not None
            or bool(getattr(node, "disabled", False))
            or _attr(node, "aria-disabled") == "true"
        )

    main_holder: dict[str, Any] = {}
    main_value: Signal[Any] = Signal((20, 80))
    main_props: dict[str, Any] = {
        "value": main_value,
        "min": 0,
        "max": 100,
        "step": 1,
        "aria_label": "Score range",
        "aria_label_low": "Low",
        "aria_label_high": "High",
    }
    with TestRenderer.render(_page_for(ui_headless.RangeSlider, main_props, holder=main_holder)) as result:
        _flush(main_holder, result)
        body = _search_root(result)
        assert len(range_inputs(body)) == 2
        low = thumb_by_label(body, "Low")
        high = thumb_by_label(body, "High")
        assert _attr(low, "aria-valuemin") == "0"
        assert _attr(low, "aria-valuemax") == "80"
        assert _attr(low, "aria-valuenow") == "20"
        assert _attr(high, "aria-valuemin") == "20"
        assert _attr(high, "aria-valuemax") == "100"
        assert _attr(high, "aria-valuenow") == "80"
        assert _attr(low, "min") == "0"
        assert _attr(low, "max") == "100"
        assert _attr(high, "min") == "0"
        assert _attr(high, "max") == "100"
        assert _by_class_token(body, "webcompy-headless-range-slider")

    clamp_holder: dict[str, Any] = {}
    clamp_value: Signal[Any] = Signal((20, 60))
    clamp_changes: list[Any] = []
    clamp_props: dict[str, Any] = {
        "value": clamp_value,
        "on_change": clamp_changes.append,
        "min": 0,
        "max": 100,
        "step": 1,
        "aria_label_low": "Low",
        "aria_label_high": "High",
    }
    with TestRenderer.render(_page_for(ui.RangeSlider, clamp_props, holder=clamp_holder)) as result:
        _flush(clamp_holder, result)
        set_range(clamp_holder, result, "Low", 80)
        assert clamp_value.value == (60, 60)
        assert clamp_changes == [(60, 60)]
        body = _search_root(result)
        assert _attr(thumb_by_label(body, "Low"), "aria-valuenow") == "60"
        assert _attr(thumb_by_label(body, "High"), "aria-valuenow") == "60"

    cross_holder: dict[str, Any] = {}
    cross_value: Signal[Any] = Signal((50, 90))
    cross_changes: list[Any] = []
    cross_props: dict[str, Any] = {
        "value": cross_value,
        "on_change": cross_changes.append,
        "min": 0,
        "max": 100,
        "step": 1,
        "aria_label_low": "Low",
        "aria_label_high": "High",
    }
    with TestRenderer.render(_page_for(ui_headless.RangeSlider, cross_props, holder=cross_holder)) as result:
        _flush(cross_holder, result)
        set_range(cross_holder, result, "High", 20)
        assert cross_value.value == (50, 50)
        assert cross_changes == [(50, 50)]

    bounds_holder: dict[str, Any] = {}
    bounds_value: Signal[Any] = Signal((20, 80))
    bounds_changes: list[Any] = []
    bounds_props: dict[str, Any] = {
        "value": bounds_value,
        "on_change": bounds_changes.append,
        "min": 10,
        "max": 90,
        "step": 1,
        "aria_label_low": "Low",
        "aria_label_high": "High",
    }
    with TestRenderer.render(_page_for(ui_headless.RangeSlider, bounds_props, holder=bounds_holder)) as result:
        _flush(bounds_holder, result)
        set_range(bounds_holder, result, "Low", 0)
        assert bounds_value.value == (10, 80)
        set_range(bounds_holder, result, "High", 999)
        assert bounds_value.value == (10, 90)
        assert bounds_changes == [(10, 80), (10, 90)]

    def overlap_props(value_sig: Signal[Any]) -> dict[str, Any]:
        return {
            "value": value_sig,
            "min": 0,
            "max": 100,
            "step": 1,
            "aria_label_low": "Low",
            "aria_label_high": "High",
        }

    low_sig: Signal[Any] = Signal((50, 50))
    low_holder: dict[str, Any] = {}
    with TestRenderer.render(_page_for(ui_headless.RangeSlider, overlap_props(low_sig), holder=low_holder)) as result:
        _flush(low_holder, result)
        body = _search_root(result)
        low = thumb_by_label(body, "Low")
        high = thumb_by_label(body, "High")
        assert not is_disabled(low)
        assert not is_disabled(high)
        assert is_elevated(low) or is_elevated(high)
        _dispatch(low, "focus")
        _flush(low_holder, result)
        assert is_elevated(thumb_by_label(_search_root(result), "Low"))
        set_range(low_holder, result, "Low", 40)
        assert low_sig.value == (40, 50)

    high_sig: Signal[Any] = Signal((50, 50))
    high_holder: dict[str, Any] = {}
    with TestRenderer.render(_page_for(ui_headless.RangeSlider, overlap_props(high_sig), holder=high_holder)) as result:
        _flush(high_holder, result)
        _dispatch(thumb_by_label(_search_root(result), "High"), "focus")
        _flush(high_holder, result)
        assert is_elevated(thumb_by_label(_search_root(result), "High"))
        set_range(high_holder, result, "High", 70)
        assert high_sig.value == (50, 70)

    seq_value: Signal[Any] = Signal((20, 80))
    seq_min: Signal[Any] = Signal(0)
    seq_max: Signal[Any] = Signal(100)
    seq_holder: dict[str, Any] = {}
    seq_props: dict[str, Any] = {
        "value": seq_value,
        "min": seq_min,
        "max": seq_max,
        "step": 1,
        "aria_label_low": "Low",
        "aria_label_high": "High",
    }
    with TestRenderer.render(_page_for(ui_headless.RangeSlider, seq_props, holder=seq_holder)) as result:
        _flush(seq_holder, result)
        seq_min.value = 200
        _flush(seq_holder, result)
        seq_max.value = 300
        _flush(seq_holder, result)
        body = _search_root(result)
        assert _attr(thumb_by_label(body, "Low"), "aria-valuenow") == "200"
        assert _attr(thumb_by_label(body, "High"), "aria-valuenow") == "200"


@pytest.mark.spec("TEST-UIADV-003")
def test_tree_view_hierarchy_keyboard_and_empty() -> None:
    def treeitems(body: Any) -> list[Any]:
        return _by_role(body, "treeitem")

    def item_label(node: Any) -> str:
        text = _text(node)
        present = [label for label in _TREE_LABELS if label in text]
        if not present:
            return text.strip()
        return min(present, key=lambda label: text.index(label))

    def item_by_label(body: Any, label: str) -> Any:
        candidates = [node for node in treeitems(body) if label in _text(node)]
        assert candidates, f"expected a treeitem containing {label!r}"
        return min(candidates, key=lambda node: len(_text(node)))

    def focused_label(body: Any) -> str | None:
        for node in treeitems(body):
            if _attr(node, "tabindex") == "0":
                return item_label(node)
        return None

    def press(holder: dict[str, Any], result: Any, label: str, key: str) -> None:
        _dispatch(item_by_label(_search_root(result), label), "keydown", key=key)
        _flush(holder, result)

    selected_sig: Signal[Any] = Signal("guides")
    roles_holder: dict[str, Any] = {}
    roles_props: dict[str, Any] = {
        "items": _TREE_ITEMS,
        "selected": selected_sig,
        "default_expanded": ["docs"],
        "aria_label": "Files",
    }
    with TestRenderer.render(_page_for(ui_headless.TreeView, roles_props, holder=roles_holder)) as result:
        _flush(roles_holder, result)
        body = _search_root(result)
        trees = _by_role(body, "tree")
        assert trees
        assert _attr(trees[0], "aria-label") == "Files"
        assert treeitems(body)
        assert _attr(item_by_label(body, "Docs"), "aria-expanded") == "true"
        assert _attr(item_by_label(body, "Guides"), "aria-expanded") == "false"
        assert _attr(item_by_label(body, "Source"), "aria-expanded") == "false"
        assert _attr(item_by_label(body, "Readme"), "aria-expanded") is None
        assert _attr(item_by_label(body, "Guides"), "aria-selected") == "true"
        assert _attr(item_by_label(body, "Docs"), "aria-selected") != "true"
        assert _attr(item_by_label(body, "Readme"), "aria-selected") != "true"

    empty_holder: dict[str, Any] = {}
    with TestRenderer.render(_page_for(ui_headless.TreeView, {"items": []}, holder=empty_holder)) as result:
        _flush(empty_holder, result)
        body = _search_root(result)
        assert _by_role(body, "tree")
        assert treeitems(body) == []

    right_holder: dict[str, Any] = {}
    with TestRenderer.render(
        _page_for(
            ui_headless.TreeView,
            {"items": _TREE_ITEMS, "default_expanded": []},
            holder=right_holder,
        )
    ) as result:
        _flush(right_holder, result)
        assert _attr(item_by_label(_search_root(result), "Docs"), "aria-expanded") == "false"
        press(right_holder, result, "Docs", "ArrowRight")
        assert _attr(item_by_label(_search_root(result), "Docs"), "aria-expanded") == "true"
        assert focused_label(_search_root(result)) == "Docs"
        press(right_holder, result, "Docs", "ArrowRight")
        assert focused_label(_search_root(result)) == "Guides"
        assert _attr(item_by_label(_search_root(result), "Docs"), "aria-expanded") == "true"

    collapse_holder: dict[str, Any] = {}
    with TestRenderer.render(
        _page_for(
            ui_headless.TreeView,
            {"items": _TREE_ITEMS, "default_expanded": ["docs", "guides"]},
            holder=collapse_holder,
        )
    ) as result:
        _flush(collapse_holder, result)
        press(collapse_holder, result, "Guides", "ArrowLeft")
        assert _attr(item_by_label(_search_root(result), "Guides"), "aria-expanded") == "false"
        assert focused_label(_search_root(result)) == "Guides"

    leaf_holder: dict[str, Any] = {}
    with TestRenderer.render(
        _page_for(
            ui_headless.TreeView,
            {"items": _TREE_ITEMS, "default_expanded": ["docs", "guides"]},
            holder=leaf_holder,
        )
    ) as result:
        _flush(leaf_holder, result)
        press(leaf_holder, result, "Introduction", "ArrowLeft")
        assert focused_label(_search_root(result)) == "Guides"
        assert _attr(item_by_label(_search_root(result), "Guides"), "aria-expanded") == "true"

    root_holder: dict[str, Any] = {}
    with TestRenderer.render(
        _page_for(
            ui_headless.TreeView,
            {"items": _TREE_ITEMS, "default_expanded": []},
            holder=root_holder,
        )
    ) as result:
        _flush(root_holder, result)
        press(root_holder, result, "Docs", "ArrowLeft")
        assert focused_label(_search_root(result)) == "Docs"
        assert _attr(item_by_label(_search_root(result), "Docs"), "aria-expanded") == "false"

    move_holder: dict[str, Any] = {}
    with TestRenderer.render(
        _page_for(
            ui_headless.TreeView,
            {"items": _TREE_ITEMS, "default_expanded": ["docs", "guides"]},
            holder=move_holder,
        )
    ) as result:
        _flush(move_holder, result)
        press(move_holder, result, "Docs", "ArrowDown")
        assert focused_label(_search_root(result)) == "Guides"
        press(move_holder, result, "Guides", "ArrowDown")
        assert focused_label(_search_root(result)) == "Introduction"
        press(move_holder, result, "Introduction", "ArrowUp")
        assert focused_label(_search_root(result)) == "Guides"
        press(move_holder, result, "Guides", "End")
        assert focused_label(_search_root(result)) == "Source"
        press(move_holder, result, "Source", "Home")
        assert focused_label(_search_root(result)) == "Docs"

    selected_calls: list[Any] = []
    select_holder: dict[str, Any] = {}
    select_props: dict[str, Any] = {
        "items": _TREE_ITEMS,
        "default_expanded": ["docs"],
        "on_select": selected_calls.append,
    }
    with TestRenderer.render(_page_for(ui_headless.TreeView, select_props, holder=select_holder)) as result:
        _flush(select_holder, result)
        press(select_holder, result, "Guides", "Enter")
        assert selected_calls == ["guides"]
        assert _attr(item_by_label(_search_root(result), "Guides"), "aria-selected") == "true"
        press(select_holder, result, "Readme", " ")
        assert selected_calls == ["guides", "readme"]
        assert _attr(item_by_label(_search_root(result), "Readme"), "aria-selected") == "true"
        assert _attr(item_by_label(_search_root(result), "Guides"), "aria-selected") != "true"

    disabled_items: list[dict[str, Any]] = [
        {
            "id": "docs",
            "label": "Docs",
            "disabled": True,
            "children": [
                {
                    "id": "guides",
                    "label": "Guides",
                    "children": [
                        {"id": "intro", "label": "Introduction"},
                        {"id": "advanced", "label": "Advanced"},
                    ],
                },
                {"id": "readme", "label": "Readme"},
            ],
        },
        {
            "id": "src",
            "label": "Source",
            "children": [
                {"id": "main", "label": "Main"},
            ],
        },
    ]
    disabled_holder: dict[str, Any] = {}
    with TestRenderer.render(
        _page_for(
            ui_headless.TreeView,
            {"items": disabled_items, "default_expanded": []},
            holder=disabled_holder,
        )
    ) as result:
        _flush(disabled_holder, result)
        assert _attr(item_by_label(_search_root(result), "Docs"), "aria-expanded") == "false"
        press(disabled_holder, result, "Docs", "ArrowRight")
        assert _attr(item_by_label(_search_root(result), "Docs"), "aria-expanded") == "false"
        press(disabled_holder, result, "Docs", "ArrowDown")
        assert focused_label(_search_root(result)) == "Source"

    disabled_open_holder: dict[str, Any] = {}
    with TestRenderer.render(
        _page_for(
            ui_headless.TreeView,
            {"items": disabled_items, "default_expanded": ["docs"]},
            holder=disabled_open_holder,
        )
    ) as result:
        _flush(disabled_open_holder, result)
        assert _attr(item_by_label(_search_root(result), "Docs"), "aria-expanded") == "true"
        press(disabled_open_holder, result, "Docs", "ArrowLeft")
        assert _attr(item_by_label(_search_root(result), "Docs"), "aria-expanded") == "true"


@pytest.mark.spec("TEST-UIADV-004")
def test_breadcrumb_semantic_trail_current_and_separators() -> None:
    def nav_of(body: Any) -> Any:
        navs = _by_tag(body, "nav")
        assert navs, "expected a nav breadcrumb landmark"
        return navs[0]

    def trail_items(body: Any) -> list[Any]:
        return _by_tag(nav_of(body), "li")

    def separators(body: Any) -> list[Any]:
        return [
            node for node in _find_all(nav_of(body), lambda candidate: True) if _attr(node, "aria-hidden") == "true"
        ]

    three_holder: dict[str, Any] = {}
    three_props: dict[str, Any] = {
        "items": [
            {"label": "Home", "href": "/home"},
            {"label": "Datasets", "href": "/datasets"},
            {"label": "Q4"},
        ]
    }
    with TestRenderer.render(_page_for(ui_headless.Breadcrumb, three_props, holder=three_holder)) as result:
        _flush(three_holder, result)
        body = _search_root(result)
        nav = nav_of(body)
        assert _attr(nav, "aria-label") == "Breadcrumb"
        assert _by_tag(nav, "ol")
        items = trail_items(body)
        assert len(items) == 3
        assert "Home" in _text(items[0])
        assert "Datasets" in _text(items[1])
        assert "Q4" in _text(items[2])
        assert not _carries(items[0], "aria-current", "page")
        assert not _carries(items[1], "aria-current", "page")
        assert _carries(items[2], "aria-current", "page")
        found_separators = separators(body)
        assert len(found_separators) == 2
        for separator in found_separators:
            assert _attr(separator, "aria-hidden") == "true"
        hrefs = [
            _attr(node, "href") for node in _find_all(nav, lambda candidate: True) if _attr(node, "href") is not None
        ]
        assert "/home" in hrefs
        assert "/datasets" in hrefs

    single_holder: dict[str, Any] = {}
    with TestRenderer.render(
        _page_for(
            ui_headless.Breadcrumb,
            {"items": [{"label": "Home", "href": "/home"}]},
            holder=single_holder,
        )
    ) as result:
        _flush(single_holder, result)
        body = _search_root(result)
        items = trail_items(body)
        assert len(items) == 1
        assert _carries(items[0], "aria-current", "page")
        assert separators(body) == []

    empty_holder: dict[str, Any] = {}
    with TestRenderer.render(_page_for(ui_headless.Breadcrumb, {"items": []}, holder=empty_holder)) as result:
        _flush(empty_holder, result)
        body = _search_root(result)
        assert _attr(nav_of(body), "aria-label") == "Breadcrumb"
        assert trail_items(body) == []
        assert separators(body) == []

    for href in ("javascript:alert(1)", "data:text/html;base64,PHNjcmlwdD4="):
        unsafe_holder: dict[str, Any] = {}
        unsafe_props: dict[str, Any] = {
            "items": [
                {"label": "Home", "href": href},
                {"label": "Current"},
            ]
        }
        with TestRenderer.render(_page_for(ui_headless.Breadcrumb, unsafe_props, holder=unsafe_holder)) as result:
            _flush(unsafe_holder, result)
            nav = nav_of(_search_root(result))
            rendered_hrefs = [
                _attr(node, "href")
                for node in _find_all(nav, lambda candidate: True)
                if _attr(node, "href") is not None
            ]
            assert rendered_hrefs == []


@pytest.mark.spec("TEST-UIADV-005")
def test_stepper_states_and_disabled_click_block() -> None:
    step_data: list[dict[str, Any]] = [
        {"label": "Account", "state": "completed"},
        {"label": "Profile", "description": "Your details", "state": "active"},
        {"label": "Review", "state": "error"},
        {"label": "Done", "state": "upcoming", "disabled": True},
    ]

    def step_nodes(body: Any) -> list[Any]:
        return [node for node in _find_all(body, lambda candidate: True) if _attr(node, "data-state") is not None]

    def step_by_state(body: Any, state: str) -> Any:
        for node in step_nodes(body):
            if _attr(node, "data-state") == state:
                return node
        raise AssertionError(f"expected a step with data-state={state!r}")

    def node_disabled(node: Any) -> bool:
        return (
            _attr(node, "disabled") is not None
            or bool(getattr(node, "disabled", False))
            or _attr(node, "aria-disabled") == "true"
            or _attr(node, "data-disabled") == "true"
        )

    first_holder: dict[str, Any] = {}
    with TestRenderer.render(
        _page_for(
            ui_headless.Stepper,
            {"steps": list(step_data), "aria_label": "Progress"},
            holder=first_holder,
        )
    ) as result:
        _flush(first_holder, result)
        body = _search_root(result)
        states = [_attr(node, "data-state") for node in step_nodes(body)]
        assert states == ["completed", "active", "error", "upcoming"]
        completed = step_by_state(body, "completed")
        active = step_by_state(body, "active")
        error = step_by_state(body, "error")
        upcoming = step_by_state(body, "upcoming")
        assert _attr(completed, "data-state") == "completed"
        assert _attr(active, "data-state") == "active"
        assert _attr(active, "aria-current") == "step" or _carries(active, "aria-current", "step")
        assert _attr(error, "data-state") == "error"
        assert _attr(upcoming, "data-state") == "upcoming"
        assert node_disabled(upcoming)
        assert "Account" in _text(completed)
        assert "Profile" in _text(active)
        assert "Review" in _text(error)
        assert "Done" in _text(upcoming)

    clicks: list[Any] = []
    click_holder: dict[str, Any] = {}
    click_props: dict[str, Any] = {
        "steps": list(step_data),
        "on_step_click": clicks.append,
    }
    with TestRenderer.render(_page_for(ui_headless.Stepper, click_props, holder=click_holder)) as result:
        _flush(click_holder, result)
        _click(step_by_state(_search_root(result), "upcoming"))
        _flush(click_holder, result)
        assert len(clicks) == 0
        _click(step_by_state(_search_root(result), "completed"))
        _flush(click_holder, result)
        assert clicks == [0]


@pytest.mark.spec("TEST-UIADV-006")
def test_code_input_gutter_tab_and_escape_exit() -> None:
    lang_holder: dict[str, Any] = {}
    lang_props: dict[str, Any] = {
        "value": Signal(""),
        "language": "python",
        "aria_label": "Code",
    }
    with TestRenderer.render(_page_for(ui_headless.CodeInput, lang_props, holder=lang_holder)) as result:
        _flush(lang_holder, result)
        body = _search_root(result)
        textarea = _find_textarea(body)
        assert _attr(textarea, "spellcheck") == "false"
        style = (_attr(textarea, "style") or "").lower()
        class_tokens = " ".join((_attr(textarea, "class") or "").split()).lower()
        assert "monospace" in style or "mono" in class_tokens
        language_nodes = [
            node for node in _find_all(body, lambda candidate: True) if _attr(node, "data-language") == "python"
        ]
        assert language_nodes

    for value, expected_count in (("", 1), ("a\n", 2)):
        gutter_holder: dict[str, Any] = {}
        gutter_props: dict[str, Any] = {
            "value": Signal(value),
            "line_numbers": True,
            "cls_line_number": "acc-line-number",
        }
        with TestRenderer.render(_page_for(ui_headless.CodeInput, gutter_props, holder=gutter_holder)) as result:
            _flush(gutter_holder, result)
            gutters = _by_class_token(_search_root(result), "acc-line-number")
            assert len(gutters) == expected_count
            texts = [_text(node).strip() for node in gutters]
            assert texts == [str(index + 1) for index in range(expected_count)]

    tab_value: Signal[Any] = Signal("ab")
    tab_changes: list[Any] = []

    def tab_on_change(value: Any) -> None:
        tab_changes.append(value)
        tab_value.value = value

    tab_holder: dict[str, Any] = {}
    tab_props: dict[str, Any] = {
        "value": tab_value,
        "on_change": tab_on_change,
        "indent": "  ",
        "line_numbers": True,
    }
    with TestRenderer.render(_page_for(ui_headless.CodeInput, tab_props, holder=tab_holder)) as result:
        _flush(tab_holder, result)
        textarea = _find_textarea(_search_root(result))
        textarea.selectionStart = 1
        textarea.selectionEnd = 1
        event = _dispatch(textarea, "keydown", key="Tab")
        _flush(tab_holder, result)
        assert event.defaultPrevented is True
        assert tab_changes == ["a  b"]
        assert tab_value.value == "a  b"

    esc_value: Signal[Any] = Signal("ab")
    esc_changes: list[Any] = []

    def esc_on_change(value: Any) -> None:
        esc_changes.append(value)
        esc_value.value = value

    esc_holder: dict[str, Any] = {}
    esc_props: dict[str, Any] = {
        "value": esc_value,
        "on_change": esc_on_change,
        "indent": "  ",
        "line_numbers": True,
    }
    with TestRenderer.render(_page_for(ui_headless.CodeInput, esc_props, holder=esc_holder)) as result:
        _flush(esc_holder, result)
        textarea = _find_textarea(_search_root(result))
        textarea.selectionStart = 1
        textarea.selectionEnd = 1
        _dispatch(textarea, "keydown", key="Escape")
        _flush(esc_holder, result)
        tab_event = _dispatch(_find_textarea(_search_root(result)), "keydown", key="Tab")
        _flush(esc_holder, result)
        assert tab_event.defaultPrevented is False
        assert esc_changes == []
        assert esc_value.value == "ab"


@pytest.mark.spec("TEST-UIADV-007")
def test_advanced_controls_validation_cls_legacy_and_namespaces(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

    for minimum, maximum in ((10, 5), (10, 10)):
        range_page = _page_for(
            ui.RangeSlider,
            {"value": Signal((0, 0)), "min": minimum, "max": maximum, "step": 1},
        )
        with pytest.raises(ValueError, match="min must be less than max"), TestRenderer.render(range_page):
            pass

    cases: list[tuple[str, dict[str, Any], dict[str, str]]] = [
        (
            "Combobox",
            {
                "options": list(_OPTIONS),
                "value": Signal(["apple"]),
                "multiple": True,
                "open": Signal(True),
                "placeholder": "Pick",
            },
            {
                "control": "cls_control",
                "input": "cls_input",
                "chips": "cls_chips",
                "chip": "cls_chip",
                "listbox": "cls_listbox",
                "option": "cls_option",
            },
        ),
        (
            "RangeSlider",
            {
                "value": Signal((20, 80)),
                "min": 0,
                "max": 100,
                "step": 1,
                "aria_label_low": "Low",
                "aria_label_high": "High",
                "format_value": lambda value: str(value),
            },
            {
                "track": "cls_track",
                "range": "cls_range",
                "thumb": "cls_thumb",
                "thumb-low": "cls_thumb_low",
                "thumb-high": "cls_thumb_high",
                "readout": "cls_readout",
            },
        ),
        (
            "TreeView",
            {
                "items": _TREE_ITEMS,
                "default_expanded": ["docs"],
            },
            {
                "item": "cls_item",
                "row": "cls_row",
                "toggle": "cls_toggle",
                "label": "cls_label",
                "group": "cls_group",
            },
        ),
        (
            "Breadcrumb",
            {
                "items": [
                    {"label": "Home", "href": "/home"},
                    {"label": "Datasets", "href": "/datasets"},
                    {"label": "Q4"},
                ],
            },
            {
                "list": "cls_list",
                "item": "cls_item",
                "link": "cls_link",
                "current": "cls_current",
                "separator": "cls_separator",
            },
        ),
        (
            "Stepper",
            {
                "steps": [
                    {"label": "Account", "description": "First", "state": "completed"},
                    {"label": "Profile", "description": "Second", "state": "active"},
                ],
            },
            {
                "list": "cls_list",
                "step": "cls_step",
                "indicator": "cls_indicator",
                "label": "cls_label",
                "description": "cls_description",
                "connector": "cls_connector",
            },
        ),
        (
            "CodeInput",
            {
                "value": Signal("a\nb"),
                "language": "python",
                "line_numbers": True,
            },
            {
                "gutter": "cls_gutter",
                "line-number": "cls_line_number",
                "textarea": "cls_textarea",
                "language": "cls_language",
            },
        ),
    ]
    for name, base_props, parts in cases:
        kebab_name = _ADVANCED_KEBAB[name]
        for module in (ui_headless, ui):
            props: dict[str, Any] = dict(base_props)
            root_token = f"acc-{kebab_name}-root"
            props["cls"] = root_token
            for suffix, cls_prop in parts.items():
                props[cls_prop] = f"acc-{kebab_name}-{suffix}"
            holder: dict[str, Any] = {}
            with TestRenderer.render(_page_for(getattr(module, name), props, holder=holder)) as result:
                _flush(holder, result)
                body = _search_root(result)
                headless_root = f"webcompy-headless-{kebab_name}"
                themed_root = f"webcompy-{kebab_name}"
                if module is ui:
                    _assert_class_order(body, headless_root, [headless_root, themed_root, root_token])
                else:
                    _assert_class_order(body, headless_root, [headless_root, root_token])
                for suffix in parts:
                    headless_part = f"webcompy-headless-{kebab_name}-{suffix}"
                    themed_part = f"webcompy-{kebab_name}-{suffix}"
                    user_token = f"acc-{kebab_name}-{suffix}"
                    if module is ui:
                        _assert_class_order(
                            body,
                            headless_part,
                            [headless_part, themed_part, user_token],
                        )
                    else:
                        _assert_class_order(body, headless_part, [headless_part, user_token])

    for module in (ui_headless, ui):
        empty_holder: dict[str, Any] = {}
        empty_props: dict[str, Any] = {
            "options": list(_OPTIONS),
            "value": Signal(""),
            "multiple": False,
            "open": Signal(True),
            "query": "zzz",
            "empty_text": "No matches",
            "cls_empty": "acc-combobox-empty",
        }
        with TestRenderer.render(_page_for(module.Combobox, empty_props, holder=empty_holder)) as result:
            _flush(empty_holder, result)
            body = _search_root(result)
            if module is ui:
                _assert_class_order(
                    body,
                    "webcompy-headless-combobox-empty",
                    [
                        "webcompy-headless-combobox-empty",
                        "webcompy-combobox-empty",
                        "acc-combobox-empty",
                    ],
                )
            else:
                _assert_class_order(
                    body,
                    "webcompy-headless-combobox-empty",
                    ["webcompy-headless-combobox-empty", "acc-combobox-empty"],
                )
            assert "No matches" in _text(_first_by_class_token(body, "webcompy-headless-combobox-empty"))

    legacy_minimal: dict[str, dict[str, Any]] = {
        "Combobox": {"options": list(_OPTIONS), "value": Signal("")},
        "RangeSlider": {"value": Signal((0, 10)), "min": 0, "max": 100, "step": 1},
        "TreeView": {"items": []},
        "Breadcrumb": {"items": []},
        "Stepper": {"steps": []},
        "CodeInput": {"value": Signal("")},
    }
    for name in _ADVANCED_KEBAB:
        for module in (ui_headless, ui):
            _assert_legacy_rejected(getattr(module, name), dict(legacy_minimal[name]))

    for name, kebab_name in _ADVANCED_KEBAB.items():
        assert getattr(ui, name) is getattr(ui_components, name), name
        assert getattr(ui, name) is not getattr(ui_headless, name), name
        assert getattr(ui_headless, name).custom_element_name == f"headless-{kebab_name}", name
        assert getattr(ui_components, name).custom_element_name == f"webcompy-{kebab_name}", name
        assert getattr(ui, name).custom_element_name == f"webcompy-{kebab_name}", name
        for module in (ui, ui_components, ui_headless):
            assert name in module.__all__, name
            assert f"{name}Props" in module.__all__, name


@pytest.mark.spec("TEST-UICHAT-001")
def test_chat_message_xss_avatar_streaming_and_markdown() -> None:
    components: list[Any] = [ui_headless.ChatMessage, ui.ChatMessage]

    for component in components:
        holder: dict[str, Any] = {}
        with TestRenderer.render(
            _page_for(
                component,
                {"role": "assistant", "content": "hi", "streaming": True},
                holder=holder,
            )
        ) as result:
            _flush(holder, result)
            body = _search_root(result)
            assert _by_class_token(body, "webcompy-headless-chat-message")
            root = _by_class_token(body, "webcompy-headless-chat-message")[0]
            assert _attr(root, "data-role") == "assistant"
            assert _attr(root, "data-streaming") == "true"

    for role in ("user", "assistant", "system"):
        for component in components:
            role_holder: dict[str, Any] = {}
            with TestRenderer.render(
                _page_for(component, {"role": role, "content": "hello"}, holder=role_holder)
            ) as result:
                _flush(role_holder, result)
                body = _search_root(result)
                roots = _by_class_token(body, "webcompy-headless-chat-message")
                assert roots
                assert _attr(roots[0], "data-role") == role
                assert _attr(roots[0], "data-streaming") == "false"

    for component in components:
        raw_holder: dict[str, Any] = {}
        with TestRenderer.render(
            _page_for(
                component,
                {"role": "assistant", "content": "<script>alert(1)</script>"},
                holder=raw_holder,
            )
        ) as result:
            _flush(raw_holder, result)
            body = _search_root(result)
            assert _by_tag(body, "script") == []
            html_text = result.to_html()
            assert "<script" not in html_text.lower()
            assert "&lt;script&gt;" in html_text
            assert "alert(1)" in html_text

    for avatar_url in (
        " JaVa\tScRiPt:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)",
    ):
        for component in components:
            unsafe_holder: dict[str, Any] = {}
            with TestRenderer.render(
                _page_for(
                    component,
                    {
                        "role": "assistant",
                        "content": "hi",
                        "avatar": avatar_url,
                        "avatar_alt": "evil",
                    },
                    holder=unsafe_holder,
                )
            ) as result:
                _flush(unsafe_holder, result)
                body = _search_root(result)
                assert _by_tag(body, "img") == []
                assert "<img" not in result.to_html().lower()

    for component in components:
        safe_holder: dict[str, Any] = {}
        with TestRenderer.render(
            _page_for(
                component,
                {
                    "role": "assistant",
                    "content": "hi",
                    "avatar": "https://example.com/avatar.png",
                    "avatar_alt": "Ada avatar",
                },
                holder=safe_holder,
            )
        ) as result:
            _flush(safe_holder, result)
            images = _by_tag(_search_root(result), "img")
            assert len(images) == 1
            assert _attr(images[0], "src") == "https://example.com/avatar.png"
            assert _attr(images[0], "alt") == "Ada avatar"

    for component in components:
        md_holder: dict[str, Any] = {}
        with TestRenderer.render(
            _page_for(
                component,
                {
                    "role": "assistant",
                    "content": "# Title\n\n<script>alert(1)</script>",
                    "markdown": True,
                },
                holder=md_holder,
            )
        ) as result:
            _flush(md_holder, result)
            body = _search_root(result)
            headings = _by_tag(body, "h1")
            assert headings
            assert _text(headings[0]).strip() == "Title"
            assert _by_tag(body, "script") == []
            assert "<script" not in result.to_html().lower()

    def slot_content() -> Any:
        return ui.Markdown({"content": "## Slot heading\n\n<script>alert(1)</script>"})

    for component in components:
        slot_holder: dict[str, Any] = {}
        with TestRenderer.render(
            _page_for(
                component,
                {"role": "assistant"},
                slots={"default": slot_content},
                holder=slot_holder,
            )
        ) as result:
            _flush(slot_holder, result)
            body = _search_root(result)
            headings = _by_tag(body, "h2")
            assert headings
            assert _text(headings[0]).strip() == "Slot heading"
            assert _by_tag(body, "script") == []
            assert "<script" not in result.to_html().lower()


@pytest.mark.spec("TEST-UICHAT-002")
def test_chat_input_ime_guards_trim_clear_autogrow_and_stop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def input_props(
        value_sig: Signal[str],
        changes: list[str],
        submits: list[str],
        **extra: Any,
    ) -> dict[str, Any]:
        def on_change(value: str) -> None:
            changes.append(value)
            value_sig.value = value

        props: dict[str, Any] = {
            "value": value_sig,
            "on_change": on_change,
            "on_submit": submits.append,
            "placeholder": "Type a message",
            "aria_label": "Message input",
        }
        props.update(extra)
        return props

    def type_text(holder: dict[str, Any], result: Any, text: str, value_sig: Any = None) -> Any:
        if value_sig is not None:
            value_sig.value = text
            _flush(holder, result)
        textarea = _find_textarea(_search_root(result))
        textarea.value = text
        _dispatch(textarea, "input")
        _flush(holder, result)
        return _find_textarea(_search_root(result))

    def press_enter(holder: dict[str, Any], result: Any, **attrs: Any) -> Any:
        textarea = _find_textarea(_search_root(result))
        event = _dispatch(textarea, "keydown", key="Enter", **attrs)
        _flush(holder, result)
        return event

    def was_cleared(result: Any, value_sig: Any, changes: list[str]) -> bool:
        if value_sig is not None and value_sig.value == "":
            return True
        if changes and changes[-1] == "":
            return True
        textarea = _find_textarea(_search_root(result))
        return _textarea_text(textarea) == ""

    components: list[Any] = [ui_headless.ChatInput, ui.ChatInput]

    for component in components:
        value_sig: Signal[str] = Signal("")
        changes: list[str] = []
        submits: list[str] = []
        holder: dict[str, Any] = {}
        with TestRenderer.render(
            _page_for(component, input_props(value_sig, changes, submits), holder=holder)
        ) as result:
            _flush(holder, result)
            type_text(holder, result, "hello", value_sig)
            press_enter(holder, result, isComposing=True)
            assert submits == []
            press_enter(holder, result)
            assert submits == ["hello"]
            assert was_cleared(result, value_sig, changes)

    for component in components:
        value_sig = Signal("")
        changes = []
        submits = []
        holder = {}
        with TestRenderer.render(
            _page_for(component, input_props(value_sig, changes, submits), holder=holder)
        ) as result:
            _flush(holder, result)
            type_text(holder, result, "hello", value_sig)
            press_enter(holder, result, keyCode=229)
            assert submits == []
            press_enter(holder, result)
            assert submits == ["hello"]
            assert was_cleared(result, value_sig, changes)

    for component in components:
        value_sig = Signal("")
        changes = []
        submits = []
        holder = {}
        with TestRenderer.render(
            _page_for(component, input_props(value_sig, changes, submits), holder=holder)
        ) as result:
            _flush(holder, result)
            textarea = type_text(holder, result, "hello", value_sig)
            _dispatch(textarea, "compositionstart")
            _flush(holder, result)
            press_enter(holder, result)
            assert submits == []
            _dispatch(_find_textarea(_search_root(result)), "compositionend")
            _flush(holder, result)
            press_enter(holder, result)
            assert submits == ["hello"]
            assert was_cleared(result, value_sig, changes)

    for component in components:
        value_sig = Signal("")
        changes = []
        submits = []
        holder = {}
        with TestRenderer.render(
            _page_for(component, input_props(value_sig, changes, submits), holder=holder)
        ) as result:
            _flush(holder, result)
            type_text(holder, result, "   ", value_sig)
            press_enter(holder, result)
            assert submits == []

    for component in components:
        value_sig = Signal("")
        changes = []
        submits = []
        holder = {}
        with TestRenderer.render(
            _page_for(component, input_props(value_sig, changes, submits), holder=holder)
        ) as result:
            _flush(holder, result)
            type_text(holder, result, "hello", value_sig)
            shift_event = press_enter(holder, result, shiftKey=True)
            assert submits == []
            assert shift_event.defaultPrevented is False
            press_enter(holder, result)
            assert submits == ["hello"]

    for component in components:
        value_sig = Signal("")
        changes = []
        submits = []
        holder = {}
        with TestRenderer.render(
            _page_for(component, input_props(value_sig, changes, submits), holder=holder)
        ) as result:
            _flush(holder, result)
            type_text(holder, result, " hello ", value_sig)
            press_enter(holder, result)
            assert submits == ["hello"]
            assert was_cleared(result, value_sig, changes)
            assert value_sig.value == ""

    for component in components:
        value_sig = Signal("")
        changes = []
        submits = []
        stops: list[str] = []

        def on_stop(stops_list: list[str] = stops) -> None:
            stops_list.append("stop")

        holder = {}
        streaming_props = input_props(
            value_sig,
            changes,
            submits,
            streaming=True,
            submit_label="Send",
            stop_label="Stop",
            on_stop=on_stop,
        )
        with TestRenderer.render(_page_for(component, streaming_props, holder=holder)) as result:
            _flush(holder, result)
            type_text(holder, result, "hello", value_sig)
            press_enter(holder, result)
            assert submits == []
            body = _search_root(result)
            assert _maybe_button(body, "Send") is None
            _click(_button_by_label(body, "Stop"))
            _flush(holder, result)
            assert stops == ["stop"]

    monkeypatch.setattr("webcompy.utils._environment.is_live_client", lambda: True)
    for component in components:
        value_sig = Signal("")
        changes = []
        submits = []
        holder = {}
        grow_props = input_props(value_sig, changes, submits, rows=1, max_rows=3)
        with TestRenderer.render(_page_for(component, grow_props, holder=holder)) as result:
            _flush(holder, result)
            many_lines = "\n".join(f"line {index}" for index in range(10))
            textarea = type_text(holder, result, many_lines, value_sig)
            rows_attr = _attr(textarea, "rows")
            style = (_attr(textarea, "style") or "").lower()
            assert rows_attr == "3" or "height" in style

    for component in components:
        multi_holder: dict[str, Any] = {}
        multi_props = input_props(Signal("a\nb\nc"), [], [], rows=1, max_rows=6)
        with TestRenderer.render(_page_for(component, multi_props, holder=multi_holder)) as result:
            _flush(multi_holder, result)
            assert _attr(_find_textarea(_search_root(result)), "rows") == "1"

    monkeypatch.setattr("webcompy.utils._environment.is_live_client", lambda: False)
    for component in components:
        ssr_html = _render_ssr(
            _page_for(
                component,
                {
                    "value": "draft\nline two",
                    "rows": 2,
                    "max_rows": 6,
                    "placeholder": "Type a message",
                    "aria_label": "Message input",
                },
            )
        )
        match = re.search(r"<textarea\b[^>]*>", ssr_html, flags=re.IGNORECASE)
        assert match is not None
        tag = match.group(0)
        assert 'rows="2"' in tag
        style_match = re.search(r'style="([^"]*)"', tag, flags=re.IGNORECASE)
        style_text = style_match.group(1).lower() if style_match else ""
        assert "height" not in style_text


@pytest.mark.spec("TEST-UICHAT-003")
def test_chat_thread_log_pinning_growth_jump_ssr_and_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("webcompy.utils._environment.is_live_client", lambda: True)
    components: list[Any] = [ui_headless.ChatThread, ui.ChatThread]

    for component in components:
        holder: dict[str, Any] = {}
        with TestRenderer.render(
            _page_for(
                component,
                {"aria_label": "Conversation", "bottom_threshold": 24},
                slots={"default": lambda: "hello"},
                holder=holder,
            )
        ) as result:
            _flush(holder, result)
            log = _log_element(_search_root(result))
            assert _attr(log, "role") == "log"
            assert _attr(log, "aria-label") == "Conversation"
            assert _attr(log, "aria-live") == "polite"

    for component in components:
        host = ChatHostPort()
        trigger: Signal[int] = Signal(0)
        messages: list[str] = ["first"]

        def slot_content(messages_list: list[str] = messages) -> list[str]:
            return list(messages_list)

        holder = {}
        growth_props: dict[str, Any] = {
            "bottom_threshold": 0,
            "jump_label": "Jump to bottom",
            "scroll_trigger": trigger,
        }
        with TestRenderer.render(
            _page_for(
                component,
                growth_props,
                slots={"default": slot_content},
                holder=holder,
                host=host,
            )
        ) as result:
            _flush(holder, result)
            body = _search_root(result)
            log = _log_element(body)
            _stub_scroll_metrics(log, scroll_height=1000, client_height=200, scroll_top=800)
            _dispatch(log, "scroll")
            _flush(holder, result)
            assert _maybe_button(body, "Jump to bottom") is None

            messages.append("second")
            log = _log_element(_search_root(result))
            log.scrollHeight = 1200
            _flush(holder, result)
            _fire_observers(host)
            trigger.value += 1
            _flush(holder, result)
            log = _log_element(_search_root(result))
            assert float(getattr(log, "scrollTop", 0) or 0) == 1200

            messages[1] = messages[1] + " token"
            log.scrollHeight = 1400
            _flush(holder, result)
            _fire_observers(host)
            trigger.value += 1
            _flush(holder, result)
            log = _log_element(_search_root(result))
            assert float(getattr(log, "scrollTop", 0) or 0) == 1400

            log.scrollTop = 0
            _dispatch(log, "scroll")
            _flush(holder, result)
            body = _search_root(result)
            jump_button = _button_by_label(body, "Jump to bottom")
            log = _log_element(body)
            log.scrollHeight = 1600
            _fire_observers(host)
            trigger.value += 1
            _flush(holder, result)
            log = _log_element(_search_root(result))
            assert float(getattr(log, "scrollTop", 0) or 0) == 0

            _click(jump_button)
            _flush(holder, result)
            log = _log_element(_search_root(result))
            assert float(getattr(log, "scrollTop", 0) or 0) == 1600
            assert _maybe_button(_search_root(result), "Jump to bottom") is None

    for component in components:
        host = ChatHostPort()
        trigger = Signal(0)
        holder = {}
        clamp_props: dict[str, Any] = {
            "bottom_threshold": -5,
            "jump_label": "Jump to bottom",
            "scroll_trigger": trigger,
        }
        with TestRenderer.render(
            _page_for(
                component,
                clamp_props,
                slots={"default": lambda: "hello"},
                holder=holder,
                host=host,
            )
        ) as result:
            _flush(holder, result)
            log = _log_element(_search_root(result))
            _stub_scroll_metrics(log, scroll_height=1000, client_height=200, scroll_top=803)
            _dispatch(log, "scroll")
            _flush(holder, result)
            assert _maybe_button(_search_root(result), "Jump to bottom") is None
            log = _log_element(_search_root(result))
            log.scrollHeight = 1100
            _fire_observers(host)
            trigger.value += 1
            _flush(holder, result)
            log = _log_element(_search_root(result))
            assert float(getattr(log, "scrollTop", 0) or 0) == 1100

    monkeypatch.setattr("webcompy.utils._environment.is_live_client", lambda: False)
    for component in components:
        host = ChatHostPort()
        holder = {}
        ssr_props: dict[str, Any] = {"bottom_threshold": 0, "jump_label": "Jump to bottom"}
        with TestRenderer.render(
            _page_for(
                component,
                ssr_props,
                slots={"default": lambda: "hello"},
                holder=holder,
                host=host,
            )
        ) as result:
            _flush(holder, result)
            assert host.observers == []
            assert host.requested_globals == []
            assert host.window_handlers.get("resize", []) == []
            body = _search_root(result)
            log = _log_element(body)
            _stub_scroll_metrics(log, scroll_height=1000, client_height=200, scroll_top=0)
            _dispatch(log, "scroll")
            _flush(holder, result)
            assert _maybe_button(_search_root(result), "Jump to bottom") is None

    for component in components:
        ssr_html = _render_ssr(
            _page_for(
                component,
                {
                    "aria_label": "Conversation",
                    "bottom_threshold": 0,
                    "jump_label": "Jump to bottom",
                },
                slots={"default": lambda: "hello"},
            )
        )
        assert 'role="log"' in ssr_html
        assert 'aria-live="polite"' in ssr_html
        assert 'aria-label="Conversation"' in ssr_html
        assert "Jump to bottom" not in ssr_html

    monkeypatch.setattr("webcompy.utils._environment.is_live_client", lambda: True)
    for component in components:
        host = ChatHostPort()
        ffi = RecordingFFIPort()
        show_signal: Signal[bool] = Signal(True)
        holder = {}
        cleanup_props: dict[str, Any] = {
            "bottom_threshold": 0,
            "jump_label": "Jump to bottom",
        }
        with TestRenderer.render(
            _page_for(
                component,
                cleanup_props,
                slots={"default": lambda: "hello"},
                holder=holder,
                host=host,
                ffi=ffi,
                show_signal=show_signal,
            )
        ) as result:
            _flush(holder, result)
            log = _log_element(_search_root(result))
            _stub_scroll_metrics(log, scroll_height=1000, client_height=200, scroll_top=800)
            _dispatch(log, "scroll")
            _flush(holder, result)
            _fire_observers(host)
            _flush(holder, result)
            assert host.observers
            assert any(observer.observed for _kind, observer in host.observers)
            show_signal.value = False
            _flush(holder, result)
            assert all(observer.disconnect_calls >= 1 for _kind, observer in host.observers)
            assert host.window_handlers.get("resize", []) == []
            assert "resize" in host.window_removals
            assert ffi.created_proxies
            assert set(ffi.created_proxies) <= set(ffi.destroyed_proxies)
            _fire_observers(host)
            _flush(holder, result)
            assert _by_role(_search_root(result), "log") == []


@pytest.mark.spec("TEST-UICHAT-004")
def test_chat_components_cls_legacy_and_namespaces(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.utils._environment.is_live_client", lambda: True)
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

    for name, kebab_name in _CHAT_KEBAB.items():
        assert getattr(ui, name) is getattr(ui_components, name), name
        assert getattr(ui, name) is not getattr(ui_headless, name), name
        assert getattr(ui_headless, name).custom_element_name == f"headless-{kebab_name}", name
        assert getattr(ui_components, name).custom_element_name == f"webcompy-{kebab_name}", name
        assert getattr(ui, name).custom_element_name == f"webcompy-{kebab_name}", name
        for module in (ui, ui_components, ui_headless):
            assert name in module.__all__, name
            assert f"{name}Props" in module.__all__, name

    def assert_chat_order(body: Any, kebab: str, suffix: str, module: Any, suffix_token: str | None = None) -> None:
        token_suffix = suffix_token if suffix_token is not None else suffix
        headless_part = f"webcompy-headless-{kebab}-{token_suffix}"
        themed_part = f"webcompy-{kebab}-{token_suffix}"
        user_token = f"acc-{kebab}-{token_suffix}"
        if module is ui:
            _assert_class_order(body, headless_part, [headless_part, themed_part, user_token])
        else:
            _assert_class_order(body, headless_part, [headless_part, user_token])

    for module in (ui_headless, ui):
        holder: dict[str, Any] = {}
        message_props: dict[str, Any] = {
            "role": "assistant",
            "content": "hi",
            "name": "Ada",
            "timestamp": "10:24",
            "streaming": True,
            "avatar": "https://example.com/avatar.png",
            "avatar_alt": "Ada avatar",
            "cls": "acc-chat-message-root",
            "cls_avatar": "acc-chat-message-avatar",
            "cls_body": "acc-chat-message-body",
            "cls_header": "acc-chat-message-header",
            "cls_content": "acc-chat-message-content",
            "cls_timestamp": "acc-chat-message-timestamp",
            "cls_streaming": "acc-chat-message-streaming",
        }
        with TestRenderer.render(_page_for(module.ChatMessage, message_props, holder=holder)) as result:
            _flush(holder, result)
            body = _search_root(result)
            headless_root = "webcompy-headless-chat-message"
            if module is ui:
                _assert_class_order(
                    body,
                    headless_root,
                    [headless_root, "webcompy-chat-message", "acc-chat-message-root"],
                )
            else:
                _assert_class_order(body, headless_root, [headless_root, "acc-chat-message-root"])
            for suffix in ("avatar", "body", "header", "content", "timestamp", "streaming"):
                assert_chat_order(body, "chat-message", suffix, module)

    for module in (ui_headless, ui):
        value_sig: Signal[str] = Signal("")
        changes: list[str] = []
        submits: list[str] = []

        def on_change(value: str, sig: Signal[str] = value_sig, log: list[str] = changes) -> None:
            log.append(value)
            sig.value = value

        holder = {}
        input_props: dict[str, Any] = {
            "value": value_sig,
            "on_change": on_change,
            "on_submit": submits.append,
            "submit_label": "Send",
            "cls": "acc-chat-input-root",
            "cls_textarea": "acc-chat-input-textarea",
            "cls_actions": "acc-chat-input-actions",
            "cls_submit": "acc-chat-input-submit",
        }
        with TestRenderer.render(_page_for(module.ChatInput, input_props, holder=holder)) as result:
            _flush(holder, result)
            body = _search_root(result)
            headless_root = "webcompy-headless-chat-input"
            if module is ui:
                _assert_class_order(
                    body,
                    headless_root,
                    [headless_root, "webcompy-chat-input", "acc-chat-input-root"],
                )
            else:
                _assert_class_order(body, headless_root, [headless_root, "acc-chat-input-root"])
            for suffix in ("textarea", "actions", "submit"):
                assert_chat_order(body, "chat-input", suffix, module)

        stop_holder: dict[str, Any] = {}
        stop_props: dict[str, Any] = {
            "value": Signal(""),
            "streaming": True,
            "stop_label": "Stop",
            "on_stop": lambda: None,
            "cls_stop": "acc-chat-input-stop",
        }
        with TestRenderer.render(_page_for(module.ChatInput, stop_props, holder=stop_holder)) as result:
            _flush(stop_holder, result)
            assert_chat_order(_search_root(result), "chat-input", "stop", module)

    for module in (ui_headless, ui):
        host = ChatHostPort()
        holder = {}
        thread_props: dict[str, Any] = {
            "bottom_threshold": 0,
            "jump_label": "Jump to bottom",
            "cls": "acc-chat-thread-root",
            "cls_list": "acc-chat-thread-list",
            "cls_jump_button": "acc-chat-thread-jump-button",
        }
        with TestRenderer.render(
            _page_for(
                module.ChatThread,
                thread_props,
                slots={"default": lambda: "hello"},
                holder=holder,
                host=host,
            )
        ) as result:
            _flush(holder, result)
            body = _search_root(result)
            headless_root = "webcompy-headless-chat-thread"
            if module is ui:
                _assert_class_order(
                    body,
                    headless_root,
                    [headless_root, "webcompy-chat-thread", "acc-chat-thread-root"],
                )
            else:
                _assert_class_order(body, headless_root, [headless_root, "acc-chat-thread-root"])
            assert_chat_order(body, "chat-thread", "list", module)
            log = _log_element(body)
            _stub_scroll_metrics(log, scroll_height=1000, client_height=200, scroll_top=800)
            _dispatch(log, "scroll")
            _flush(holder, result)
            log = _log_element(_search_root(result))
            log.scrollTop = 0
            _dispatch(log, "scroll")
            _flush(holder, result)
            assert_chat_order(_search_root(result), "chat-thread", "jump-button", module)

    legacy_minimal: dict[str, dict[str, Any]] = {
        "ChatMessage": {"role": "user", "content": "hi"},
        "ChatInput": {},
        "ChatThread": {},
    }
    for name in _CHAT_KEBAB:
        for module in (ui_headless, ui):
            _assert_legacy_rejected(getattr(module, name), dict(legacy_minimal[name]))
