"""Unit tests for SplitPane, Stat, KeyValue, EmptyState, and Chip."""

from __future__ import annotations

import contextlib
import math
from types import SimpleNamespace
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.di._scope import DIScope
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, CLIPBOARD_PORT_KEY, DOM_PORT_KEY
from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing import FakeClipboardPort, TestRenderer, run_sync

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
        if current is None:
            continue
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for i in range(children.length - 1, -1, -1):
                stack.append(children[i])
    return found


def _find_all_tag(body: Any, tag: str) -> list[Any]:
    return _find_all(body, lambda n: getattr(n, "nodeName", "").upper() == tag.upper())


def _first_tag(body: Any, tag: str) -> Any:
    nodes = _find_all_tag(body, tag)
    assert nodes, f"expected a <{tag}> element"
    return nodes[0]


def _element(component: Any, props: dict[str, Any], slots: dict[str, Any] | None = None) -> Any:
    if slots is None:
        return lambda: component(cast("Any", dict(props)))
    return lambda: component(cast("Any", dict(props)), slots=dict(slots))


def _page(factory: Any) -> Any:
    @define_component(custom_element_name=_next_page_name("test-workbench-page"))
    def Page(ctx: ComponentContext[Any], _factory: Any = factory) -> Any:
        return _factory()

    return Page


def _render(factory: Any, parent_scope: Any = None) -> Any:
    page = _page(factory)
    if parent_scope is None:
        return TestRenderer.render(page)
    return TestRenderer.render(page, parent_scope=parent_scope)


def _render_raises(factory: Any, exc_type: Any, match: str, parent_scope: Any = None) -> None:
    with pytest.raises(exc_type, match=match), _render(factory, parent_scope=parent_scope):
        pass


def _dispatch(node: Any, event_type: str, **attrs: Any) -> None:
    event = VirtualDOMEvent(event_type, bubbles=True, cancelable=True)
    for name, value in attrs.items():
        setattr(event, name, value)
    node.dispatchEvent(event)


def _with_attr(body: Any, name: str) -> list[Any]:
    return _find_all(body, lambda n: n.getAttribute(name) is not None)


def _separator(body: Any) -> Any:
    nodes = [n for n in _find_all(body, lambda n: n.getAttribute("role") == "separator")]
    assert nodes, "expected a role='separator' handle"
    return nodes[0]


def _aria_value(handle: Any, name: str) -> float:
    raw = handle.getAttribute(name)
    assert raw is not None, f"expected {name} attribute on separator handle"
    return float(raw)


def _stub_rects(body: Any) -> None:
    rect = SimpleNamespace(width=100, height=100, left=0, top=0, right=100, bottom=100, x=0, y=0)
    for node in _find_all(body, lambda n: True):
        with contextlib.suppress(Exception):
            node.getBoundingClientRect = lambda: rect
        with contextlib.suppress(Exception):
            node.clientWidth = 100
        with contextlib.suppress(Exception):
            node.clientHeight = 100


def _trends(body: Any) -> list[str]:
    return [n.getAttribute("data-trend") for n in _with_attr(body, "data-trend")]


def _sparkline_points(body: Any) -> list[tuple[float, float]]:
    polyline = _first_tag(body, "polyline")
    raw = polyline.getAttribute("points") or ""
    points: list[tuple[float, float]] = []
    for chunk in raw.strip().split():
        coords = chunk.split(",")
        if len(coords) == 2:
            points.append((float(coords[0]), float(coords[1])))
    if not points:
        values = [float(v) for v in raw.replace(",", " ").split()]
        points = [(values[i], values[i + 1]) for i in range(0, len(values) - 1, 2)]
    return points


def _parent_with_clipboard(port: FakeClipboardPort) -> DIScope:
    parent = DIScope()
    parent.provide(CLIPBOARD_PORT_KEY, port)
    return parent


def _drain(result: Any) -> None:
    run_sync(result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain())


def _settled_task_exceptions(result: Any) -> list[Any]:
    scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    tasks = getattr(scheduler, "_tasks", [])
    exceptions: list[Any] = []
    for task in tasks:
        if task.done():
            with contextlib.suppress(Exception):
                exceptions.append(task.exception())
    return exceptions


def _texts(body: Any, tag: str) -> list[str]:
    return [(n.textContent or "").strip() for n in _find_all_tag(body, tag)]


def _buttons(body: Any) -> list[Any]:
    return _find_all_tag(body, "button")


@pytest.mark.spec("TEST-UIDATA-001")
class TestSplitPane:
    """SplitPane separator ARIA, keyboard, drag, clamping, and validation."""

    def test_horizontal_keyboard_adjusts_within_bounds(self) -> None:
        from webcompy.ui.headless import SplitPane

        changes: list[float] = []
        props = {
            "orientation": "horizontal",
            "ratio": 0.5,
            "min_ratio": 0.2,
            "max_ratio": 0.8,
            "step": 0.05,
            "on_change": changes.append,
        }
        slots = {"first": lambda: "Left pane", "second": lambda: "Right pane"}
        with _render(_element(SplitPane, props, slots)) as result:
            body = result.body_node
            handle = _separator(body)
            assert handle.getAttribute("tabindex") == "0"
            assert handle.getAttribute("aria-orientation") == "vertical"
            assert any(n.getAttribute("data-orientation") == "horizontal" for n in _with_attr(body, "data-orientation"))
            assert _aria_value(handle, "aria-valuemin") == pytest.approx(20)
            assert _aria_value(handle, "aria-valuemax") == pytest.approx(80)
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(50)
            assert "Left pane" in result.to_html()
            assert "Right pane" in result.to_html()

            _dispatch(handle, "keydown", key="ArrowRight")
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(55)
            assert changes and changes[-1] == pytest.approx(0.55)

            _dispatch(handle, "keydown", key="ArrowLeft")
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(50)
            assert changes[-1] == pytest.approx(0.5)

            _dispatch(handle, "keydown", key="ArrowDown")
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(50)

            _dispatch(handle, "keydown", key="End")
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(80)
            _dispatch(handle, "keydown", key="ArrowRight")
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(80)

            _dispatch(handle, "keydown", key="Home")
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(20)
            _dispatch(handle, "keydown", key="ArrowLeft")
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(20)

    def test_keydown_at_clamped_bound_skips_redundant_on_change(self) -> None:
        from webcompy.ui.headless import SplitPane

        changes: list[float] = []
        with _render(
            _element(
                SplitPane,
                {
                    "orientation": "horizontal",
                    "ratio": 0.8,
                    "min_ratio": 0.2,
                    "max_ratio": 0.8,
                    "step": 0.05,
                    "on_change": changes.append,
                },
            )
        ) as result:
            handle = _separator(result.body_node)
            _dispatch(handle, "keydown", key="ArrowRight")
            _dispatch(handle, "keydown", key="End")
            assert changes == []
            _dispatch(handle, "keydown", key="Home")
            assert changes == [pytest.approx(0.2)]
            _dispatch(handle, "keydown", key="ArrowLeft")
            assert changes == [pytest.approx(0.2)]

    def test_release_over_non_dragging_sibling_handle_ends_drag_and_cleans_up(self) -> None:
        from webcompy.elements.raw import create_element
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy.ui.headless import SplitPane

        changes_a: list[float] = []
        changes_b: list[float] = []

        class _Rect:
            def __init__(self, width: float, height: float) -> None:
                self.left = 0.0
                self.top = 0.0
                self.width = width
                self.height = height

        def _page_factory() -> Any:
            return create_element(
                "div",
                {},
                SplitPane({"orientation": "horizontal", "ratio": 0.5, "on_change": changes_a.append}),
                SplitPane({"orientation": "horizontal", "ratio": 0.5, "on_change": changes_b.append}),
            )

        with _render(_page_factory) as result:
            dom = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom is not None
            doc_listeners: dict[str, list[Any]] = {}
            orig_add = dom.add_document_event_listener

            def _spy_add(event_type: str, listener: Any, capture: bool = False) -> Any:
                doc_listeners.setdefault(event_type, []).append(listener)
                remove = orig_add(event_type, listener, capture=capture)

                def _spy_remove() -> None:
                    if listener in doc_listeners.get(event_type, []):
                        doc_listeners[event_type].remove(listener)
                    remove()

                return _spy_remove

            dom.add_document_event_listener = _spy_add

            handles = _find_all(result.body_node, lambda n: n.getAttribute("role") == "separator")
            assert len(handles) == 2
            handle_a, handle_b = handles
            handle_a.parentNode.getBoundingClientRect = lambda: _Rect(200.0, 100.0)
            handle_b.parentNode.getBoundingClientRect = lambda: _Rect(200.0, 100.0)

            _dispatch(handle_b, "pointerdown", clientX=100.0, clientY=50.0)
            assert any(doc_listeners.values())

            release_event = VirtualDOMEvent("pointerup", bubbles=True, cancelable=True)
            handle_a.dispatchEvent(release_event)
            for listener in list(doc_listeners.get("pointerup", [])):
                listener(release_event)

            assert all(not lst for lst in doc_listeners.values())
            assert changes_a == []
            _dispatch(handle_b, "pointermove", clientX=160.0, clientY=50.0)
            assert changes_b == []

    def test_pointercancel_ends_drag_and_cleans_up_document_listeners(self) -> None:
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy.ui.headless import SplitPane

        changes: list[float] = []

        class _Rect:
            def __init__(self, width: float, height: float) -> None:
                self.left = 0.0
                self.top = 0.0
                self.width = width
                self.height = height

        with _render(_element(SplitPane, {"orientation": "horizontal", "ratio": 0.5, "on_change": changes.append})) as (
            result
        ):
            dom = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom is not None
            doc_listeners: dict[str, list[Any]] = {}
            orig_add = dom.add_document_event_listener

            def _spy_add(event_type: str, listener: Any, capture: bool = False) -> Any:
                doc_listeners.setdefault(event_type, []).append(listener)
                remove = orig_add(event_type, listener, capture=capture)

                def _spy_remove() -> None:
                    if listener in doc_listeners.get(event_type, []):
                        doc_listeners[event_type].remove(listener)
                    remove()

                return _spy_remove

            dom.add_document_event_listener = _spy_add

            handle = _separator(result.body_node)
            handle.parentNode.getBoundingClientRect = lambda: _Rect(200.0, 100.0)
            _dispatch(handle, "pointerdown", clientX=100.0, clientY=50.0)
            assert doc_listeners.get("pointercancel")

            cancel_event = VirtualDOMEvent("pointercancel", bubbles=True, cancelable=True)
            handle.dispatchEvent(cancel_event)
            assert all(not lst for lst in doc_listeners.values())

            _dispatch(handle, "pointermove", clientX=160.0, clientY=50.0)
            assert changes == []

    def test_vertical_keyboard_adjusts_within_bounds(self) -> None:
        from webcompy.ui import SplitPane

        changes: list[float] = []
        props = {
            "orientation": "vertical",
            "ratio": 0.5,
            "min_ratio": 0.1,
            "max_ratio": 0.9,
            "step": 0.1,
            "on_change": changes.append,
        }
        with _render(_element(SplitPane, props)) as result:
            body = result.body_node
            handle = _separator(body)
            assert handle.getAttribute("aria-orientation") == "horizontal"
            assert any(n.getAttribute("data-orientation") == "vertical" for n in _with_attr(body, "data-orientation"))
            assert _aria_value(handle, "aria-valuemin") == pytest.approx(10)
            assert _aria_value(handle, "aria-valuemax") == pytest.approx(90)
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(50)

            _dispatch(handle, "keydown", key="ArrowDown")
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(60)
            assert changes[-1] == pytest.approx(0.6)

            _dispatch(handle, "keydown", key="ArrowUp")
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(50)

            _dispatch(handle, "keydown", key="ArrowRight")
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(50)

            _dispatch(handle, "keydown", key="End")
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(90)
            _dispatch(handle, "keydown", key="Home")
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(10)

    def test_initial_ratio_clamped_to_bounds(self) -> None:
        from webcompy.ui.headless import SplitPane

        with _render(_element(SplitPane, {"ratio": 0.95, "min_ratio": 0.2, "max_ratio": 0.8})) as result:
            assert _aria_value(_separator(result.body_node), "aria-valuenow") == pytest.approx(80)

        with _render(_element(SplitPane, {"ratio": 0.05, "min_ratio": 0.2, "max_ratio": 0.8})) as result:
            assert _aria_value(_separator(result.body_node), "aria-valuenow") == pytest.approx(20)

    def test_pointer_drag_adjusts_clamps_and_cleans_up_on_release(self) -> None:
        from webcompy.ui.headless import SplitPane

        changes: list[float] = []
        props = {
            "orientation": "horizontal",
            "ratio": 0.5,
            "min_ratio": 0.2,
            "max_ratio": 0.8,
            "step": 0.05,
            "on_change": changes.append,
        }
        with _render(_element(SplitPane, props)) as result:
            body = result.body_node
            _stub_rects(body)
            handle = _separator(body)

            _dispatch(handle, "pointerdown", clientX=50, clientY=0, pointerId=1)
            _dispatch(handle, "pointermove", clientX=65, clientY=0, pointerId=1)
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(65)
            assert changes and changes[-1] == pytest.approx(0.65)

            _dispatch(handle, "pointermove", clientX=500, clientY=0, pointerId=1)
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(80)

            _dispatch(handle, "pointerup", clientX=500, clientY=0, pointerId=1)
            change_count = len(changes)
            _dispatch(handle, "pointermove", clientX=0, clientY=0, pointerId=1)
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(80)
            assert len(changes) == change_count

    def test_vertical_pointer_drag_adjusts_ratio(self) -> None:
        from webcompy.ui import SplitPane

        changes: list[float] = []
        props = {
            "orientation": "vertical",
            "ratio": 0.5,
            "min_ratio": 0.1,
            "max_ratio": 0.9,
            "on_change": changes.append,
        }
        with _render(_element(SplitPane, props)) as result:
            body = result.body_node
            _stub_rects(body)
            handle = _separator(body)

            _dispatch(handle, "pointerdown", clientX=0, clientY=20, pointerId=1)
            _dispatch(handle, "pointermove", clientX=0, clientY=45, pointerId=1)
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(75)
            assert changes and changes[-1] == pytest.approx(0.75)
            _dispatch(handle, "pointerup", clientX=0, clientY=45, pointerId=1)

    def test_pointer_drag_tracks_container_rect_when_move_targets_nested_child(self) -> None:
        from webcompy.ui.headless import SplitPane

        changes: list[float] = []
        props = {
            "orientation": "horizontal",
            "ratio": 0.5,
            "min_ratio": 0.1,
            "max_ratio": 0.9,
            "on_change": changes.append,
        }
        slots = {"first": lambda: "Left pane", "second": lambda: "Right pane"}
        with _render(_element(SplitPane, props, slots)) as result:
            body = result.body_node
            handle = _separator(body)
            container = handle.parentNode
            container_rect = SimpleNamespace(width=200, height=200, left=0, top=0, right=200, bottom=200, x=0, y=0)
            container.getBoundingClientRect = lambda: container_rect
            container.clientWidth = 200
            container.clientHeight = 200
            wrapper_rect = SimpleNamespace(width=10, height=10, left=0, top=0, right=10, bottom=10, x=0, y=0)
            nested_parent = SimpleNamespace(
                getBoundingClientRect=lambda: wrapper_rect,
                clientWidth=10,
                clientHeight=10,
            )
            nested_child = SimpleNamespace(
                parentNode=nested_parent,
                getBoundingClientRect=lambda: wrapper_rect,
                clientWidth=10,
                clientHeight=10,
            )

            _dispatch(handle, "pointerdown", clientX=100, clientY=0, pointerId=1)
            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom_port is not None
            dom_port.dispatch_document_event("pointermove", {"target": nested_child, "clientX": 120, "clientY": 0})
            assert _aria_value(handle, "aria-valuenow") == pytest.approx(60)
            assert changes and changes[-1] == pytest.approx(0.6)
            _dispatch(handle, "pointerup", clientX=120, clientY=0, pointerId=1)

    @pytest.mark.parametrize(
        ("overrides", "match"),
        [
            ({"orientation": "diagonal"}, "orientation"),
            ({"min_ratio": 0.9, "max_ratio": 0.1}, "ratio"),
            ({"min_ratio": 0.8, "max_ratio": 0.8}, "ratio"),
            ({"min_ratio": -0.1}, "ratio"),
            ({"max_ratio": 1.1}, "ratio"),
            ({"step": 0}, "step"),
            ({"step": -0.05}, "step"),
        ],
    )
    def test_invalid_orientation_bounds_and_step_raise_value_error(self, overrides: dict[str, Any], match: str) -> None:
        from webcompy.ui.headless import SplitPane

        props: dict[str, Any] = {
            "orientation": "horizontal",
            "ratio": 0.5,
            "min_ratio": 0.2,
            "max_ratio": 0.8,
            "step": 0.05,
        }
        props.update(overrides)
        _render_raises(_element(SplitPane, props), ValueError, match)

    def test_legacy_class_prop_rejected_before_other_validation(self) -> None:
        from webcompy.ui.headless import SplitPane

        props = {"orientation": "diagonal", "class_name": "legacy"}
        _render_raises(_element(SplitPane, props), TypeError, "class_name")


@pytest.mark.spec("TEST-UIDATA-005")
class TestStat:
    """Stat delta polarity, inverse semantics, and sparkline rendering."""

    @pytest.mark.parametrize(
        ("delta", "inverse", "expected"),
        [
            (8.5, False, "positive"),
            (-8.5, False, "negative"),
            (0, False, "neutral"),
            (0, True, "neutral"),
            (-8.5, True, "positive"),
            (8.5, True, "negative"),
        ],
    )
    def test_delta_trend_polarity(self, delta: float, inverse: bool, expected: str) -> None:
        from webcompy.ui.headless import Stat

        props = {"label": "Revenue", "value": 120, "delta": delta, "inverse": inverse}
        with _render(_element(Stat, props)) as result:
            assert _trends(result.body_node) == [expected]
            html_text = result.to_html()
            assert "Revenue" in html_text
            assert "120" in html_text

    def test_no_delta_omits_trend_badge(self) -> None:
        from webcompy.ui import Stat

        with _render(_element(Stat, {"label": "Users", "value": 42})) as result:
            assert _trends(result.body_node) == []

    def test_delta_label_renders(self) -> None:
        from webcompy.ui.headless import Stat

        props = {"label": "Revenue", "value": 120, "delta": 8.5, "delta_label": "vs last week"}
        with _render(_element(Stat, props)) as result:
            assert "vs last week" in result.to_html()

    def test_sparkline_normal_series_emits_finite_polyline(self) -> None:
        from webcompy.ui.headless import Stat

        props = {"label": "Revenue", "value": 42, "sparkline": [60, 50, 42]}
        with _render(_element(Stat, props)) as result:
            assert _find_all_tag(result.body_node, "svg")
            points = _sparkline_points(result.body_node)
            assert len(points) == 3
            for x_coord, y_coord in points:
                assert math.isfinite(x_coord)
                assert math.isfinite(y_coord)
                assert 0 <= x_coord <= 100
                assert 0 <= y_coord <= 100
            assert points[0][0] < points[1][0] < points[2][0]

    def test_sparkline_constant_series_emits_midline(self) -> None:
        from webcompy.ui import Stat

        props = {"label": "Revenue", "value": 5, "delta": 0, "sparkline": [5, 5]}
        with _render(_element(Stat, props)) as result:
            points = _sparkline_points(result.body_node)
            assert len(points) == 2
            for _x_coord, y_coord in points:
                assert math.isfinite(y_coord)
                assert y_coord == pytest.approx(50)

    def test_sparkline_empty_series_omits_svg(self) -> None:
        from webcompy.ui.headless import Stat

        with _render(_element(Stat, {"label": "Revenue", "value": 0, "sparkline": []})) as result:
            assert _find_all_tag(result.body_node, "svg") == []

        with _render(_element(Stat, {"label": "Revenue", "value": 0})) as result:
            assert _find_all_tag(result.body_node, "svg") == []

    def test_signal_sparkline_becoming_empty_omits_svg(self) -> None:
        from webcompy.signal import Signal
        from webcompy.ui.headless import Stat

        sparkline_sig: Signal[Any] = Signal([60, 50, 42])
        props = {"label": "Revenue", "value": 42, "sparkline": sparkline_sig}
        with _render(_element(Stat, props)) as result:
            assert _find_all_tag(result.body_node, "svg")
            sparkline_sig.value = []
            assert _find_all_tag(result.body_node, "svg") == []
            sparkline_sig.value = [10, 20]
            assert _find_all_tag(result.body_node, "svg")

    def test_signal_none_delta_omits_badge_until_set(self) -> None:
        from webcompy.signal import Signal
        from webcompy.ui.headless import Stat

        delta_sig: Signal[float | None] = Signal(None)
        with _render(_element(Stat, {"label": "Revenue", "value": 42, "delta": delta_sig})) as result:
            assert _trends(result.body_node) == []
            delta_sig.value = 3.5
            assert _trends(result.body_node) == ["positive"]
            delta_sig.value = None
            assert _trends(result.body_node) == []


@pytest.mark.spec("TEST-UIDATA-006")
class TestKeyValue:
    """KeyValue definition-list rendering and clipboard copy actions."""

    def test_dict_items_render_dl_dt_dd_in_order(self) -> None:
        from webcompy.ui.headless import KeyValue

        with _render(_element(KeyValue, {"items": {"Model": "v2", "Seed": 42}})) as result:
            body = result.body_node
            assert _find_all_tag(body, "dl")
            assert _texts(body, "dt") == ["Model", "Seed"]
            assert _texts(body, "dd") == ["v2", "42"]

    def test_sequence_items_render_dl_dt_dd_in_order(self) -> None:
        from webcompy.ui import KeyValue

        props = {"items": [("Model", "v2"), ("Seed", 42)]}
        with _render(_element(KeyValue, props)) as result:
            body = result.body_node
            assert _find_all_tag(body, "dl")
            assert _texts(body, "dt") == ["Model", "Seed"]
            assert _texts(body, "dd") == ["v2", "42"]

    def test_non_copyable_has_no_copy_buttons(self) -> None:
        from webcompy.ui.headless import KeyValue

        props = {"items": [("Model", "v2"), ("Seed", 42)]}
        with _render(_element(KeyValue, props)) as result:
            assert _buttons(result.body_node) == []

    def test_copy_buttons_live_inside_dd_for_valid_dl(self) -> None:
        from webcompy.ui.headless import KeyValue

        props = {"items": [("Model", "v2"), ("Seed", 42)], "copyable": True}
        with _render(_element(KeyValue, props)) as result:
            buttons = _buttons(result.body_node)
            assert len(buttons) == 2
            for button in buttons:
                assert (button.parentNode.nodeName or "").upper() == "DD"

    def test_copy_writes_stringified_value_via_scheduler(self) -> None:
        from webcompy.ui.headless import KeyValue

        fake = FakeClipboardPort()
        props = {"items": [("Model", "v2"), ("Seed", 42)], "copyable": True}
        with _render(_element(KeyValue, props), parent_scope=_parent_with_clipboard(fake)) as result:
            buttons = _buttons(result.body_node)
            assert len(buttons) == 2
            _dispatch(buttons[1], "click")
            assert fake.written == []
            _drain(result)
            assert fake.written == ["42"]
            _dispatch(buttons[0], "click")
            _drain(result)
            assert fake.written == ["42", "v2"]

    def test_signal_copyable_shows_and_hides_copy_buttons(self) -> None:
        from webcompy.signal import Signal
        from webcompy.ui.headless import KeyValue

        copyable_sig: Signal[bool] = Signal(False)
        props = {"items": [("Model", "v2"), ("Seed", 42)], "copyable": copyable_sig}
        with _render(_element(KeyValue, props)) as result:
            assert _buttons(result.body_node) == []
            copyable_sig.value = True
            assert len(_buttons(result.body_node)) == 2
            copyable_sig.value = False
            assert _buttons(result.body_node) == []

    def test_copy_failure_produces_no_unhandled_task_exceptions(self) -> None:
        from webcompy.ui import KeyValue

        fake = FakeClipboardPort(fail_with=RuntimeError("boom"))
        props = {"items": [("Model", "v2"), ("Seed", 42)], "copyable": True}
        with _render(_element(KeyValue, props), parent_scope=_parent_with_clipboard(fake)) as result:
            buttons = _buttons(result.body_node)
            assert len(buttons) == 2
            _dispatch(buttons[1], "click")
            _drain(result)
            assert fake.written == []
            exceptions = _settled_task_exceptions(result)
            assert exceptions
            assert all(exc is None for exc in exceptions)


@pytest.mark.spec("TEST-UIDATA-007")
class TestEmptyState:
    """EmptyState slot and prop-fallback rendering."""

    def test_slots_render_icon_title_description_and_action(self) -> None:
        from webcompy.ui.headless import EmptyState

        slots = {
            "icon": lambda: "ICON-MARKER",
            "title": lambda: "SLOT-TITLE",
            "description": lambda: "SLOT-DESCRIPTION",
            "action": lambda: "SLOT-ACTION",
        }
        with _render(_element(EmptyState, {}, slots)) as result:
            html_text = result.to_html()
            assert "ICON-MARKER" in html_text
            assert "SLOT-TITLE" in html_text
            assert "SLOT-DESCRIPTION" in html_text
            assert "SLOT-ACTION" in html_text

    def test_title_and_description_props_fallback(self) -> None:
        from webcompy.ui import EmptyState

        props = {"title": "No data yet", "description": "Nothing here to show"}
        with _render(_element(EmptyState, props)) as result:
            html_text = result.to_html()
            assert "No data yet" in html_text
            assert "Nothing here to show" in html_text

    def test_title_slot_overrides_title_prop(self) -> None:
        from webcompy.ui.headless import EmptyState

        props = {"title": "Prop title", "description": "Prop description"}
        slots = {"title": lambda: "Slot title"}
        with _render(_element(EmptyState, props, slots)) as result:
            html_text = result.to_html()
            assert "Slot title" in html_text
            assert "Prop title" not in html_text
            assert "Prop description" in html_text

    def test_static_empty_string_title_and_description_omit_regions(self) -> None:
        from webcompy.ui.headless import EmptyState

        with _render(_element(EmptyState, {"title": "", "description": ""})) as result:
            html_text = result.to_html()
            assert "webcompy-headless-empty-state-title" not in html_text
            assert "webcompy-headless-empty-state-description" not in html_text

    def test_signal_title_and_description_appear_from_none(self) -> None:
        from webcompy.signal import Signal
        from webcompy.ui.headless import EmptyState

        title_sig: Signal[Any] = Signal(None)
        description_sig: Signal[Any] = Signal(None)
        props = {"title": title_sig, "description": description_sig}
        with _render(_element(EmptyState, props)) as result:
            html_text = result.to_html()
            assert "Later title" not in html_text
            assert "Later description" not in html_text
            title_sig.value = "Later title"
            assert "Later title" in result.to_html()
            description_sig.value = "Later description"
            assert "Later description" in result.to_html()
            title_sig.value = None
            assert "Later title" not in result.to_html()


@pytest.mark.spec("TEST-UIDATA-007")
class TestChip:
    """Chip label display and dismiss-button behaviour."""

    def test_label_displayed_without_remove_button_by_default(self) -> None:
        from webcompy.ui.headless import Chip

        with _render(_element(Chip, {"label": "tag-a"})) as result:
            assert "tag-a" in result.to_html()
            assert _buttons(result.body_node) == []

    def test_removable_click_invokes_on_remove_once(self) -> None:
        from webcompy.ui.headless import Chip

        calls: list[str] = []
        props = {"label": "tag-a", "removable": True, "on_remove": lambda: calls.append("removed")}
        with _render(_element(Chip, props)) as result:
            buttons = _buttons(result.body_node)
            assert len(buttons) == 1
            _dispatch(buttons[0], "click")
            assert calls == ["removed"]

    def test_on_remove_alone_renders_remove_button(self) -> None:
        from webcompy.ui import Chip

        calls: list[str] = []
        props = {"label": "tag-a", "on_remove": lambda: calls.append("removed")}
        with _render(_element(Chip, props)) as result:
            buttons = _buttons(result.body_node)
            assert len(buttons) == 1
            _dispatch(buttons[0], "click")
            assert calls == ["removed"]

    def test_disabled_prevents_on_remove_invocation(self) -> None:
        from webcompy.ui.headless import Chip

        calls: list[str] = []
        props = {
            "label": "tag-a",
            "removable": True,
            "disabled": True,
            "on_remove": lambda: calls.append("removed"),
        }
        with _render(_element(Chip, props)) as result:
            buttons = _buttons(result.body_node)
            assert len(buttons) == 1
            button = buttons[0]
            assert button.getAttribute("disabled") is not None or button.getAttribute("aria-disabled") == "true"
            _dispatch(button, "click")
            assert calls == []

    def test_remove_label_names_remove_button(self) -> None:
        from webcompy.ui import Chip

        props = {"label": "tag-a", "removable": True, "remove_label": "Remove tag-a"}
        with _render(_element(Chip, props)) as result:
            buttons = _buttons(result.body_node)
            assert len(buttons) == 1
            accessible_name = buttons[0].getAttribute("aria-label") or (buttons[0].textContent or "")
            assert "Remove tag-a" in accessible_name

    def test_signal_variant_and_removable_update_reactively(self) -> None:
        from webcompy.signal import Signal
        from webcompy.ui.headless import Chip

        variant_sig: Signal[Any] = Signal("primary")
        removable_sig: Signal[bool] = Signal(False)
        props = {"label": "tag-a", "variant": variant_sig, "removable": removable_sig}
        with _render(_element(Chip, props)) as result:
            body = result.body_node
            variants = _with_attr(body, "data-variant")
            assert len(variants) == 1
            assert variants[0].getAttribute("data-variant") == "primary"
            assert _buttons(body) == []

            variant_sig.value = "danger"
            variants = _with_attr(body, "data-variant")
            assert len(variants) == 1
            assert variants[0].getAttribute("data-variant") == "danger"

            variant_sig.value = None
            assert _with_attr(body, "data-variant") == []

            removable_sig.value = True
            assert len(_buttons(body)) == 1
            removable_sig.value = False
            assert _buttons(body) == []


class TestWorkbenchLegacyRejection:
    """Legacy class props are rejected by every stub in both namespaces."""

    @pytest.mark.parametrize("namespace", ["headless", "themed"])
    @pytest.mark.parametrize(
        "component_name",
        ["SplitPane", "Stat", "KeyValue", "EmptyState", "Chip"],
    )
    def test_class_name_rejected(self, namespace: str, component_name: str) -> None:
        if namespace == "headless":
            import webcompy.ui.headless as ns
        else:
            import webcompy.ui.components as ns

        component = getattr(ns, component_name)
        _render_raises(_element(component, {"class_name": "legacy"}), TypeError, "class_name")

    def test_custom_element_names(self) -> None:
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        kebab = {
            "SplitPane": "split-pane",
            "Stat": "stat",
            "KeyValue": "key-value",
            "EmptyState": "empty-state",
            "Chip": "chip",
        }
        for name, kebab_name in kebab.items():
            assert getattr(headless_ns, name).custom_element_name == f"headless-{kebab_name}", name
            assert getattr(components_ns, name).custom_element_name == f"webcompy-{kebab_name}", name
