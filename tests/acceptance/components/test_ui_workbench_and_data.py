"""Acceptance tests for Tooltip, Popover, SplitPane, and the data display components."""

from __future__ import annotations

import contextlib
import math
import re
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, cast

import pytest

import webcompy.ui as ui
import webcompy.ui.components as ui_components
import webcompy.ui.headless as ui_headless
from webcompy.aio import AsyncState
from webcompy.components import ComponentContext, define_component
from webcompy.data import QueryResult
from webcompy.di import DIScope, inject
from webcompy.elements import raw as html
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY, CLIPBOARD_PORT_KEY, DOM_PORT_KEY, DOWNLOAD_PORT_KEY
from webcompy.signal import Signal
from webcompy_server.ports import ServerDownloadPort
from webcompy_testing import (
    FakeClipboardPort,
    FakeDOMNode,
    TestRenderer,
    VirtualDOMEvent,
    create_test_app,
    render_app_html,
    run_sync,
)

_page_counter = [0]

_WORKBENCH_NAMES = ("SplitPane", "DataTable", "Pagination", "Stat", "KeyValue", "EmptyState", "Chip")

_WORKBENCH_KEBAB = {
    "SplitPane": "split-pane",
    "DataTable": "data-table",
    "Pagination": "pagination",
    "Stat": "stat",
    "KeyValue": "key-value",
    "EmptyState": "empty-state",
    "Chip": "chip",
}


def _next_name(prefix: str) -> str:
    _page_counter[0] += 1
    return f"{prefix}-{_page_counter[0]}"


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current is None:
            continue
        if predicate(current):
            found.append(current)
        if hasattr(current, "childNodes"):
            for i in range(current.childNodes.length - 1, -1, -1):
                child = current.childNodes[i]
                if child is not None and hasattr(child, "childNodes"):
                    stack.append(child)
    return found


def _by_tag(root: Any, tag: str) -> list[Any]:
    lowered = tag.lower()
    return _find_all(root, lambda n: getattr(n, "nodeName", "").lower() == lowered)


def _by_role(root: Any, role: str) -> list[Any]:
    return _find_all(root, lambda n: hasattr(n, "getAttribute") and n.getAttribute("role") == role)


def _by_class_token(root: Any, token: str) -> list[Any]:
    return _find_all(root, lambda n: token in (n.getAttribute("class") or "").split())


def _first_by_class_token(root: Any, token: str) -> Any:
    nodes = _by_class_token(root, token)
    return nodes[0] if nodes else None


def _dispatch(node: Any, event_type: str, **attrs: Any) -> None:
    event = VirtualDOMEvent(event_type, bubbles=True, cancelable=True)
    for name, value in attrs.items():
        setattr(event, name, value)
    node.dispatchEvent(event)


def _click(node: Any) -> None:
    _dispatch(node, "click")


def _page_for(component: Any, props: dict[str, Any], slots: dict[str, Any] | None = None, holder: Any = None) -> Any:
    @define_component(custom_element_name=_next_name("acc-workbench"))
    def Page(
        _context: ComponentContext[None],
        _component: Any = component,
        _props: Any = props,
        _slots: Any = slots,
        _holder: Any = holder,
    ) -> Any:
        if _holder is not None:
            _holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
            _holder["dom"] = inject(DOM_PORT_KEY)
        if _slots is not None:
            return _component(_props, slots=_slots)
        return _component(_props)

    return Page


def _flush(holder: Any, result: Any) -> None:
    scheduler = holder.get("scheduler") if isinstance(holder, dict) else None
    if scheduler is not None:
        run_sync(scheduler.drain())
    transition_port = result.transition_port
    if transition_port is not None:
        transition_port.flush_frame()


def _drain(holder: dict[str, Any]) -> None:
    run_sync(holder["scheduler"].drain())


def _stub_anchor(holder: dict[str, Any], trigger: Any) -> None:
    class Rect:
        top = 40.0
        bottom = 120.0
        left = 24.0
        right = 96.0
        width = 72.0
        height = 80.0

    trigger.getBoundingClientRect = lambda: Rect()
    dom = holder.get("dom")
    if dom is not None:
        trigger_id = trigger.getAttribute("id")
        original = dom.get_element_by_id

        def lookup(element_id: Any, _orig: Any = original, _trigger: Any = trigger, _tid: Any = trigger_id) -> Any:
            return _trigger if _tid is not None and element_id == _tid else _orig(element_id)

        dom.get_element_by_id = lookup


def _stub_rects(body: Any) -> None:
    rect = SimpleNamespace(width=100, height=100, left=0, top=0, right=100, bottom=100, x=0, y=0)
    for node in _find_all(body, lambda n: True):
        with contextlib.suppress(Exception):
            node.getBoundingClientRect = lambda: rect
        with contextlib.suppress(Exception):
            node.clientWidth = 100
        with contextlib.suppress(Exception):
            node.clientHeight = 100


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


def _tag_with_role(html_text: str, role: str) -> str:
    match = re.search(r'<[^>]*role="' + role + r'"[^>]*>', html_text)
    assert match is not None, f"expected a tag with role={role!r}"
    return match.group(0)


def _assert_legacy_rejected(component: Any, props: dict[str, Any], slots: dict[str, Any] | None) -> None:
    for legacy_key in ("class_name", "class_legacy"):
        bad_props = {**props, legacy_key: "legacy"}

        @define_component(custom_element_name=_next_name("acc-legacy"))
        def Page(
            _context: ComponentContext[None], _component: Any = component, _props: Any = bad_props, _slots: Any = slots
        ) -> Any:
            if _slots is not None:
                return _component(_props, slots=_slots)
            return _component(_props)

        with pytest.raises(TypeError, match=legacy_key), TestRenderer.render(Page):
            pass


def _is_disabled(node: Any) -> bool:
    return node.getAttribute("disabled") is not None or bool(getattr(node, "disabled", False))


def _buttons(body: Any) -> list[Any]:
    return _by_tag(body, "button")


def _button_by_label(body: Any, label: str) -> Any:
    for node in _buttons(body):
        text = (node.textContent or "").strip().lower()
        aria_label = (node.getAttribute("aria-label") or "").lower()
        if label.lower() in text or label.lower() in aria_label:
            return node
    raise AssertionError(f"expected a button labelled {label!r}")


def _body_rows(body: Any) -> list[Any]:
    tbodies = _by_tag(body, "tbody")
    if tbodies:
        rows: list[Any] = []
        for tbody in tbodies:
            rows.extend(_by_tag(tbody, "tr"))
        return rows
    return [tr for tr in _by_tag(body, "tr") if not _by_tag(tr, "th")]


def _row_cell_texts(body: Any) -> list[list[str]]:
    return [[(td.textContent or "").strip() for td in _by_tag(row, "td")] for row in _body_rows(body)]


def _header_by_label(body: Any, label: str) -> Any:
    for header in _by_tag(body, "th"):
        if label.lower() in (header.textContent or "").lower():
            return header
    raise AssertionError(f"expected a header containing {label!r}")


def _click_header(body: Any, label: str) -> Any:
    header = _header_by_label(body, label)
    header_buttons = _by_tag(header, "button")
    _click(header_buttons[0] if header_buttons else header)
    return _header_by_label(body, label)


def _aria_sort(body: Any, label: str) -> str:
    return _header_by_label(body, label).getAttribute("aria-sort") or "none"


def _type_filter(body: Any, value: str) -> None:
    candidates = _by_tag(body, "input")
    assert candidates, "expected a filter input"
    node = candidates[0]
    node.value = value
    node.setAttribute("value", value)
    _dispatch(node, "input")
    node.setAttribute("value", value)


def _row_checkboxes(body: Any) -> list[Any]:
    checkboxes: list[Any] = []
    for row in _body_rows(body):
        for node in _by_tag(row, "input"):
            if (node.getAttribute("type") or "").lower() == "checkbox":
                checkboxes.append(node)
    return checkboxes


def _select_row(body: Any, index: int) -> None:
    checkboxes = _row_checkboxes(body)
    assert len(checkboxes) > index, "expected a row selection checkbox"
    checkbox = checkboxes[index]
    checkbox.checked = True
    _click(checkbox)
    _dispatch(checkbox, "change")


def _selected_row_texts(body: Any) -> list[str]:
    selected: list[str] = []
    for row in _body_rows(body):
        if row.getAttribute("aria-selected") == "true" or row.getAttribute("data-selected") == "true":
            selected.append((row.textContent or "").strip())
    return selected


def _make_query_result(
    *, data: Any = None, error: Any = None, state: Any = None, is_fetching: bool = False, is_stale: bool = False
) -> tuple[Any, list[str]]:
    calls: list[str] = []

    async def refetch() -> Any:
        calls.append("refetch")
        return data

    query_result = cast("Any", QueryResult)(
        data=Signal(data),
        error=Signal(error),
        state=Signal(state if state is not None else AsyncState.SUCCESS),
        is_fetching=Signal(is_fetching),
        is_stale=Signal(is_stale),
        from_cache=Signal(False),
        refetch_fn=refetch,
    )
    return query_result, calls


@pytest.mark.spec("TEST-UIOVERLAY-012")
def test_tooltip_lifecycle_hover_focus_escape_and_positioning(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    holder: dict[str, Any] = {}
    sig: Signal[bool] = Signal(False)
    changes: list[bool] = []

    def on_open_change(value: bool) -> None:
        changes.append(bool(value))
        sig.value = bool(value)

    @define_component(custom_element_name="acc-uioverlay012")
    def Page(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        holder["dom"] = inject(DOM_PORT_KEY)
        return ui_headless.Tooltip(
            {
                "content": "Helpful hint",
                "open": sig,
                "on_open_change": on_open_change,
                "placement": "bottom",
                "align": "start",
            },
            slots={"default": lambda: "Hover me"},
        )

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        trigger = _first_by_class_token(body, "webcompy-headless-tooltip-trigger")
        assert trigger is not None
        assert _by_role(body, "tooltip") == []
        assert trigger.getAttribute("aria-describedby") is None

        _dispatch(trigger, "mouseenter")
        _dispatch(trigger, "mouseover")
        _flush(holder, result)
        assert sig.value is True
        tooltips = _by_role(body, "tooltip")
        assert len(tooltips) == 1
        tooltip = tooltips[0]
        assert tooltip.getAttribute("data-state") == "open"
        assert tooltip.getAttribute("data-placement") == "bottom"
        assert tooltip.getAttribute("data-align") == "start"
        assert "Helpful hint" in (tooltip.textContent or "")
        trigger = _first_by_class_token(body, "webcompy-headless-tooltip-trigger")
        assert trigger is not None
        assert trigger.getAttribute("aria-describedby") == tooltip.getAttribute("id")
        root = _first_by_class_token(body, "webcompy-headless-tooltip")
        assert root is not None
        assert root.getAttribute("data-state") == "open"

        _dispatch(trigger, "mouseleave")
        _dispatch(trigger, "mouseout")
        _flush(holder, result)
        assert sig.value is False
        assert _by_role(body, "tooltip") == []
        trigger = _first_by_class_token(body, "webcompy-headless-tooltip-trigger")
        assert trigger is not None
        assert trigger.getAttribute("aria-describedby") is None

        _dispatch(trigger, "focus")
        _dispatch(trigger, "focusin")
        _flush(holder, result)
        assert sig.value is True
        assert len(_by_role(body, "tooltip")) == 1

        holder["dom"].dispatch_document_event("keydown", {"key": "Escape"})
        _flush(holder, result)
        assert sig.value is False
        assert _by_role(body, "tooltip") == []
        trigger = _first_by_class_token(body, "webcompy-headless-tooltip-trigger")
        assert trigger is not None
        assert trigger.getAttribute("aria-describedby") is None

        snapshot = list(changes)
        holder["dom"].dispatch_document_event("keydown", {"key": "Escape"})
        _flush(holder, result)
        assert changes == snapshot
        assert sig.value is False

        trigger = _first_by_class_token(body, "webcompy-headless-tooltip-trigger")
        assert trigger is not None
        _dispatch(trigger, "focus")
        _flush(holder, result)
        assert sig.value is True
        trigger = _first_by_class_token(body, "webcompy-headless-tooltip-trigger")
        assert trigger is not None
        _dispatch(trigger, "blur")
        _dispatch(trigger, "focusout")
        _flush(holder, result)
        assert sig.value is False
        assert _by_role(body, "tooltip") == []

    none_holder: dict[str, Any] = {}
    none_sig: Signal[bool] = Signal(False)

    @define_component(custom_element_name="acc-uioverlay012-none")
    def NonePage(_context: ComponentContext[None]) -> Any:
        none_holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        none_holder["dom"] = inject(DOM_PORT_KEY)
        return ui_headless.Tooltip(
            {"content": "Hint", "open": none_sig, "placement": "top", "align": "end", "positioning": "none"},
            slots={"default": lambda: "Hover me"},
        )

    with TestRenderer.render(NonePage) as result:
        body = result.body_node
        assert body is not None
        trigger = _first_by_class_token(body, "webcompy-headless-tooltip-trigger")
        assert trigger is not None
        _stub_anchor(none_holder, trigger)
        none_sig.value = True
        _flush(none_holder, result)
        tooltips = _by_role(body, "tooltip")
        assert len(tooltips) == 1
        assert tooltips[0].getAttribute("data-placement") == "top"
        assert tooltips[0].getAttribute("data-align") == "end"
        assert tooltips[0].getAttribute("style") is None

    @define_component(custom_element_name="acc-uioverlay012-anchor")
    def AnchorPage(_context: ComponentContext[None]) -> Any:
        return ui_headless.Tooltip(
            {"content": "Hint", "open": True, "placement": "bottom", "align": "start"},
            slots={"default": lambda: "Hover me"},
        )

    with TestRenderer.render(AnchorPage) as result:
        body = result.body_node
        assert body is not None
        tooltips = _by_role(body, "tooltip")
        assert len(tooltips) == 1
        assert tooltips[0].getAttribute("style") is None

    @define_component(custom_element_name="acc-uioverlay012-ssr")
    def SsrPage(_context: ComponentContext[None]) -> Any:
        return ui.Tooltip({"content": "Hint", "open": True}, slots={"default": lambda: "Hover me"})

    ssr_html = _render_ssr(SsrPage)
    assert "Helpful hint" not in ssr_html
    assert "style=" not in _tag_with_role(ssr_html, "tooltip")


@pytest.mark.spec("TEST-UIOVERLAY-013")
def test_popover_lifecycle_toggle_outside_escape_and_positioning(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

    class SpyEvent(VirtualDOMEvent):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self.propagation_stopped = False

        def stopPropagation(self) -> None:
            super().stopPropagation()
            self.propagation_stopped = True

    holder: dict[str, Any] = {}
    sig: Signal[bool] = Signal(False)
    changes: list[bool] = []
    closes: list[str] = []

    def on_open_change(value: bool) -> None:
        changes.append(bool(value))
        sig.value = bool(value)

    def on_close() -> None:
        closes.append("close")
        sig.value = False

    @define_component(custom_element_name="acc-uioverlay013")
    def Page(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        holder["dom"] = inject(DOM_PORT_KEY)
        return ui_headless.Popover(
            {
                "open": sig,
                "on_close": on_close,
                "on_open_change": on_open_change,
                "aria_label": "Details",
                "placement": "bottom",
                "align": "start",
            },
            slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
        )

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        trigger = _first_by_class_token(body, "webcompy-headless-popover-trigger")
        assert trigger is not None
        assert trigger.getAttribute("aria-haspopup") == "dialog"
        assert trigger.getAttribute("aria-expanded") == "false"
        assert trigger.getAttribute("aria-controls") is None
        assert _by_role(body, "dialog") == []

        bubbled: list[str] = []
        root_node = trigger.parentNode
        assert root_node is not None
        root_node.addEventListener("click", lambda _ev: bubbled.append("root"))

        event = SpyEvent("click", bubbles=True, cancelable=True)
        trigger.dispatchEvent(event)
        _flush(holder, result)
        assert sig.value is True
        assert event.propagation_stopped is True
        assert bubbled == []
        assert changes == [True]
        panels = _by_role(body, "dialog")
        assert len(panels) == 1
        panel = panels[0]
        assert panel.getAttribute("data-state") == "open"
        assert panel.getAttribute("data-placement") == "bottom"
        assert panel.getAttribute("data-align") == "start"
        assert panel.getAttribute("aria-label") == "Details"
        assert "Panel body" in (panel.textContent or "")
        trigger = _first_by_class_token(body, "webcompy-headless-popover-trigger")
        assert trigger is not None
        assert trigger.getAttribute("aria-expanded") == "true"
        assert trigger.getAttribute("aria-controls") == panel.getAttribute("id")

        trigger = _first_by_class_token(body, "webcompy-headless-popover-trigger")
        assert trigger is not None
        event2 = SpyEvent("click", bubbles=True, cancelable=True)
        trigger.dispatchEvent(event2)
        _flush(holder, result)
        assert sig.value is False
        assert event2.propagation_stopped is True
        assert bubbled == []
        assert closes == ["close"]
        assert _by_role(body, "dialog") == []
        trigger = _first_by_class_token(body, "webcompy-headless-popover-trigger")
        assert trigger is not None
        assert trigger.getAttribute("aria-controls") is None

        sig.value = True
        _flush(holder, result)
        assert len(_by_role(body, "dialog")) == 1
        trigger = _first_by_class_token(body, "webcompy-headless-popover-trigger")
        assert trigger is not None
        holder["dom"].dispatch_document_event("click", {"target": trigger})
        _flush(holder, result)
        assert sig.value is True
        assert len(_by_role(body, "dialog")) == 1

        outsider = FakeDOMNode("div")
        outsider.setAttribute("id", "outside-popover-acc")
        holder["dom"].dispatch_document_event("click", {"target": outsider})
        _flush(holder, result)
        assert sig.value is False
        assert _by_role(body, "dialog") == []
        trigger = _first_by_class_token(body, "webcompy-headless-popover-trigger")
        assert trigger is not None
        assert trigger.getAttribute("aria-expanded") == "false"
        assert trigger.getAttribute("aria-controls") is None

        sig.value = True
        _flush(holder, result)
        assert len(_by_role(body, "dialog")) == 1
        holder["dom"].dispatch_document_event("keydown", {"key": "Escape"})
        _flush(holder, result)
        assert sig.value is False
        assert _by_role(body, "dialog") == []

        snapshot = (list(closes), list(changes))
        holder["dom"].dispatch_document_event("keydown", {"key": "Escape"})
        holder["dom"].dispatch_document_event("click", {"target": outsider})
        _flush(holder, result)
        assert (closes, changes) == snapshot

    none_holder: dict[str, Any] = {}
    none_sig: Signal[bool] = Signal(False)

    @define_component(custom_element_name="acc-uioverlay013-none")
    def NonePage(_context: ComponentContext[None]) -> Any:
        none_holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        none_holder["dom"] = inject(DOM_PORT_KEY)
        return ui_headless.Popover(
            {"open": none_sig, "placement": "top", "align": "end", "positioning": "none", "aria_label": "Panel"},
            slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
        )

    with TestRenderer.render(NonePage) as result:
        body = result.body_node
        assert body is not None
        trigger = _first_by_class_token(body, "webcompy-headless-popover-trigger")
        assert trigger is not None
        _stub_anchor(none_holder, trigger)
        none_sig.value = True
        _flush(none_holder, result)
        panels = _by_role(body, "dialog")
        assert len(panels) == 1
        assert panels[0].getAttribute("data-placement") == "top"
        assert panels[0].getAttribute("data-align") == "end"
        assert panels[0].getAttribute("style") is None

    @define_component(custom_element_name="acc-uioverlay013-ssr")
    def SsrPage(_context: ComponentContext[None]) -> Any:
        return ui.Popover(
            {"open": True, "aria_label": "Panel"},
            slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
        )

    ssr_html = _render_ssr(SsrPage)
    assert "Panel body" in ssr_html
    assert "style=" not in _tag_with_role(ssr_html, "dialog")


@pytest.mark.spec("TEST-UIOVERLAY-014")
def test_tooltip_popover_cls_legacy_and_namespace_parity(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    for name in ("Tooltip", "Popover"):
        assert getattr(ui, name) is getattr(ui_components, name), name
        assert getattr(ui, name) is not getattr(ui_headless, name), name
        assert getattr(ui, name + "Props") is getattr(ui_components, name + "Props"), name
        assert getattr(ui, name + "Props") is not getattr(ui_headless, name + "Props"), name
        for module in (ui, ui_components, ui_headless):
            assert name in module.__all__, name
            assert name + "Props" in module.__all__, name
    assert ui_headless.Tooltip.custom_element_name == "headless-tooltip"
    assert ui_components.Tooltip.custom_element_name == "webcompy-tooltip"
    assert ui.Tooltip.custom_element_name == "webcompy-tooltip"
    assert ui_headless.Popover.custom_element_name == "headless-popover"
    assert ui_components.Popover.custom_element_name == "webcompy-popover"
    assert ui.Popover.custom_element_name == "webcompy-popover"

    @define_component(custom_element_name="acc-uioverlay014-tooltip-headless")
    def TooltipHeadless(_context: ComponentContext[None]) -> Any:
        return ui_headless.Tooltip(
            {
                "content": "Hint",
                "open": True,
                "cls": "user-tooltip-root",
                "cls_trigger": "user-tooltip-trigger",
                "cls_content": "user-tooltip-content",
            },
            slots={"default": lambda: "Hover me"},
        )

    with TestRenderer.render(TooltipHeadless) as result:
        body = result.body_node
        assert body is not None
        root = _first_by_class_token(body, "webcompy-headless-tooltip")
        trigger = _first_by_class_token(body, "webcompy-headless-tooltip-trigger")
        content = _first_by_class_token(body, "webcompy-headless-tooltip-content")
        assert root is not None and trigger is not None and content is not None
        for node, base, user in (
            (root, "webcompy-headless-tooltip", "user-tooltip-root"),
            (trigger, "webcompy-headless-tooltip-trigger", "user-tooltip-trigger"),
            (content, "webcompy-headless-tooltip-content", "user-tooltip-content"),
        ):
            classes = (node.getAttribute("class") or "").split()
            assert classes.index(base) < classes.index(user)

    @define_component(custom_element_name="acc-uioverlay014-tooltip-themed")
    def TooltipThemed(_context: ComponentContext[None]) -> Any:
        return ui.Tooltip(
            {
                "content": "Hint",
                "open": True,
                "cls": "user-tooltip-root",
                "cls_trigger": "user-tooltip-trigger",
                "cls_content": "user-tooltip-content",
            },
            slots={"default": lambda: "Hover me"},
        )

    with TestRenderer.render(TooltipThemed) as result:
        body = result.body_node
        assert body is not None
        root = _first_by_class_token(body, "webcompy-headless-tooltip")
        trigger = _first_by_class_token(body, "webcompy-headless-tooltip-trigger")
        content = _first_by_class_token(body, "webcompy-headless-tooltip-content")
        assert root is not None and trigger is not None and content is not None
        for node, headless_base, themed_base, user in (
            (root, "webcompy-headless-tooltip", "webcompy-tooltip", "user-tooltip-root"),
            (trigger, "webcompy-headless-tooltip-trigger", "webcompy-tooltip-trigger", "user-tooltip-trigger"),
            (content, "webcompy-headless-tooltip-content", "webcompy-tooltip-content", "user-tooltip-content"),
        ):
            classes = (node.getAttribute("class") or "").split()
            assert classes.index(headless_base) < classes.index(themed_base) < classes.index(user)

    @define_component(custom_element_name="acc-uioverlay014-popover-headless")
    def PopoverHeadless(_context: ComponentContext[None]) -> Any:
        return ui_headless.Popover(
            {
                "open": True,
                "aria_label": "Panel",
                "cls": "user-popover-root",
                "cls_trigger": "user-popover-trigger",
                "cls_panel": "user-popover-panel",
            },
            slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
        )

    with TestRenderer.render(PopoverHeadless) as result:
        body = result.body_node
        assert body is not None
        root = _first_by_class_token(body, "webcompy-headless-popover")
        trigger = _first_by_class_token(body, "webcompy-headless-popover-trigger")
        panel = _first_by_class_token(body, "webcompy-headless-popover-panel")
        assert root is not None and trigger is not None and panel is not None
        for node, base, user in (
            (root, "webcompy-headless-popover", "user-popover-root"),
            (trigger, "webcompy-headless-popover-trigger", "user-popover-trigger"),
            (panel, "webcompy-headless-popover-panel", "user-popover-panel"),
        ):
            classes = (node.getAttribute("class") or "").split()
            assert classes.index(base) < classes.index(user)

    @define_component(custom_element_name="acc-uioverlay014-popover-themed")
    def PopoverThemed(_context: ComponentContext[None]) -> Any:
        return ui.Popover(
            {
                "open": True,
                "aria_label": "Panel",
                "cls": "user-popover-root",
                "cls_trigger": "user-popover-trigger",
                "cls_panel": "user-popover-panel",
            },
            slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
        )

    with TestRenderer.render(PopoverThemed) as result:
        body = result.body_node
        assert body is not None
        root = _first_by_class_token(body, "webcompy-headless-popover")
        trigger = _first_by_class_token(body, "webcompy-headless-popover-trigger")
        panel = _first_by_class_token(body, "webcompy-headless-popover-panel")
        assert root is not None and trigger is not None and panel is not None
        for node, headless_base, themed_base, user in (
            (root, "webcompy-headless-popover", "webcompy-popover", "user-popover-root"),
            (trigger, "webcompy-headless-popover-trigger", "webcompy-popover-trigger", "user-popover-trigger"),
            (panel, "webcompy-headless-popover-panel", "webcompy-popover-panel", "user-popover-panel"),
        ):
            classes = (node.getAttribute("class") or "").split()
            assert classes.index(headless_base) < classes.index(themed_base) < classes.index(user)

    overlay_slots = {"trigger": lambda: "x", "default": lambda: "x"}
    for component in (ui_headless.Tooltip, ui.Tooltip):
        _assert_legacy_rejected(component, {"content": "Hint"}, overlay_slots)
    for component in (ui_headless.Popover, ui.Popover):
        _assert_legacy_rejected(component, {}, overlay_slots)


@pytest.mark.spec("TEST-UIDATA-001")
def test_splitpane_keyboard_pointer_and_clamping() -> None:
    def separator(body: Any) -> Any:
        nodes = _by_role(body, "separator")
        assert nodes, "expected a role='separator' handle"
        return nodes[0]

    def aria_value(handle: Any, name: str) -> float:
        raw = handle.getAttribute(name)
        assert raw is not None, f"expected {name} attribute on separator handle"
        return float(raw)

    changes: list[float] = []
    horizontal_props = {
        "orientation": "horizontal",
        "ratio": 0.5,
        "min_ratio": 0.2,
        "max_ratio": 0.8,
        "step": 0.05,
        "on_change": changes.append,
    }
    horizontal_slots = {"first": lambda: "Left pane", "second": lambda: "Right pane"}
    with TestRenderer.render(_page_for(ui_headless.SplitPane, horizontal_props, horizontal_slots)) as result:
        body = result.body_node
        assert body is not None
        handle = separator(body)
        assert handle.getAttribute("tabindex") == "0"
        assert handle.getAttribute("aria-orientation") == "vertical"
        assert any(
            n.getAttribute("data-orientation") == "horizontal"
            for n in _find_all(body, lambda n: True)
            if n.getAttribute("data-orientation") is not None
        )
        assert aria_value(handle, "aria-valuemin") == pytest.approx(20)
        assert aria_value(handle, "aria-valuemax") == pytest.approx(80)
        assert aria_value(handle, "aria-valuenow") == pytest.approx(50)
        assert "Left pane" in result.to_html()
        assert "Right pane" in result.to_html()

        _dispatch(handle, "keydown", key="ArrowRight")
        assert aria_value(handle, "aria-valuenow") == pytest.approx(55)
        assert changes and changes[-1] == pytest.approx(0.55)
        _dispatch(handle, "keydown", key="ArrowLeft")
        assert aria_value(handle, "aria-valuenow") == pytest.approx(50)
        assert changes[-1] == pytest.approx(0.5)
        _dispatch(handle, "keydown", key="ArrowDown")
        assert aria_value(handle, "aria-valuenow") == pytest.approx(50)
        _dispatch(handle, "keydown", key="End")
        assert aria_value(handle, "aria-valuenow") == pytest.approx(80)
        _dispatch(handle, "keydown", key="ArrowRight")
        assert aria_value(handle, "aria-valuenow") == pytest.approx(80)
        _dispatch(handle, "keydown", key="Home")
        assert aria_value(handle, "aria-valuenow") == pytest.approx(20)
        _dispatch(handle, "keydown", key="ArrowLeft")
        assert aria_value(handle, "aria-valuenow") == pytest.approx(20)

    vertical_changes: list[float] = []
    vertical_props = {
        "orientation": "vertical",
        "ratio": 0.5,
        "min_ratio": 0.1,
        "max_ratio": 0.9,
        "step": 0.1,
        "on_change": vertical_changes.append,
    }
    with TestRenderer.render(_page_for(ui.SplitPane, vertical_props)) as result:
        body = result.body_node
        assert body is not None
        handle = separator(body)
        assert handle.getAttribute("aria-orientation") == "horizontal"
        assert any(
            n.getAttribute("data-orientation") == "vertical"
            for n in _find_all(body, lambda n: True)
            if n.getAttribute("data-orientation") is not None
        )
        assert aria_value(handle, "aria-valuemin") == pytest.approx(10)
        assert aria_value(handle, "aria-valuemax") == pytest.approx(90)
        assert aria_value(handle, "aria-valuenow") == pytest.approx(50)
        _dispatch(handle, "keydown", key="ArrowDown")
        assert aria_value(handle, "aria-valuenow") == pytest.approx(60)
        assert vertical_changes[-1] == pytest.approx(0.6)
        _dispatch(handle, "keydown", key="ArrowUp")
        assert aria_value(handle, "aria-valuenow") == pytest.approx(50)
        _dispatch(handle, "keydown", key="ArrowRight")
        assert aria_value(handle, "aria-valuenow") == pytest.approx(50)
        _dispatch(handle, "keydown", key="End")
        assert aria_value(handle, "aria-valuenow") == pytest.approx(90)
        _dispatch(handle, "keydown", key="Home")
        assert aria_value(handle, "aria-valuenow") == pytest.approx(10)

    clamped_props = {"ratio": 0.95, "min_ratio": 0.2, "max_ratio": 0.8}
    with TestRenderer.render(_page_for(ui_headless.SplitPane, clamped_props)) as result:
        body = result.body_node
        assert body is not None
        assert aria_value(separator(body), "aria-valuenow") == pytest.approx(80)

    drag_changes: list[float] = []
    drag_props = {
        "orientation": "horizontal",
        "ratio": 0.5,
        "min_ratio": 0.2,
        "max_ratio": 0.8,
        "step": 0.05,
        "on_change": drag_changes.append,
    }
    with TestRenderer.render(_page_for(ui_headless.SplitPane, drag_props, horizontal_slots)) as result:
        body = result.body_node
        assert body is not None
        _stub_rects(body)
        handle = separator(body)
        _dispatch(handle, "pointerdown", clientX=50, clientY=0, pointerId=1)
        _dispatch(handle, "pointermove", clientX=65, clientY=0, pointerId=1)
        assert aria_value(handle, "aria-valuenow") == pytest.approx(65)
        assert drag_changes and drag_changes[-1] == pytest.approx(0.65)
        _dispatch(handle, "pointermove", clientX=500, clientY=0, pointerId=1)
        assert aria_value(handle, "aria-valuenow") == pytest.approx(80)
        _dispatch(handle, "pointerup", clientX=500, clientY=0, pointerId=1)
        change_count = len(drag_changes)
        _dispatch(handle, "pointermove", clientX=0, clientY=0, pointerId=1)
        assert aria_value(handle, "aria-valuenow") == pytest.approx(80)
        assert len(drag_changes) == change_count


@pytest.mark.spec("TEST-UIDATA-002")
def test_datatable_row_normalization_and_queryresult_states() -> None:
    @dataclass
    class PersonRow:
        id: int
        name: str

    class DictRow:
        def __init__(self, row_id: int, name: str) -> None:
            self.row_id = row_id
            self.row_name = name

        def to_dict(self) -> dict[str, Any]:
            return {"id": self.row_id, "name": self.row_name}

    mapping_props = {
        "data": [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}],
        "columns": [ui.ColumnConfig(key="id"), ui.ColumnConfig(key="name", label="Name")],
    }
    with TestRenderer.render(_page_for(ui_headless.DataTable, mapping_props)) as result:
        body = result.body_node
        assert body is not None
        assert _row_cell_texts(body) == [["1", "Alice"], ["2", "Bob"]]

    inferred_props = {"data": [{"id": 1, "name": "Alice"}, {"id": 2, "city": "Paris", "name": "Bob"}]}
    with TestRenderer.render(_page_for(ui.DataTable, inferred_props)) as result:
        body = result.body_node
        assert body is not None
        headers = [(h.textContent or "").strip() for h in _by_tag(body, "th")]
        assert headers == ["id", "name", "city"]
        assert _row_cell_texts(body) == [["1", "Alice", ""], ["2", "Bob", "Paris"]]

    dataclass_props = {
        "data": [PersonRow(id=1, name="Alice"), PersonRow(id=2, name="Bob")],
        "columns": [ui.ColumnConfig(key="id"), ui.ColumnConfig(key="name", label="Name")],
    }
    with TestRenderer.render(_page_for(ui_headless.DataTable, dataclass_props)) as result:
        body = result.body_node
        assert body is not None
        assert _row_cell_texts(body) == [["1", "Alice"], ["2", "Bob"]]

    dict_row_props = {"data": [DictRow(1, "Alice"), DictRow(2, "Bob")]}
    with TestRenderer.render(_page_for(ui_headless.DataTable, dict_row_props)) as result:
        body = result.body_node
        assert body is not None
        assert _row_cell_texts(body) == [["1", "Alice"], ["2", "Bob"]]

    holder: dict[str, Any] = {}
    loading_result, _loading_calls = _make_query_result(data=None, state=AsyncState.LOADING)
    loading_props = {"data": loading_result, "loading_message": "Loading data…"}
    with TestRenderer.render(_page_for(ui_headless.DataTable, loading_props, holder=holder)) as result:
        assert "Loading data…" in result.to_html()
        assert "Alice" not in result.to_html()

    fetching_result, _fetching_calls = _make_query_result(data=[{"id": 1, "name": "Alice"}], is_fetching=True)
    with TestRenderer.render(_page_for(ui_headless.DataTable, {"data": fetching_result})) as result:
        body = result.body_node
        assert body is not None
        assert "Alice" in result.to_html()
        assert "Updating" in result.to_html()
        root = _first_by_class_token(body, "webcompy-headless-data-table")
        assert root is not None
        assert root.getAttribute("aria-busy") == "true"
        assert root.getAttribute("data-fetching") == "true"

    stale_result, _stale_calls = _make_query_result(data=[{"id": 1, "name": "Alice"}], is_stale=True)
    with TestRenderer.render(_page_for(ui_headless.DataTable, {"data": stale_result})) as result:
        body = result.body_node
        assert body is not None
        assert "Alice" in result.to_html()
        assert "Stale data" in result.to_html()
        root = _first_by_class_token(body, "webcompy-headless-data-table")
        assert root is not None
        assert root.getAttribute("data-stale") == "true"

    error_result, error_calls = _make_query_result(data=None, error=RuntimeError("boom"), state=AsyncState.ERROR)
    error_holder: dict[str, Any] = {}
    with TestRenderer.render(_page_for(ui_headless.DataTable, {"data": error_result}, holder=error_holder)) as result:
        body = result.body_node
        assert body is not None
        assert "boom" in result.to_html()
        _click(_button_by_label(body, "Retry"))
        assert error_calls == []
        _drain(error_holder)
        assert error_calls == ["refetch"]

    none_result, _none_calls = _make_query_result(data=None, state=AsyncState.SUCCESS)
    none_props = {"data": none_result, "empty_message": "Nothing here"}
    with TestRenderer.render(_page_for(ui_headless.DataTable, none_props)) as result:
        assert "Nothing here" in result.to_html()

    empty_props = {"data": [], "empty_message": "No rows available"}
    with TestRenderer.render(_page_for(ui.DataTable, empty_props)) as result:
        assert "No rows available" in result.to_html()

    with pytest.raises(TypeError), TestRenderer.render(_page_for(ui_headless.DataTable, {"data": 123})):
        pass


@pytest.mark.spec("TEST-UIDATA-003")
def test_datatable_pipeline_sort_cycle_selection_reset_and_csv() -> None:
    rows = [
        {"id": 1, "name": "alpha", "score": 30},
        {"id": 2, "name": "alphabet", "score": 20},
        {"id": 3, "name": "alp", "score": 10},
        {"id": 4, "name": "beta", "score": 5},
    ]
    pipeline_columns = [
        ui.ColumnConfig(key="id"),
        ui.ColumnConfig(key="name", label="Name"),
        ui.ColumnConfig(key="score", label="Score"),
    ]
    pipeline_props = {
        "data": rows,
        "columns": pipeline_columns,
        "row_key": "id",
        "filter_query": "alp",
        "page_size": 2,
        "page": 1,
    }
    with TestRenderer.render(_page_for(ui_headless.DataTable, pipeline_props)) as result:
        body = result.body_node
        assert body is not None
        assert [row[1] for row in _row_cell_texts(body)] == ["alpha", "alphabet"]
        _click_header(body, "Score")
        assert [row[1] for row in _row_cell_texts(body)] == ["alp", "alphabet"]

    sort_rows = [{"id": 1, "name": "Charlie"}, {"id": 2, "name": "Alice"}, {"id": 3, "name": "Bob"}]
    sort_props = {
        "data": sort_rows,
        "columns": [ui.ColumnConfig(key="id"), ui.ColumnConfig(key="name", label="Name")],
        "row_key": "id",
    }
    with TestRenderer.render(_page_for(ui_headless.DataTable, sort_props)) as result:
        body = result.body_node
        assert body is not None
        assert _aria_sort(body, "Name") == "none"
        assert [row[1] for row in _row_cell_texts(body)] == ["Charlie", "Alice", "Bob"]
        assert _click_header(body, "Name").getAttribute("aria-sort") == "ascending"
        assert _aria_sort(body, "Name") == "ascending"
        assert [row[1] for row in _row_cell_texts(body)] == ["Alice", "Bob", "Charlie"]
        assert _click_header(body, "Name").getAttribute("aria-sort") == "descending"
        assert _aria_sort(body, "Name") == "descending"
        assert [row[1] for row in _row_cell_texts(body)] == ["Charlie", "Bob", "Alice"]
        assert _click_header(body, "Name").getAttribute("aria-sort") == "none"
        assert _aria_sort(body, "Name") == "none"
        assert [row[1] for row in _row_cell_texts(body)] == ["Charlie", "Alice", "Bob"]

    selection_calls: list[list[Any]] = []
    filter_props = {
        "data": [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}, {"id": 3, "name": "Charlie"}],
        "columns": [ui.ColumnConfig(key="id"), ui.ColumnConfig(key="name", label="Name")],
        "row_key": "id",
        "selectable": "multiple",
        "filterable": True,
        "on_selection_change": lambda keys: selection_calls.append(list(keys)),
    }
    with TestRenderer.render(_page_for(ui_headless.DataTable, filter_props)) as result:
        body = result.body_node
        assert body is not None
        _select_row(body, 0)
        assert _selected_row_texts(body)
        call_count = len(selection_calls)
        _type_filter(body, "bob")
        assert [row[1] for row in _row_cell_texts(body)] == ["Bob"]
        assert _selected_row_texts(body) == []
        assert len(selection_calls) > call_count
        assert selection_calls[-1] == []

    page_calls: list[list[Any]] = []
    page_props = {
        "data": [
            {"id": 1, "name": "Alice"},
            {"id": 2, "name": "Bob"},
            {"id": 3, "name": "Charlie"},
            {"id": 4, "name": "Dave"},
        ],
        "columns": [ui.ColumnConfig(key="id"), ui.ColumnConfig(key="name", label="Name")],
        "row_key": "id",
        "selectable": "multiple",
        "page_size": 2,
        "page": 1,
        "on_selection_change": lambda keys: page_calls.append(list(keys)),
    }
    with TestRenderer.render(_page_for(ui_headless.DataTable, page_props)) as result:
        body = result.body_node
        assert body is not None
        assert [row[1] for row in _row_cell_texts(body)] == ["Alice", "Bob"]
        _select_row(body, 0)
        assert _selected_row_texts(body)
        page_call_count = len(page_calls)
        _click(_button_by_label(body, "Next"))
        assert [row[1] for row in _row_cell_texts(body)] == ["Charlie", "Dave"]
        assert _selected_row_texts(body) == []
        assert len(page_calls) > page_call_count
        assert page_calls[-1] == []

    csv_rows = [{"id": 1, "name": "Alice, A.", "score": -42}, {"id": 2, "name": 'Bob "B"', "score": 7}]
    csv_props = {
        "data": csv_rows,
        "columns": [
            ui.ColumnConfig(key="id"),
            ui.ColumnConfig(key="name", label="Name"),
            ui.ColumnConfig(key="score", label="Score"),
        ],
        "row_key": "id",
        "exportable": True,
        "export_filename": "rows.csv",
    }
    with TestRenderer.render(_page_for(ui_headless.DataTable, csv_props)) as result:
        body = result.body_node
        assert body is not None
        assert result.download_port is not None
        assert result.download_port.downloads == []
        _click(_button_by_label(body, "Export"))
        downloads = result.download_port.downloads
        assert len(downloads) == 1
        record = downloads[0]
        assert record.filename == "rows.csv"
        assert record.mime_type == "text/csv;charset=utf-8"
        text = record.data.decode("utf-8")
        assert "\r\n" in text
        lines = text.split("\r\n")
        assert lines[0] == "id,name,score"
        assert lines[1] == '1,"Alice, A.",-42'
        assert lines[2] == '2,"Bob ""B""",7'
        assert "'-42" not in text

    server_port = ServerDownloadPort()
    assert server_port.noop is True
    parent_scope = DIScope()
    parent_scope.provide(DOWNLOAD_PORT_KEY, server_port)
    with TestRenderer.render(_page_for(ui_headless.DataTable, csv_props), parent_scope=parent_scope) as result:
        body = result.body_node
        assert body is not None
        _click(_button_by_label(body, "Export"))
        assert result.download_port is server_port


@pytest.mark.spec("TEST-UIDATA-004")
def test_pagination_bounds_clamping_current_and_ellipsis() -> None:
    def current_label(body: Any) -> str:
        nodes = [n for n in _find_all(body, lambda n: n.getAttribute("aria-current") == "page")]
        assert nodes, "expected an element with aria-current='page'"
        return (nodes[0].textContent or "").strip()

    def page_labels(body: Any) -> list[str]:
        return [(b.textContent or "").strip() for b in _buttons(body) if (b.textContent or "").strip().isdigit()]

    with TestRenderer.render(_page_for(ui_headless.Pagination, {"page": 1, "total_pages": 0})) as result:
        body = result.body_node
        assert body is not None
        assert _is_disabled(_button_by_label(body, "Previous"))
        assert _is_disabled(_button_by_label(body, "Next"))

    with TestRenderer.render(_page_for(ui.Pagination, {"page": 1, "total_pages": 1})) as result:
        body = result.body_node
        assert body is not None
        assert _is_disabled(_button_by_label(body, "Previous"))
        assert _is_disabled(_button_by_label(body, "Next"))
        assert current_label(body) == "1"

    with TestRenderer.render(_page_for(ui_headless.Pagination, {"page": 1, "total_pages": 10})) as result:
        body = result.body_node
        assert body is not None
        assert _is_disabled(_button_by_label(body, "Previous"))
        assert not _is_disabled(_button_by_label(body, "Next"))
        assert current_label(body) == "1"

    with TestRenderer.render(_page_for(ui_headless.Pagination, {"page": 10, "total_pages": 10})) as result:
        body = result.body_node
        assert body is not None
        assert not _is_disabled(_button_by_label(body, "Previous"))
        assert _is_disabled(_button_by_label(body, "Next"))
        assert current_label(body) == "10"

    with TestRenderer.render(_page_for(ui_headless.Pagination, {"page": 99, "total_pages": 10})) as result:
        body = result.body_node
        assert body is not None
        assert current_label(body) == "10"
        assert _is_disabled(_button_by_label(body, "Next"))
        assert not _is_disabled(_button_by_label(body, "Previous"))

    with TestRenderer.render(_page_for(ui_headless.Pagination, {"page": 0, "total_pages": 10})) as result:
        body = result.body_node
        assert body is not None
        assert current_label(body) == "1"
        assert _is_disabled(_button_by_label(body, "Previous"))
        assert not _is_disabled(_button_by_label(body, "Next"))

    changes: list[int] = []
    nav_props = {"page": 1, "total_pages": 10, "on_page_change": changes.append}
    with TestRenderer.render(_page_for(ui_headless.Pagination, nav_props)) as result:
        body = result.body_node
        assert body is not None
        assert current_label(body) == "1"
        _click(_button_by_label(body, "Next"))
        assert current_label(body) == "2"
        assert changes == [2]
        _click(_button_by_label(body, "Previous"))
        assert current_label(body) == "1"
        assert changes == [2, 1]

    with TestRenderer.render(_page_for(ui_headless.Pagination, {"page": 5, "total_pages": 10})) as result:
        body = result.body_node
        assert body is not None
        assert "…" in result.to_html()
        assert current_label(body) == "5"
        labels = page_labels(body)
        assert "1" in labels
        assert "5" in labels
        assert "10" in labels
        assert len(labels) < 10


@pytest.mark.spec("TEST-UIDATA-005")
def test_stat_delta_trend_inverse_and_sparkline() -> None:
    def trends(body: Any) -> list[str]:
        return [
            n.getAttribute("data-trend")
            for n in _find_all(body, lambda n: True)
            if n.getAttribute("data-trend") is not None
        ]

    def sparkline_points(body: Any) -> list[tuple[float, float]]:
        polylines = _by_tag(body, "polyline")
        assert polylines, "expected a polyline"
        raw = polylines[0].getAttribute("points") or ""
        points: list[tuple[float, float]] = []
        for chunk in raw.strip().split():
            coords = chunk.split(",")
            if len(coords) == 2:
                points.append((float(coords[0]), float(coords[1])))
        return points

    cases = [
        (8.5, False, "positive"),
        (-8.5, False, "negative"),
        (0, False, "neutral"),
        (0, True, "neutral"),
        (-8.5, True, "positive"),
        (8.5, True, "negative"),
    ]
    for delta, inverse, expected in cases:
        props = {"label": "Revenue", "value": 120, "delta": delta, "inverse": inverse}
        with TestRenderer.render(_page_for(ui_headless.Stat, props)) as result:
            body = result.body_node
            assert body is not None
            assert trends(body) == [expected]
            assert "Revenue" in result.to_html()
            assert "120" in result.to_html()

    with TestRenderer.render(_page_for(ui.Stat, {"label": "Users", "value": 42})) as result:
        body = result.body_node
        assert body is not None
        assert trends(body) == []

    sparkline_props = {"label": "Revenue", "value": 42, "delta": -8.5, "inverse": True, "sparkline": [60, 50, 42]}
    with TestRenderer.render(_page_for(ui_headless.Stat, sparkline_props)) as result:
        body = result.body_node
        assert body is not None
        assert trends(body) == ["positive"]
        assert _by_tag(body, "svg")
        points = sparkline_points(body)
        assert len(points) == 3
        for x_coord, y_coord in points:
            assert math.isfinite(x_coord)
            assert math.isfinite(y_coord)
            assert 0 <= x_coord <= 100
            assert 0 <= y_coord <= 100
        assert points[0][0] < points[1][0] < points[2][0]

    constant_props = {"label": "Revenue", "value": 5, "delta": 0, "sparkline": [5, 5]}
    with TestRenderer.render(_page_for(ui.Stat, constant_props)) as result:
        body = result.body_node
        assert body is not None
        assert trends(body) == ["neutral"]
        points = sparkline_points(body)
        assert len(points) == 2
        for _x_coord, y_coord in points:
            assert math.isfinite(y_coord)
            assert y_coord == pytest.approx(50)

    empty_props = {"label": "Revenue", "value": 0, "sparkline": []}
    with TestRenderer.render(_page_for(ui_headless.Stat, empty_props)) as result:
        body = result.body_node
        assert body is not None
        assert _by_tag(body, "svg") == []

    sparkline_sig: Signal[Any] = Signal([60, 50, 42])
    signal_props = {"label": "Revenue", "value": 42, "sparkline": sparkline_sig}
    with TestRenderer.render(_page_for(ui_headless.Stat, signal_props)) as result:
        body = result.body_node
        assert body is not None
        assert _by_tag(body, "svg")
        sparkline_sig.value = []
        assert _by_tag(body, "svg") == []
        sparkline_sig.value = [10, 20]
        assert _by_tag(body, "svg")


@pytest.mark.spec("TEST-UIDATA-006")
def test_keyvalue_definition_list_and_clipboard_copy() -> None:
    sequence_props = {"items": [("Model", "v2"), ("Seed", 42)]}
    with TestRenderer.render(_page_for(ui.KeyValue, sequence_props)) as result:
        body = result.body_node
        assert body is not None
        assert _by_tag(body, "dl")
        assert [(n.textContent or "").strip() for n in _by_tag(body, "dt")] == ["Model", "Seed"]
        assert [(n.textContent or "").strip() for n in _by_tag(body, "dd")] == ["v2", "42"]
        assert _buttons(body) == []

    mapping_props = {"items": {"Model": "v2", "Seed": 42}}
    with TestRenderer.render(_page_for(ui_headless.KeyValue, mapping_props)) as result:
        body = result.body_node
        assert body is not None
        assert [(n.textContent or "").strip() for n in _by_tag(body, "dt")] == ["Model", "Seed"]
        assert [(n.textContent or "").strip() for n in _by_tag(body, "dd")] == ["v2", "42"]

    fake = FakeClipboardPort()
    parent_scope = DIScope()
    parent_scope.provide(CLIPBOARD_PORT_KEY, fake)
    holder: dict[str, Any] = {}
    copy_props = {"items": [("Model", "v2"), ("Seed", 42)], "copyable": True}
    with TestRenderer.render(
        _page_for(ui_headless.KeyValue, copy_props, holder=holder), parent_scope=parent_scope
    ) as result:
        body = result.body_node
        assert body is not None
        buttons = _buttons(body)
        assert len(buttons) == 2
        _click(buttons[1])
        assert fake.written == []
        _drain(holder)
        assert fake.written == ["42"]
        _click(buttons[0])
        _drain(holder)
        assert fake.written == ["42", "v2"]

    failing = FakeClipboardPort(fail_with=RuntimeError("boom"))
    fail_scope = DIScope()
    fail_scope.provide(CLIPBOARD_PORT_KEY, failing)
    fail_holder: dict[str, Any] = {}
    with TestRenderer.render(_page_for(ui.KeyValue, copy_props, holder=fail_holder), parent_scope=fail_scope) as result:
        body = result.body_node
        assert body is not None
        buttons = _buttons(body)
        assert len(buttons) == 2
        _click(buttons[1])
        _drain(fail_holder)
        assert failing.written == []
        _drain(fail_holder)
        assert failing.written == []


@pytest.mark.spec("TEST-UIDATA-007")
def test_emptystate_slots_and_chip_remove() -> None:
    slots = {
        "icon": lambda: "ICON-MARKER",
        "title": lambda: "SLOT-TITLE",
        "description": lambda: "SLOT-DESCRIPTION",
        "action": lambda: "SLOT-ACTION",
    }
    with TestRenderer.render(_page_for(ui_headless.EmptyState, {}, slots)) as result:
        html_text = result.to_html()
        assert "ICON-MARKER" in html_text
        assert "SLOT-TITLE" in html_text
        assert "SLOT-DESCRIPTION" in html_text
        assert "SLOT-ACTION" in html_text

    fallback_props = {"title": "No data yet", "description": "Nothing here to show"}
    with TestRenderer.render(_page_for(ui.EmptyState, fallback_props)) as result:
        html_text = result.to_html()
        assert "No data yet" in html_text
        assert "Nothing here to show" in html_text

    with TestRenderer.render(
        _page_for(ui_headless.EmptyState, fallback_props, {"title": lambda: "Slot title"})
    ) as result:
        html_text = result.to_html()
        assert "Slot title" in html_text
        assert "No data yet" not in html_text
        assert "Nothing here to show" in html_text

    calls: list[str] = []
    chip_props = {"label": "tag-a", "removable": True, "on_remove": lambda: calls.append("removed")}
    with TestRenderer.render(_page_for(ui_headless.Chip, chip_props)) as result:
        body = result.body_node
        assert body is not None
        assert "tag-a" in result.to_html()
        buttons = _buttons(body)
        assert len(buttons) == 1
        _click(buttons[0])
        assert calls == ["removed"]

    themed_calls: list[str] = []
    themed_chip_props = {"label": "tag-a", "on_remove": lambda: themed_calls.append("removed")}
    with TestRenderer.render(_page_for(ui.Chip, themed_chip_props)) as result:
        body = result.body_node
        assert body is not None
        buttons = _buttons(body)
        assert len(buttons) == 1
        _click(buttons[0])
        assert themed_calls == ["removed"]

    disabled_calls: list[str] = []
    disabled_props = {
        "label": "tag-a",
        "removable": True,
        "disabled": True,
        "on_remove": lambda: disabled_calls.append("removed"),
    }
    with TestRenderer.render(_page_for(ui_headless.Chip, disabled_props)) as result:
        body = result.body_node
        assert body is not None
        buttons = _buttons(body)
        assert len(buttons) == 1
        assert _is_disabled(buttons[0]) or buttons[0].getAttribute("aria-disabled") == "true"
        _click(buttons[0])
        assert disabled_calls == []


@pytest.mark.spec("TEST-UIDATA-008")
def test_workbench_data_components_cls_legacy_and_parity() -> None:
    for name, kebab_name in _WORKBENCH_KEBAB.items():
        assert getattr(ui, name) is getattr(ui_components, name), name
        assert getattr(ui, name) is not getattr(ui_headless, name), name
        assert getattr(ui_headless, name).custom_element_name == f"headless-{kebab_name}", name
        assert getattr(ui_components, name).custom_element_name == f"webcompy-{kebab_name}", name
        assert getattr(ui, name).custom_element_name == f"webcompy-{kebab_name}", name
        for module in (ui, ui_components, ui_headless):
            assert name in module.__all__, name
            assert name + "Props" in module.__all__, name
    assert ui.ColumnConfig is ui_components.ColumnConfig
    assert ui.ColumnConfig is ui_headless.ColumnConfig
    assert "ColumnConfig" in ui.__all__
    assert "ColumnConfig" in ui_components.__all__
    assert "ColumnConfig" in ui_headless.__all__

    minimal: dict[str, tuple[dict[str, Any], dict[str, Any] | None]] = {
        "SplitPane": ({"ratio": 0.5}, {"first": lambda: "Left", "second": lambda: "Right"}),
        "DataTable": ({"data": [{"id": 1, "name": "Alice"}]}, None),
        "Pagination": ({"page": 1, "total_pages": 3}, None),
        "Stat": ({"label": "Revenue", "value": 42}, None),
        "KeyValue": ({"items": [("Model", "v2")]}, None),
        "EmptyState": ({"title": "No data"}, None),
        "Chip": ({"label": "tag-a"}, None),
    }
    for name in _WORKBENCH_NAMES:
        props, slots = minimal[name]
        for module in (ui_headless, ui_components):
            _assert_legacy_rejected(getattr(module, name), props, slots)

    def assert_after(html_text: str, base: str, user: str) -> None:
        assert base in html_text, base
        assert user in html_text, user
        assert html_text.index(base) < html_text.index(user), (base, user)

    cases: list[tuple[str, dict[str, Any], dict[str, Any] | None, dict[str, str]]] = [
        (
            "SplitPane",
            {"ratio": 0.5},
            {"first": lambda: "Left", "second": lambda: "Right"},
            {"first": "cls_first", "second": "cls_second", "handle": "cls_handle"},
        ),
        (
            "Stat",
            {"label": "Revenue", "value": 42, "delta": 1, "sparkline": [1, 2]},
            None,
            {"label": "cls_label", "value": "cls_value", "delta": "cls_delta", "sparkline": "cls_sparkline"},
        ),
        (
            "KeyValue",
            {"items": [("Model", "v2")], "copyable": True},
            None,
            {"item": "cls_item", "key": "cls_key", "value": "cls_value", "copy": "cls_copy"},
        ),
        (
            "EmptyState",
            {"title": "No data", "description": "Nothing here"},
            {"icon": lambda: "ICON", "action": lambda: "ACT"},
            {"icon": "cls_icon", "title": "cls_title", "description": "cls_description", "action": "cls_action"},
        ),
        (
            "Chip",
            {"label": "tag-a", "removable": True, "on_remove": lambda: None},
            None,
            {"label": "cls_label", "remove": "cls_remove"},
        ),
        (
            "DataTable",
            {
                "data": [{"id": 1, "name": "Alice"}],
                "filterable": True,
                "exportable": True,
                "page_size": 10,
                "page": 1,
                "columns": [ui.ColumnConfig(key="id"), ui.ColumnConfig(key="name", label="Name")],
            },
            None,
            {
                "toolbar": "cls_toolbar",
                "table": "cls_table",
                "thead": "cls_thead",
                "tbody": "cls_tbody",
                "row": "cls_row",
                "cell": "cls_cell",
                "header": "cls_header",
                "footer": "cls_footer",
            },
        ),
        (
            "Pagination",
            {"page": 5, "total_pages": 10},
            None,
            {
                "list": "cls_list",
                "item": "cls_item",
                "button": "cls_button",
                "prev": "cls_prev",
                "next": "cls_next",
                "ellipsis": "cls_ellipsis",
            },
        ),
    ]
    for name, base_props, slots, parts in cases:
        kebab_name = _WORKBENCH_KEBAB[name]
        for module, prefix in (
            (ui_headless, f"webcompy-headless-{kebab_name}"),
            (ui, f"webcompy-{kebab_name}"),
        ):
            component = getattr(module, name)
            props = dict(base_props)
            props["cls"] = f"user-{name.lower()}-root"
            for suffix, cls_prop in parts.items():
                props[cls_prop] = f"user-{name.lower()}-{suffix}"
            with TestRenderer.render(_page_for(component, props, slots)) as result:
                html_text = result.to_html()
                assert_after(html_text, prefix, f"user-{name.lower()}-root")
                for suffix in parts:
                    assert_after(html_text, f"{prefix}-{suffix}", f"user-{name.lower()}-{suffix}")

    empty_props = {"data": [], "empty_message": "Empty!", "cls_empty": "user-dt-empty"}
    for component, prefix in (
        (ui_headless.DataTable, "webcompy-headless-data-table"),
        (ui.DataTable, "webcompy-data-table"),
    ):
        with TestRenderer.render(_page_for(component, empty_props)) as result:
            assert_after(result.to_html(), f"{prefix}-empty", "user-dt-empty")
