"""Acceptance tests for the SVG chart components (public APIs only)."""

from __future__ import annotations

import contextlib
import math
import re
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

import webcompy.ui as ui
import webcompy.ui.components as ui_components
import webcompy.ui.headless as ui_headless
from webcompy.aio import AsyncState
from webcompy.components import ComponentContext, define_component
from webcompy.data import QueryResult
from webcompy.di import inject, provide
from webcompy.elements import div, switch
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY
from webcompy.signal import Signal
from webcompy_testing import TestRenderer, VirtualDOMEvent, create_test_app, render_app_html, run_sync

_CHARTS = (
    ("LineChart", "line-chart", "Line chart"),
    ("BarChart", "bar-chart", "Bar chart"),
    ("AreaChart", "area-chart", "Area chart"),
    ("ScatterChart", "scatter-chart", "Scatter chart"),
)
_page_counter = [0]


@dataclass
class _SampleRow:
    """Dataclass row used for chart normalization tests."""

    x: int
    v: int
    label: str = "L"


class _DictRow:
    """Row object exposing a ``to_dict`` mapping."""

    def __init__(self, x: int, v: int) -> None:
        self.row_x = x
        self.row_v = v

    def to_dict(self) -> dict[str, Any]:
        """Return the row as a mapping."""
        return {"x": self.row_x, "v": self.row_v}


class _SpyScheduler:
    """Scheduler spy recording ``schedule`` calls and delegating to the renderer scheduler."""

    def __init__(self, delegate: Any) -> None:
        self.delegate = delegate
        self.calls: list[tuple[Any, bool]] = []
        self.noop = False

    def schedule(self, coro: Any, *, render: bool = False) -> Any:
        """Record a scheduled coroutine and delegate scheduling."""
        self.calls.append((coro, render))
        return self.delegate.schedule(coro, render=render)

    async def await_pending(self, *, only_render: bool = False) -> None:
        """Delegate awaiting pending coroutines."""
        await self.delegate.await_pending(only_render=only_render)

    async def drain(self) -> None:
        """Delegate draining queued coroutines."""
        await self.delegate.drain()


class _RecordingDOMPort:
    """DOM port wrapper recording document listener registrations.

    Delegates every other operation to the wrapped root DOM port so the
    rendered DOM tree is not split between two ports.
    """

    def __init__(self, delegate: Any) -> None:
        self.delegate = delegate
        self.document_listeners: list[dict[str, Any]] = []

    def add_document_event_listener(self, event_type: str, handler: Any, *, capture: bool = False) -> Any:
        record: dict[str, Any] = {
            "event_type": event_type,
            "handler": handler,
            "capture": capture,
            "active": True,
        }
        self.document_listeners.append(record)
        remove = self.delegate.add_document_event_listener(event_type, handler, capture=capture)

        def _remove() -> None:
            if record["active"]:
                record["active"] = False
                remove()

        return _remove

    def __getattr__(self, name: str) -> Any:
        delegate = object.__getattribute__(self, "delegate")
        return getattr(delegate, name)


class _SpyKeydownEvent(VirtualDOMEvent):
    """Keydown spy event recording whether propagation was stopped."""

    def __init__(self, key: str = "Escape") -> None:
        super().__init__("keydown", bubbles=True, cancelable=True)
        self.key = key
        self.propagation_stopped = False

    def stopPropagation(self) -> None:
        self.propagation_stopped = True
        super().stopPropagation()


def _next_name(prefix: str) -> str:
    _page_counter[0] += 1
    return f"{prefix}-{_page_counter[0]}"


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for i in range(children.length - 1, -1, -1):
                stack.append(children[i])
    return found


def _by_tag(body: Any, tag: str) -> list[Any]:
    lowered = tag.lower()
    return _find_all(body, lambda n: getattr(n, "nodeName", "").lower() == lowered)


def _root(body: Any) -> Any:
    for node in _find_all(body, lambda n: True):
        if node.getAttribute("data-state") in {"loading", "error", "empty", "ready"}:
            return node
    raise AssertionError("expected a chart root with data-state")


def _svg(body: Any) -> Any:
    svgs = _by_tag(body, "svg")
    return svgs[0] if svgs else None


def _series_nodes(body: Any, tag: str) -> list[Any]:
    return [node for node in _by_tag(body, tag) if node.getAttribute("data-series-index") is not None]


def _series_indices(body: Any) -> list[str]:
    seen: list[str] = []
    for node in _find_all(body, lambda n: n.getAttribute("data-series-index") is not None):
        if "legend" in (node.getAttribute("class") or ""):
            continue
        value = node.getAttribute("data-series-index")
        if not seen or value != seen[-1]:
            seen.append(value)
    return seen


def _float_attr(node: Any, name: str) -> float:
    raw = node.getAttribute(name)
    assert raw is not None, f"expected attribute {name!r}"
    return float(raw)


def _rects(body: Any) -> list[dict[str, Any]]:
    rects = [
        {
            "index": node.getAttribute("data-series-index"),
            "x": _float_attr(node, "x"),
            "y": _float_attr(node, "y"),
            "width": _float_attr(node, "width"),
            "height": _float_attr(node, "height"),
        }
        for node in _series_nodes(body, "rect")
    ]
    rects.sort(key=lambda r: (r["x"], str(r["index"])))
    return rects


def _circles(body: Any) -> list[dict[str, Any]]:
    circles = [
        {
            "index": node.getAttribute("data-series-index"),
            "cx": _float_attr(node, "cx"),
            "cy": _float_attr(node, "cy"),
        }
        for node in _series_nodes(body, "circle")
    ]
    circles.sort(key=lambda c: (str(c["index"]), c["cx"], c["cy"]))
    return circles


def _points_from_d(d: str) -> list[tuple[float, float]]:
    numbers = [float(value) for value in re.findall(r"-?\d+(?:\.\d+)?(?:e[+-]?\d+)?", d)]
    return [(numbers[i], numbers[i + 1]) for i in range(0, len(numbers) - 1, 2)]


def _paths(body: Any) -> list[dict[str, Any]]:
    return [
        {
            "index": node.getAttribute("data-series-index"),
            "d": node.getAttribute("d") or "",
            "points": _points_from_d(node.getAttribute("d") or ""),
        }
        for node in _series_nodes(body, "path")
    ]


def _series_points(body: Any, index: str = "0") -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    for path in _paths(body):
        if path["index"] == index:
            points.extend(path["points"])
    return points


def _segment_count(body: Any, index: str = "0") -> int:
    total = 0
    for path in _paths(body):
        if path["index"] == index:
            total += str(path["d"]).count("M")
    return total


def _distinct_sorted(values: list[float]) -> list[float]:
    return sorted({round(value, 2) for value in values})


def _tol(body: Any) -> float:
    svg = _svg(body)
    if svg is None:
        return 1.0
    parts = (svg.getAttribute("viewBox") or "").split()
    if len(parts) == 4:
        width = abs(float(parts[2]))
        height = abs(float(parts[3]))
        return max(1.0, max(width, height) * 0.01)
    return 1.0


def _legend_node(body: Any) -> Any:
    for node in _find_all(body, lambda n: True):
        tokens = (node.getAttribute("class") or "").split()
        if any("legend" in token for token in tokens):
            return node
    return None


def _legend_text(body: Any) -> str:
    node = _legend_node(body)
    if node is None:
        return ""
    return node.textContent or ""


def _title_texts(body: Any) -> list[str]:
    texts: list[str] = []
    for node in _find_all(body, lambda n: True):
        if getattr(node, "nodeName", "").lower() == "title":
            continue
        tokens = (node.getAttribute("class") or "").split()
        if any("title" in token for token in tokens):
            text = (node.textContent or "").strip()
            if text:
                texts.append(text)
    return texts


def _click(node: Any) -> None:
    node.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))


def _retry_button(body: Any) -> Any:
    for node in _by_tag(body, "button"):
        if "retry" in (node.textContent or "").lower():
            return node
    raise AssertionError("expected a Retry button")


def _flush(holder: Any, result: Any) -> None:
    scheduler = holder.get("scheduler") if isinstance(holder, dict) else None
    if scheduler is not None:
        run_sync(scheduler.drain())
    transition_port = result.transition_port
    if transition_port is not None:
        transition_port.flush_frame()


def _page_for(component: Any, props: dict[str, Any], holder: Any = None) -> Any:
    @define_component(custom_element_name=_next_name("acc-uichart"))
    def Page(
        _context: ComponentContext[None],
        _component: Any = component,
        _props: Any = props,
        _holder: Any = holder,
    ) -> Any:
        if _holder is not None:
            _holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return _component(_props)

    return Page


def _page_with_spy(component: Any, props: dict[str, Any], holder: dict[str, Any]) -> Any:
    @define_component(custom_element_name=_next_name("acc-uichart-spy"))
    def Page(
        _context: ComponentContext[None],
        _component: Any = component,
        _props: Any = props,
        _holder: Any = holder,
    ) -> Any:
        delegate = inject(ASYNC_SCHEDULER_PORT_KEY)
        _holder["scheduler"] = delegate
        spy = _SpyScheduler(delegate)
        _holder["spy"] = spy
        provide(ASYNC_SCHEDULER_PORT_KEY, spy)
        return _component(_props)

    return Page


def _tooltip_page(component: Any, props: dict[str, Any], holder: dict[str, Any]) -> Any:
    @define_component(custom_element_name=_next_name("acc-uichart-tooltip"))
    def Page(
        _context: ComponentContext[None],
        _component: Any = component,
        _props: Any = props,
        _holder: Any = holder,
    ) -> Any:
        _holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        root_dom_port = inject(DOM_PORT_KEY)
        recording = _RecordingDOMPort(root_dom_port)
        _holder["recording"] = recording
        provide(DOM_PORT_KEY, recording)
        return _component(_props)

    return Page


def _active_keydown_records(recording: Any, *, capture: bool = True) -> list[dict[str, Any]]:
    return [
        record
        for record in recording.document_listeners
        if record["event_type"] == "keydown" and record["capture"] is capture and record["active"]
    ]


def _keydown_registrations(recording: Any) -> list[dict[str, Any]]:
    return [
        record for record in recording.document_listeners if record["event_type"] == "keydown" and record["capture"]
    ]


def _dispatch_document_keydown(recording: Any, event: Any) -> None:
    for record in list(_active_keydown_records(recording)):
        if record["active"]:
            record["handler"](event)


def _chart_markers(body: Any, tag: str) -> list[Any]:
    return _series_nodes(_root(body), tag)


def _tooltips(body: Any) -> list[Any]:
    return [node for node in _find_all(body, lambda n: n.getAttribute("role") == "tooltip")]


def _dispatch_on(node: Any, event_type: str) -> None:
    node.dispatchEvent(VirtualDOMEvent(event_type, bubbles=True, cancelable=True))


def _assert_tooltip_open(body: Any, marker: Any, *, series: str, x_text: str, y_text: str) -> str:
    tooltips = _tooltips(body)
    assert len(tooltips) == 1
    text = tooltips[0].textContent or ""
    assert series in text
    assert x_text in text
    assert y_text in text
    tooltip_id = tooltips[0].getAttribute("id")
    assert tooltip_id
    assert marker.getAttribute("aria-describedby") == tooltip_id
    return tooltip_id


def _assert_no_tooltip(body: Any) -> None:
    assert _tooltips(body) == []
    for marker in _chart_markers(body, "circle") + _chart_markers(body, "rect"):
        assert marker.getAttribute("aria-describedby") is None


def _render_ssr_html(page: Any) -> str:
    app = create_test_app(root_component=page, base_url="/")
    return render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )


@contextlib.contextmanager
def _captured_render(page: Any) -> Any:
    errors: list[Exception] = []

    @define_component(custom_element_name=_next_name("acc-uichart-empty-root"))
    def EmptyRoot(_context: ComponentContext[None]) -> Any:
        return div()

    app = create_test_app(root_component=EmptyRoot, on_error=errors.append)
    ctx = app.create_render_context("/")
    try:
        with TestRenderer.render(page, parent_scope=ctx.di_scope) as result:
            yield result, errors
    finally:
        ctx.dispose()


def _make_query_result(
    *,
    data: Any = None,
    error: Any = None,
    state: Any = None,
    is_fetching: bool = False,
    is_stale: bool = False,
    refetch_fn: Any = None,
) -> tuple[Any, list[str]]:
    calls: list[str] = []

    async def refetch() -> Any:
        calls.append("refetch")
        if refetch_fn is not None:
            return await refetch_fn()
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


def _make_fake_query_result(
    *,
    data: Any = None,
    error: Any = None,
    loading: bool = False,
    fetching: bool = False,
    stale: bool = False,
    state: Any = None,
) -> tuple[Any, list[str]]:
    calls: list[str] = []

    async def refetch() -> Any:
        calls.append("refetch")
        return data

    query_result = SimpleNamespace(
        data=Signal(data),
        error=Signal(error),
        state=Signal(state if state is not None else AsyncState.SUCCESS),
        is_loading=Signal(loading),
        is_fetching=Signal(fetching),
        is_stale=Signal(stale),
        refetch=refetch,
    )
    return query_result, calls


def _nine_series_rows() -> list[dict[str, Any]]:
    return [{f"s{j}": j + 1 + i for j in range(9)} for i in range(3)]


def _components() -> list[tuple[str, Any]]:
    result: list[tuple[str, Any]] = []
    for namespace_label, namespace in (("headless", ui_headless), ("themed", ui_components)):
        for chart_name, _kebab, _fallback in _CHARTS:
            result.append((f"{namespace_label}-{chart_name}", getattr(namespace, chart_name)))
    return result


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_row_normalization_sparse_dataclass_to_dict_and_mixed_cells() -> None:
    sparse_rows = [{"a": 1}, {"b": 2, "a": 3}]
    for component in (ui_headless.BarChart, ui.BarChart):
        with TestRenderer.render(_page_for(component, {"data": sparse_rows})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "ready"
            by_index: dict[str, list[dict[str, Any]]] = {}
            for rect in _rects(body):
                by_index.setdefault(str(rect["index"]), []).append(rect)
            assert set(by_index) == {"0", "1"}
            heights_a = sorted(rect["height"] for rect in by_index["0"])
            assert heights_a[1] == pytest.approx(heights_a[0] * 3, rel=0.05)
            assert len(by_index["1"]) == 1
            legend = _legend_text(body)
            assert legend.index("a") < legend.index("b")

    dataclass_rows = [_SampleRow(x=1, v=10), _SampleRow(x=2, v=20)]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": dataclass_rows, "x": "x", "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        assert _series_nodes(body, "path")

    dict_rows = [_DictRow(1, 5), _DictRow(2, 7)]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": dict_rows, "x": "x", "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"

    mixed_rows = [{"v": 1}, {"v": "x"}, {"v": None}, {"v": True}, {"v": 3}]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": mixed_rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        assert _segment_count(body) == 2

    with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": mixed_rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert len(_rects(body)) == 2

    infer_rows = [
        {"a": 1, "b": "x", "c": None},
        {"a": 2, "b": None, "c": None},
        {"a": 3, "b": True, "c": None},
    ]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": infer_rows})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        assert {node.getAttribute("data-series-index") for node in _series_nodes(body, "path")} == {"0"}


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_duplicate_y_dedup_and_invalid_axis_types() -> None:
    rows = [{"a": 1, "b": 10}, {"a": 2, "b": 20}]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": rows, "y": ["b", "a", "b"]})) as result:
        body = result.body_node
        assert body is not None
        assert [node.getAttribute("data-series-index") for node in _series_nodes(body, "path")] == ["0", "1"]
        legend = _legend_text(body)
        assert legend.index("b") < legend.index("a")

    bad_props_list = [
        {"x": 1},
        {"y": 123},
        {"y": [1]},
        {"y": b"a"},
        {"y": bytearray(b"a")},
        {"y": memoryview(b"a")},
    ]
    for bad_props in bad_props_list:
        props: dict[str, Any] = {"data": [{"x": 1, "v": 2}], **bad_props}
        with pytest.raises(TypeError), TestRenderer.render(_page_for(ui_headless.LineChart, props)):
            pass


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_partial_missing_y_vs_all_missing_and_empty_y() -> None:
    rows = [{"a": 1}, {"a": 2}]
    ready_cases = [{"data": rows, "y": ["a", "missing"]}]
    for props in ready_cases:
        with TestRenderer.render(_page_for(ui_headless.LineChart, props)) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "ready"
            assert _svg(body) is not None
            assert {node.getAttribute("data-series-index") for node in _series_nodes(body, "path")} == {"0"}

    empty_cases = [
        {"data": rows, "y": []},
        {"data": rows, "y": ["missing"]},
        {"data": rows, "x": "missing", "y": "a"},
        {"data": [{"v": None}, {"v": None}], "y": "v"},
    ]
    for props in empty_cases:
        with TestRenderer.render(_page_for(ui_headless.LineChart, props)) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "empty"
            assert _svg(body) is None


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_x_none_row_index_and_numeric_y_inference() -> None:
    rows = [
        {"label": "Q1", "v": 10},
        {"label": "Q2", "v": 20},
        {"label": "Q3", "v": 15},
    ]
    for component in (ui_headless.LineChart, ui_headless.BarChart, ui_headless.AreaChart):
        with TestRenderer.render(_page_for(component, {"data": rows})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "ready"
            assert _series_indices(body) == ["0"]


@pytest.mark.spec("TEST-UICHART-001")
def test_scatter_chart_column_inference_variants() -> None:
    one_col = [{"v": 10}, {"v": 20}]
    with TestRenderer.render(_page_for(ui_headless.ScatterChart, {"data": one_col})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        circles = _circles(body)
        assert len(circles) == 2
        assert {c["index"] for c in circles} == {"0"}
        assert circles[0]["cx"] < circles[1]["cx"]

    two_col = [{"a": 1, "b": 10}, {"a": 2, "b": 20}]
    with TestRenderer.render(_page_for(ui_headless.ScatterChart, {"data": two_col})) as result:
        body = result.body_node
        assert body is not None
        circles = _circles(body)
        assert len(circles) == 2
        assert {c["index"] for c in circles} == {"0"}
        assert circles[0]["cy"] > circles[1]["cy"]

    three_col = [{"a": 1, "b": 10, "c": 100}, {"a": 2, "b": 20, "c": 200}]
    for component in (ui_headless.ScatterChart, ui.ScatterChart):
        with TestRenderer.render(_page_for(component, {"data": three_col})) as result:
            body = result.body_node
            assert body is not None
            circles = _circles(body)
            assert {c["index"] for c in circles} == {"0", "1"}
            assert len([c for c in circles if c["index"] == "0"]) == 2
            assert len([c for c in circles if c["index"] == "1"]) == 2

    explicit_y_rows = [{"a": 5, "b": 10}, {"a": 9, "b": 20}]
    with TestRenderer.render(_page_for(ui_headless.ScatterChart, {"data": explicit_y_rows, "y": "b"})) as result:
        body = result.body_node
        assert body is not None
        circles = _circles(body)
        assert len(circles) == 2
        assert {c["index"] for c in circles} == {"0"}

    explicit_x_rows = [{"a": 1, "b": 10, "c": 100}, {"a": 2, "b": 20, "c": 200}]
    with TestRenderer.render(
        _page_for(ui_headless.ScatterChart, {"data": explicit_x_rows, "x": "a", "y": None})
    ) as result:
        body = result.body_node
        assert body is not None
        circles = _circles(body)
        assert {c["index"] for c in circles} == {"0", "1"}


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_invalid_data_types_raise_type_error() -> None:
    bad_values = [123, "abc", b"xy", bytearray(b"x"), memoryview(b"x"), {"a": 1}, [1, 2, 3]]
    for bad_data in bad_values:
        with pytest.raises(TypeError), TestRenderer.render(_page_for(ui_headless.LineChart, {"data": bad_data})):
            pass


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_direct_none_and_signal_none_render_empty_then_ready() -> None:
    for _chart_name, _kebab, _fallback in _CHARTS:
        for namespace in (ui_headless, ui_components):
            component = getattr(namespace, _chart_name)
            with TestRenderer.render(_page_for(component, {"data": None})) as result:
                body = result.body_node
                assert body is not None
                assert _root(body).getAttribute("data-state") == "empty"
                assert _svg(body) is None

    holder: dict[str, Any] = {}
    rows_signal: Signal[Any] = Signal(None)
    page = _page_for(ui_headless.LineChart, {"data": rows_signal, "y": "v"}, holder=holder)
    with TestRenderer.render(page) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "empty"
        assert _svg(body) is None
        rows_signal.value = [{"v": 1}, {"v": 2}]
        _flush(holder, result)
        assert _root(body).getAttribute("data-state") == "ready"
        assert _svg(body) is not None


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_queryresult_precedence_and_fetching_stale_attrs() -> None:
    rows = [{"v": 1}, {"v": 2}]

    error_qr, _error_calls = _make_query_result(
        data=rows,
        error=RuntimeError("boom"),
        state=AsyncState.ERROR,
        is_fetching=True,
        is_stale=True,
    )
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": error_qr, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        root = _root(body)
        assert root.getAttribute("data-state") == "error"
        assert _svg(body) is None
        assert root.getAttribute("data-fetching") is None
        assert root.getAttribute("data-stale") is None
        assert _retry_button(body) is not None

    loading_qr, _loading_calls = _make_query_result(
        data=None, state=AsyncState.LOADING, is_fetching=True, is_stale=True
    )
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": loading_qr, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        root = _root(body)
        assert root.getAttribute("data-state") == "loading"
        assert _svg(body) is None
        assert root.getAttribute("data-fetching") is None
        assert root.getAttribute("data-stale") is None

    empty_qr, _empty_calls = _make_query_result(data=None, is_fetching=True, is_stale=True)
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": empty_qr, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        root = _root(body)
        assert root.getAttribute("data-state") == "empty"
        assert _svg(body) is None
        assert root.getAttribute("data-fetching") is None
        assert root.getAttribute("data-stale") is None

    fetching_qr, _fetching_calls = _make_query_result(data=rows, is_fetching=True)
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": fetching_qr, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        root = _root(body)
        assert root.getAttribute("data-state") == "ready"
        assert root.getAttribute("data-fetching") == "true"
        assert root.getAttribute("data-stale") is None

    stale_qr, _stale_calls = _make_query_result(data=rows, is_stale=True)
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": stale_qr, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        root = _root(body)
        assert root.getAttribute("data-state") == "ready"
        assert root.getAttribute("data-fetching") is None
        assert root.getAttribute("data-stale") == "true"

    idle_qr, _idle_calls = _make_query_result(data=rows)
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": idle_qr, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        root = _root(body)
        assert root.getAttribute("data-state") == "ready"
        assert root.getAttribute("data-fetching") is None
        assert root.getAttribute("data-stale") is None


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_queryresult_initial_deferral_while_error_or_loading() -> None:
    fake_error_qr, _error_calls = _make_fake_query_result(data="bad", error=RuntimeError("boom"))
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": fake_error_qr})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "error"
        assert _svg(body) is None
        assert _retry_button(body) is not None

    fake_loading_qr, _loading_calls = _make_fake_query_result(data="bad", loading=True)
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": fake_loading_qr})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "loading"
        assert _svg(body) is None

    fake_both_qr, _both_calls = _make_fake_query_result(data="bad", error=RuntimeError("boom"), loading=True)
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": fake_both_qr})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "error"

    real_error_qr, _real_calls = _make_query_result(data="bad", error=RuntimeError("boom"), state=AsyncState.ERROR)
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": real_error_qr})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "error"
        assert _svg(body) is None


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_queryresult_sync_type_error_when_ready_with_bad_data() -> None:
    fake_qr, _fake_calls = _make_fake_query_result(data="bad")
    with pytest.raises(TypeError), TestRenderer.render(_page_for(ui_headless.LineChart, {"data": fake_qr})):
        pass

    real_qr, _real_calls = _make_query_result(data="bad")
    with pytest.raises(TypeError), TestRenderer.render(_page_for(ui_headless.LineChart, {"data": real_qr})):
        pass


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_queryresult_live_deferral_clearing_error_or_loading() -> None:
    fake_error_qr, _error_calls = _make_fake_query_result(data="bad", error=RuntimeError("boom"))
    holder: dict[str, Any] = {}
    page = _page_for(ui_headless.LineChart, {"data": fake_error_qr}, holder=holder)
    with _captured_render(page) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "error"
        errors.clear()
        fake_error_qr.error.value = None
        _flush(holder, result)
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert _root(body).getAttribute("data-state") == "empty"
        assert _svg(body) is None

    fake_loading_qr, _loading_calls = _make_fake_query_result(data="bad", loading=True)
    loading_holder: dict[str, Any] = {}
    loading_page = _page_for(ui_headless.LineChart, {"data": fake_loading_qr}, holder=loading_holder)
    with _captured_render(loading_page) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "loading"
        errors.clear()
        fake_loading_qr.is_loading.value = False
        _flush(loading_holder, result)
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert _root(body).getAttribute("data-state") == "empty"
        assert _svg(body) is None


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_live_signal_and_query_updates_to_none_and_bad() -> None:
    rows_signal: Signal[Any] = Signal([{"v": 1}, {"v": 2}])
    holder: dict[str, Any] = {}
    page = _page_for(ui_headless.LineChart, {"data": rows_signal, "y": "v"}, holder=holder)
    with _captured_render(page) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        errors.clear()
        rows_signal.value = None
        _flush(holder, result)
        assert _root(body).getAttribute("data-state") == "empty"
        assert _svg(body) is None
        assert [e for e in errors if isinstance(e, TypeError)] == []
        rows_signal.value = "bad"
        _flush(holder, result)
        assert _root(body).getAttribute("data-state") == "empty"
        assert _svg(body) is None
        assert len([e for e in errors if isinstance(e, TypeError)]) == 1
        rows_signal.value = [{"v": 4}, {"v": 5}]
        _flush(holder, result)
        assert _root(body).getAttribute("data-state") == "ready"

    query_result, _calls = _make_query_result(data=[{"v": 1}, {"v": 2}])
    qr_holder: dict[str, Any] = {}
    qr_page = _page_for(ui_headless.LineChart, {"data": query_result, "y": "v"}, holder=qr_holder)
    with _captured_render(qr_page) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        errors.clear()
        query_result.data.value = None
        _flush(qr_holder, result)
        assert _root(body).getAttribute("data-state") == "empty"
        assert [e for e in errors if isinstance(e, TypeError)] == []
        query_result.data.value = "bad"
        _flush(qr_holder, result)
        assert _root(body).getAttribute("data-state") == "empty"
        assert _svg(body) is None
        assert len([e for e in errors if isinstance(e, TypeError)]) == 1


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_live_queryresult_loading_bad_data_reports_typeerror_once() -> None:
    query_result, _calls = _make_query_result(data=None, state=AsyncState.LOADING)
    holder: dict[str, Any] = {}
    page = _page_for(ui_headless.LineChart, {"data": query_result, "y": "v"}, holder=holder)
    with _captured_render(page) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "loading"
        errors.clear()
        query_result.data.value = "bad"
        _flush(holder, result)
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert _root(body).getAttribute("data-state") == "empty"
        assert _svg(body) is None


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_retry_click_schedules_refetch_with_render_false() -> None:
    query_result, calls = _make_query_result(data=None, error=RuntimeError("boom"), state=AsyncState.ERROR)
    holder: dict[str, Any] = {}
    page = _page_with_spy(ui_headless.LineChart, {"data": query_result, "y": "v"}, holder)
    with TestRenderer.render(page) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "error"
        spy = holder["spy"]
        spy.calls.clear()
        _click(_retry_button(body))
        assert len(spy.calls) == 1
        assert spy.calls[0][1] is False
        assert calls == []
        run_sync(holder["scheduler"].drain())
        assert calls == ["refetch"]


@pytest.mark.spec("TEST-UICHART-001")
def test_chart_failing_refetch_is_contained_and_reported() -> None:
    async def boom() -> Any:
        raise RuntimeError("refetch boom")

    query_result, calls = _make_query_result(
        data=None,
        error=RuntimeError("initial boom"),
        state=AsyncState.ERROR,
        refetch_fn=boom,
    )
    holder: dict[str, Any] = {}
    page = _page_for(ui_headless.LineChart, {"data": query_result, "y": "v"}, holder=holder)
    with _captured_render(page) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "error"
        errors.clear()
        _click(_retry_button(body))
        _flush(holder, result)
        assert calls == ["refetch"]
        matching = [e for e in errors if isinstance(e, RuntimeError)]
        assert len(matching) == 1
        assert "refetch boom" in str(matching[0])
        assert _root(body).getAttribute("data-state") == "error"
        assert _svg(body) is None


@pytest.mark.spec("TEST-UICHART-002")
def test_charts_legend_defaults_overrides_and_index_wrapping() -> None:
    rows = _nine_series_rows()
    expected_wrap = ["0", "1", "2", "3", "4", "5", "6", "7", "0"]
    for label, component in _components():
        with TestRenderer.render(_page_for(component, {"data": rows})) as result:
            body = result.body_node
            assert body is not None, label
            assert _root(body).getAttribute("data-state") == "ready", label
            is_scatter = label.endswith("ScatterChart")
            assert _series_indices(body) == ([str(i) for i in range(8)] if is_scatter else expected_wrap), label
            legend = _legend_text(body)
            for j in range(9):
                if is_scatter and j == 0:
                    continue
                assert f"s{j}" in legend, label
        with TestRenderer.render(_page_for(component, {"data": rows, "legend": False})) as result:
            body = result.body_node
            assert body is not None, label
            assert _legend_text(body).strip() == "", label

    one_series = [{"v": 1}, {"v": 2}]
    for label, component in _components():
        with TestRenderer.render(_page_for(component, {"data": one_series, "y": "v"})) as result:
            body = result.body_node
            assert body is not None, label
            assert _legend_text(body).strip() == "", label
        with TestRenderer.render(_page_for(component, {"data": one_series, "y": "v", "legend": True})) as result:
            body = result.body_node
            assert body is not None, label
            assert "v" in _legend_text(body), label


@pytest.mark.spec("TEST-UICHART-002")
def test_bar_chart_grouped_side_by_side_geometry() -> None:
    rows = [
        {"x": "A", "a": 10, "b": 5},
        {"x": "B", "a": 8, "b": 4},
    ]
    for component in (ui_headless.BarChart, ui.BarChart):
        with TestRenderer.render(_page_for(component, {"data": rows, "x": "x", "y": ["a", "b"]})) as result:
            body = result.body_node
            assert body is not None
            rects = _rects(body)
            assert len(rects) == 4
            by_index: dict[str, list[dict[str, Any]]] = {}
            for rect in rects:
                by_index.setdefault(str(rect["index"]), []).append(rect)
            a_rects = sorted(by_index["0"], key=lambda r: r["x"])
            b_rects = sorted(by_index["1"], key=lambda r: r["x"])
            assert a_rects[0]["x"] < b_rects[0]["x"] < a_rects[1]["x"] < b_rects[1]["x"]
            widths = [rect["width"] for rect in rects]
            assert max(widths) == pytest.approx(min(widths), rel=0.05)
            assert a_rects[0]["height"] > b_rects[0]["height"]
            assert a_rects[1]["height"] > b_rects[1]["height"]
            baselines = [rect["y"] + rect["height"] for rect in rects]
            assert max(baselines) == pytest.approx(min(baselines), abs=_tol(body))


@pytest.mark.spec("TEST-UICHART-002")
def test_charts_visible_html_title_only_when_ready() -> None:
    rows = [{"v": 1}, {"v": 2}]
    for label, component in _components():
        with TestRenderer.render(_page_for(component, {"data": rows, "y": "v", "title": "Monthly Sales"})) as result:
            body = result.body_node
            assert body is not None, label
            assert _root(body).getAttribute("data-state") == "ready", label
            assert "Monthly Sales" in _title_texts(body), label
            assert _by_tag(body, "title") == [], label
        for blank_title in (None, "", "   "):
            with TestRenderer.render(_page_for(component, {"data": rows, "y": "v", "title": blank_title})) as result:
                body = result.body_node
                assert body is not None, label
                assert _title_texts(body) == [], label
        with TestRenderer.render(_page_for(component, {"data": [], "title": "Monthly Sales"})) as result:
            body = result.body_node
            assert body is not None, label
            assert _root(body).getAttribute("data-state") == "empty", label
            assert _svg(body) is None, label
            assert _title_texts(body) == [], label


@pytest.mark.spec("TEST-UICHART-002")
def test_charts_aria_label_precedence() -> None:
    rows = [{"v": 1}, {"v": 2}]
    for chart_name, _kebab, fallback in _CHARTS:
        cases = [
            ({"aria_label": "Custom label", "title": "Monthly Sales"}, "Custom label"),
            ({"aria_label": "", "title": "Monthly Sales"}, "Monthly Sales"),
            ({"aria_label": "   ", "title": "Monthly Sales"}, "Monthly Sales"),
            ({"aria_label": None, "title": "Monthly Sales"}, "Monthly Sales"),
            ({"aria_label": None, "title": "   "}, fallback),
            ({"aria_label": "   ", "title": None}, fallback),
            ({"aria_label": None, "title": None}, fallback),
        ]
        for extra_props, expected in cases:
            props: dict[str, Any] = {"data": rows, "y": "v", **extra_props}
            with TestRenderer.render(_page_for(getattr(ui_headless, chart_name), props)) as result:
                body = result.body_node
                assert body is not None
                svg = _svg(body)
                assert svg is not None
                assert svg.getAttribute("aria-label") == expected


@pytest.mark.spec("TEST-UICHART-002")
def test_bar_chart_categorical_x_duplicate_bool_and_skipped_values() -> None:
    duplicate_rows = [
        {"x": "A", "v": 1},
        {"x": "A", "v": 2},
        {"x": "B", "v": 3},
    ]
    with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": duplicate_rows, "x": "x", "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        rects = _rects(body)
        assert len(rects) == 3
        heights = [rect["height"] for rect in rects]
        assert heights[1] == pytest.approx(heights[0] * 2, rel=0.05)
        assert heights[2] == pytest.approx(heights[0] * 3, rel=0.05)

    bool_rows = [
        {"x": True, "v": 1},
        {"x": False, "v": 2},
        {"x": True, "v": 3},
    ]
    with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": bool_rows, "x": "x", "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert len(_rects(body)) == 3

    skipped_rows = [
        {"x": None, "v": 9},
        {"x": "A", "v": 1},
        {"x": float("nan"), "v": 9},
        {"x": "B", "v": 2},
        {"x": float("inf"), "v": 9},
    ]
    with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": skipped_rows, "x": "x", "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        rects = _rects(body)
        assert len(rects) == 2
        assert rects[1]["height"] == pytest.approx(rects[0]["height"] * 2, rel=0.05)


@pytest.mark.spec("TEST-UICHART-002")
def test_line_and_area_x_scales_linear_categorical_and_split() -> None:
    for component in (ui_headless.LineChart, ui_headless.AreaChart):
        numeric_rows = [
            {"x": 0, "v": 1},
            {"x": 10, "v": 2},
            {"x": 30, "v": 3},
        ]
        with TestRenderer.render(_page_for(component, {"data": numeric_rows, "x": "x", "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            points = _series_points(body)
            xs = _distinct_sorted([point[0] for point in points])
            assert len(xs) == 3
            gap1 = xs[1] - xs[0]
            gap2 = xs[2] - xs[1]
            assert gap1 > 0
            assert gap2 == pytest.approx(gap1 * 2, rel=0.05)

        categorical_rows = [
            {"x": "a", "v": 1},
            {"x": "b", "v": 2},
            {"x": "c", "v": 3},
        ]
        with TestRenderer.render(_page_for(component, {"data": categorical_rows, "x": "x", "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            points = _series_points(body)
            xs = _distinct_sorted([point[0] for point in points])
            assert len(xs) == 3
            gap1 = xs[1] - xs[0]
            gap2 = xs[2] - xs[1]
            assert gap1 > 0
            assert gap2 == pytest.approx(gap1, rel=0.05)

        mixed_rows = [
            {"x": 0, "v": 1},
            {"x": 1, "v": 2},
            {"x": float("nan"), "v": 3},
            {"x": 3, "v": 4},
            {"x": 4, "v": 5},
        ]
        with TestRenderer.render(_page_for(component, {"data": mixed_rows, "x": "x", "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "ready"
            assert _segment_count(body) == 2

        none_rows = [
            {"x": "a", "v": 1},
            {"x": "b", "v": 2},
            {"x": None, "v": 3},
            {"x": "d", "v": 4},
            {"x": "e", "v": 5},
        ]
        with TestRenderer.render(_page_for(component, {"data": none_rows, "x": "x", "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "ready"
            assert _segment_count(body) == 2


@pytest.mark.spec("TEST-UICHART-002")
def test_scatter_chart_numeric_only_explicit_x() -> None:
    rows = [
        {"x": "a", "v": 10},
        {"x": 1, "v": 20},
        {"x": True, "v": 30},
        {"x": None, "v": 40},
        {"x": float("nan"), "v": 50},
        {"x": 3, "v": 60},
        {"x": float("inf"), "v": 70},
    ]
    with TestRenderer.render(_page_for(ui_headless.ScatterChart, {"data": rows, "x": "x", "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        circles = _circles(body)
        assert len(circles) == 2
        assert circles[0]["cy"] > circles[1]["cy"]

    omitted_rows = [{"x": "a", "v": 1}, {"x": True, "v": 2}, {"x": None, "v": 3}]
    with TestRenderer.render(_page_for(ui_headless.ScatterChart, {"data": omitted_rows, "x": "x", "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "empty"
        assert _svg(body) is None

    non_finite_rows = [{"x": float("inf"), "v": 1}, {"x": float("nan"), "v": 2}]
    with TestRenderer.render(
        _page_for(ui_headless.ScatterChart, {"data": non_finite_rows, "x": "x", "y": "v"})
    ) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "empty"
        assert _svg(body) is None


@pytest.mark.spec("TEST-UICHART-002")
def test_charts_data_states_omit_svg_and_ready_svg_shape() -> None:
    rows = [{"v": 1}, {"v": 2}]
    for _label, component in _components():
        loading_qr, _loading_calls = _make_query_result(data=None, state=AsyncState.LOADING)
        with TestRenderer.render(_page_for(component, {"data": loading_qr, "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "loading"
            assert _svg(body) is None

        error_qr, _error_calls = _make_query_result(data=None, error=RuntimeError("boom"), state=AsyncState.ERROR)
        with TestRenderer.render(_page_for(component, {"data": error_qr, "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "error"
            assert _svg(body) is None

        with TestRenderer.render(_page_for(component, {"data": [], "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "empty"
            assert _svg(body) is None

        with TestRenderer.render(_page_for(component, {"data": rows, "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "ready"
            svg = _svg(body)
            assert svg is not None
            assert svg.getAttribute("role") == "group"
            parts = (svg.getAttribute("viewBox") or "").split()
            assert len(parts) == 4
            numbers = [float(part) for part in parts]
            assert all(math.isfinite(value) for value in numbers)
            assert numbers[2] > 0
            assert numbers[3] > 0


@pytest.mark.spec("TEST-UICHART-002")
def test_headless_charts_emit_zero_color_attributes() -> None:
    rows = _nine_series_rows()
    expected_wrap = ["0", "1", "2", "3", "4", "5", "6", "7", "0"]
    for chart_name, _kebab, _fallback in _CHARTS:
        component = getattr(ui_headless, chart_name)
        with TestRenderer.render(_page_for(component, {"data": rows})) as result:
            body = result.body_node
            assert body is not None
            assert _series_indices(body) == (
                [str(i) for i in range(8)] if chart_name == "ScatterChart" else expected_wrap
            )
            root = _root(body)
            for node in _find_all(root, lambda n: True):
                assert node.getAttribute("style") is None
                for attr_name in ("fill", "stroke", "color"):
                    value = node.getAttribute(attr_name)
                    if value is not None:
                        assert value in ("none", ""), f"{chart_name} {attr_name}={value!r}"


@pytest.mark.spec("TEST-UICHART-002")
def test_themed_charts_use_themed_classes_and_chart_token_css() -> None:
    rows = _nine_series_rows()
    expected_wrap = ["0", "1", "2", "3", "4", "5", "6", "7", "0"]
    for chart_name, kebab, _fallback in _CHARTS:
        component = getattr(ui_components, chart_name)
        with TestRenderer.render(_page_for(component, {"data": rows})) as result:
            body = result.body_node
            assert body is not None
            root = _root(body)
            assert f"webcompy-{kebab}" in (root.getAttribute("class") or "").split()
            assert _series_indices(body) == (
                [str(i) for i in range(8)] if chart_name == "ScatterChart" else expected_wrap
            )

    css_path = Path(__file__).resolve().parents[3] / "packages/webcompy/src/webcompy/ui/_styles/primitives.css"
    css = css_path.read_text(encoding="utf-8")
    for i in range(8):
        assert f'[data-series-index="{i}"]' in css
        assert f"var(--color-chart-{i + 1})" in css


@pytest.mark.spec("TEST-UICHART-002")
def test_bar_and_area_zero_anchoring_for_nonconstant_domains() -> None:
    positive_rows = [{"v": 5}, {"v": 10}]
    with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": positive_rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        rects = _rects(body)
        assert len(rects) == 2
        assert rects[1]["height"] == pytest.approx(rects[0]["height"] * 2, rel=0.05)
        baselines = [rect["y"] + rect["height"] for rect in rects]
        assert baselines[1] == pytest.approx(baselines[0], abs=_tol(body))

    negative_rows = [{"v": -10}, {"v": -5}]
    with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": negative_rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        rects = _rects(body)
        assert len(rects) == 2
        assert rects[0]["height"] == pytest.approx(rects[1]["height"] * 2, rel=0.05)
        assert rects[0]["y"] == pytest.approx(rects[1]["y"], abs=_tol(body))
        assert all(rect["height"] >= 0 for rect in rects)

    with TestRenderer.render(_page_for(ui_headless.AreaChart, {"data": positive_rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        points = _series_points(body)
        baseline = max(point[1] for point in points)
        levels = _distinct_sorted([point[1] for point in points if point[1] < baseline - 0.01])
        assert len(levels) == 2
        distances = sorted(baseline - level for level in levels)
        assert distances[1] == pytest.approx(distances[0] * 2, rel=0.05)

    with TestRenderer.render(_page_for(ui_headless.AreaChart, {"data": negative_rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        points = _series_points(body)
        zero_line = min(point[1] for point in points)
        levels = _distinct_sorted([point[1] for point in points if point[1] > zero_line + 0.01])
        assert len(levels) == 2
        distances = sorted(level - zero_line for level in levels)
        assert distances[1] == pytest.approx(distances[0] * 2, rel=0.05)


@pytest.mark.spec("TEST-UICHART-002")
def test_charts_degenerate_domain_bounds() -> None:
    def line_ys(rows: list[dict[str, Any]]) -> tuple[list[float], float]:
        with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": rows, "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            points = _series_points(body)
            return [point[1] for point in points], _tol(body)

    reference_ys, tol = line_ys([{"v": 4}, {"v": 6}])
    top = min(reference_ys)
    bottom = max(reference_ys)
    midpoint = (top + bottom) / 2

    constant_ys, _tol_a = line_ys([{"v": 5}, {"v": 5}])
    assert len(constant_ys) == 2
    assert all(value == pytest.approx(midpoint, abs=tol) for value in constant_ys)

    negative_ys, _tol_b = line_ys([{"v": -5}, {"v": -5}])
    assert all(value == pytest.approx(midpoint, abs=tol) for value in negative_ys)

    zero_ys, _tol_c = line_ys([{"v": 0}, {"v": 0}])
    assert all(value == pytest.approx(bottom, abs=tol) for value in zero_ys)

    for component in (ui_headless.LineChart, ui_headless.AreaChart):
        reference_rows = [{"x": 0, "v": 1}, {"x": 14, "v": 2}]
        with TestRenderer.render(_page_for(component, {"data": reference_rows, "x": "x", "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            ref_points = _series_points(body)
            ref_xs = _distinct_sorted([point[0] for point in ref_points])
            x_midpoint = (ref_xs[0] + ref_xs[-1]) / 2
            x_tol = _tol(body)
        constant_x_rows = [{"x": 7, "v": 1}, {"x": 7, "v": 2}]
        with TestRenderer.render(_page_for(component, {"data": constant_x_rows, "x": "x", "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            points = _series_points(body)
            xs = _distinct_sorted([point[0] for point in points])
            assert len(xs) == 1
            assert xs[0] == pytest.approx(x_midpoint, abs=x_tol)

    def bar_height(rows: list[dict[str, Any]]) -> float:
        with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": rows, "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            rects = _rects(body)
            assert rects
            return rects[0]["height"]

    full_height = bar_height([{"v": 10}, {"v": 0}])
    assert full_height > 0
    assert bar_height([{"v": 5}]) == pytest.approx(full_height * 5 / 6, rel=0.05)
    assert bar_height([{"v": 5}, {"v": 5}]) == pytest.approx(full_height * 5 / 6, rel=0.05)
    assert bar_height([{"v": -5}, {"v": -5}]) == pytest.approx(full_height * 5 / 6, rel=0.05)
    assert bar_height([{"v": 0}, {"v": 0}]) == pytest.approx(0.0, abs=max(1.0, full_height * 0.01))

    scatter_rows = [{"x": 0, "v": 5}, {"x": 1, "v": 5}]
    with TestRenderer.render(_page_for(ui_headless.ScatterChart, {"data": scatter_rows, "x": "x", "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        circles = _circles(body)
        assert len(circles) == 2
        assert all(c["cy"] == pytest.approx(midpoint, abs=tol) for c in circles)

    scatter_x_rows = [{"x": 7, "v": 1}, {"x": 7, "v": 3}]
    with TestRenderer.render(
        _page_for(ui_headless.ScatterChart, {"data": scatter_x_rows, "x": "x", "y": "v"})
    ) as result:
        body = result.body_node
        assert body is not None
        circles = _circles(body)
        assert len(circles) == 2
        assert circles[0]["cx"] == pytest.approx(circles[1]["cx"], abs=_tol(body))
        assert circles[0]["cx"] > 0


@pytest.mark.spec("TEST-UICHART-002")
def test_charts_negative_bars_and_non_finite_handling() -> None:
    rows = [{"v": -5}, {"v": 5}, {"v": -10}]
    with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        rects = _rects(body)
        assert len(rects) == 3
        assert all(rect["height"] >= 0 for rect in rects)
        zero_line = rects[1]["y"] + rects[1]["height"]
        assert rects[0]["y"] == pytest.approx(zero_line, abs=_tol(body))
        assert rects[2]["y"] == pytest.approx(zero_line, abs=_tol(body))

    split_rows = [
        {"v": 1},
        {"v": 2},
        {"v": float("nan")},
        {"v": 4},
        {"v": 5},
    ]
    for component in (ui_headless.LineChart, ui_headless.AreaChart):
        with TestRenderer.render(_page_for(component, {"data": split_rows, "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "ready"
            assert _segment_count(body) == 2
            for path in _paths(body):
                assert "nan" not in str(path["d"]).lower()
                assert "inf" not in str(path["d"]).lower()
                assert all(math.isfinite(coord) for point in path["points"] for coord in point)

    omit_rows = [
        {"v": 1},
        {"v": float("nan")},
        {"v": 3},
        {"v": float("inf")},
        {"v": float("-inf")},
        {"v": 5},
    ]
    with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": omit_rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert len(_rects(body)) == 3

    with TestRenderer.render(_page_for(ui_headless.ScatterChart, {"data": omit_rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert len(_circles(body)) == 3

    huge_rows = [{"v": 1}, {"v": 10**400}, {"v": 3}]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": huge_rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        assert _segment_count(body) == 2

    with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": huge_rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert len(_rects(body)) == 2

    with TestRenderer.render(_page_for(ui_headless.ScatterChart, {"data": huge_rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert len(_circles(body)) == 2

    all_non_finite = [{"v": float("nan")}, {"v": float("inf")}]
    for _label, component in _components():
        with TestRenderer.render(_page_for(component, {"data": all_non_finite, "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "empty"
            assert _svg(body) is None


@pytest.mark.spec("TEST-UICHART-002")
def test_charts_cls_hooks_append_after_defaults_and_legacy_rejected() -> None:
    rows = [{"a": 1, "b": 2}, {"a": 3, "b": 4}]
    for chart_name, kebab, _fallback in _CHARTS:
        for namespace, prefix in ((ui_headless, "webcompy-headless-"), (ui_components, "webcompy-")):
            component = getattr(namespace, chart_name)
            props = {
                "data": rows,
                "legend": True,
                "cls": "my-root",
                "cls_svg": "my-svg",
                "cls_legend": "my-legend",
                "cls_tooltip": "my-tooltip",
            }
            with TestRenderer.render(_page_for(component, props)) as result:
                body = result.body_node
                assert body is not None
                root = _root(body)
                root_tokens = (root.getAttribute("class") or "").split()
                default_root = f"{prefix}{kebab}"
                assert default_root in root_tokens
                assert "my-root" in root_tokens
                assert root_tokens.index(default_root) < root_tokens.index("my-root")

                svg = _svg(body)
                assert svg is not None
                svg_tokens = (svg.getAttribute("class") or "").split()
                assert "my-svg" in svg_tokens
                svg_defaults = [token for token in svg_tokens if "svg" in token and token != "my-svg"]
                assert svg_defaults
                assert svg_tokens.index(svg_defaults[0]) < svg_tokens.index("my-svg")

                legend = _legend_node(body)
                assert legend is not None
                legend_tokens = (legend.getAttribute("class") or "").split()
                assert "my-legend" in legend_tokens
                legend_defaults = [token for token in legend_tokens if "legend" in token and token != "my-legend"]
                assert legend_defaults
                assert legend_tokens.index(legend_defaults[0]) < legend_tokens.index("my-legend")

                tooltip_nodes = [
                    node
                    for node in _find_all(body, lambda n: True)
                    if "my-tooltip" in (node.getAttribute("class") or "").split()
                ]
                assert tooltip_nodes, "expected a tooltip region carrying cls_tooltip"
                tooltip_tokens = (tooltip_nodes[0].getAttribute("class") or "").split()
                tooltip_defaults = [token for token in tooltip_tokens if "tooltip" in token and token != "my-tooltip"]
                assert tooltip_defaults
                assert tooltip_tokens.index(tooltip_defaults[0]) < tooltip_tokens.index("my-tooltip")

    for _label, component in _components():
        for legacy_key in ("class_name", "class_custom"):
            bad_props = {"data": rows, legacy_key: "legacy"}
            with pytest.raises(TypeError, match=legacy_key), TestRenderer.render(_page_for(component, bad_props)):
                pass


@pytest.mark.spec("TEST-UICHART-003")
def test_chart_markers_are_focusable_with_descriptive_labels() -> None:
    rows = [{"x": "Jan", "v": 10}, {"x": "Feb", "v": 20}]
    scatter_rows = [{"x": 1, "v": 10}, {"x": 2, "v": 20}]
    cases = [
        (ui_headless.LineChart, "circle", rows),
        (ui_headless.AreaChart, "circle", rows),
        (ui_headless.ScatterChart, "circle", scatter_rows),
        (ui_headless.BarChart, "rect", rows),
    ]
    for component, tag, case_rows in cases:
        rows = case_rows
        with TestRenderer.render(_page_for(component, {"data": rows, "x": "x", "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            markers = _chart_markers(body, tag)
            assert markers
            labels: list[str] = []
            for marker in markers:
                label = marker.getAttribute("aria-label")
                assert marker.getAttribute("tabindex") == "0"
                assert label
                assert "v" in label
                labels.append(label)
            assert any("10" in label for label in labels)
            assert any("20" in label for label in labels)


@pytest.mark.spec("TEST-UICHART-003")
def test_chart_focus_and_blur_toggle_tooltip_linkage() -> None:
    rows = [{"x": "A", "v": 10}, {"x": "B", "v": 20}, {"x": "C", "v": 30}]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": rows, "x": "x", "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        _assert_no_tooltip(body)

        _dispatch_on(_chart_markers(body, "circle")[0], "focus")
        markers = _chart_markers(body, "circle")
        _assert_tooltip_open(body, markers[0], series="v", x_text="A", y_text="10")
        assert markers[1].getAttribute("aria-describedby") is None
        assert markers[2].getAttribute("aria-describedby") is None

        _dispatch_on(_chart_markers(body, "circle")[0], "blur")
        _assert_no_tooltip(body)


@pytest.mark.spec("TEST-UICHART-003")
def test_chart_mouseenter_and_mouseleave_toggle_tooltip_linkage() -> None:
    rows = [{"x": "A", "v": 10}, {"x": "B", "v": 20}, {"x": "C", "v": 30}]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": rows, "x": "x", "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        _assert_no_tooltip(body)

        _dispatch_on(_chart_markers(body, "circle")[1], "mouseenter")
        markers = _chart_markers(body, "circle")
        _assert_tooltip_open(body, markers[1], series="v", x_text="B", y_text="20")
        assert markers[0].getAttribute("aria-describedby") is None

        _dispatch_on(_chart_markers(body, "circle")[1], "mouseleave")
        _assert_no_tooltip(body)


@pytest.mark.spec("TEST-UICHART-003")
def test_chart_hover_only_escape_on_document_capture_dismisses_tooltip() -> None:
    rows = [{"x": "A", "v": 10}, {"x": "B", "v": 20}]
    holder: dict[str, Any] = {}
    page = _tooltip_page(ui_headless.LineChart, {"data": rows, "x": "x", "y": "v"}, holder)
    with TestRenderer.render(page) as result:
        body = result.body_node
        assert body is not None
        recording = holder["recording"]

        _dispatch_on(_chart_markers(body, "circle")[0], "mouseenter")
        _flush(holder, result)
        _assert_tooltip_open(body, _chart_markers(body, "circle")[0], series="v", x_text="A", y_text="10")
        assert len(_active_keydown_records(recording)) == 1
        assert len(_keydown_registrations(recording)) == 1

        spy = _SpyKeydownEvent("Escape")
        _dispatch_document_keydown(recording, spy)
        _flush(holder, result)
        assert spy.propagation_stopped is True
        _assert_no_tooltip(body)
        assert _active_keydown_records(recording) == []


@pytest.mark.spec("TEST-UICHART-003")
def test_chart_focused_escape_on_marker_dismisses_tooltip() -> None:
    rows = [{"x": "A", "v": 10}, {"x": "B", "v": 20}]
    holder: dict[str, Any] = {}
    page = _tooltip_page(ui_headless.LineChart, {"data": rows, "x": "x", "y": "v"}, holder)
    with TestRenderer.render(page) as result:
        body = result.body_node
        assert body is not None
        recording = holder["recording"]

        _dispatch_on(_chart_markers(body, "circle")[0], "focus")
        _flush(holder, result)
        _assert_tooltip_open(body, _chart_markers(body, "circle")[0], series="v", x_text="A", y_text="10")
        assert len(_active_keydown_records(recording)) == 1

        spy = _SpyKeydownEvent("Escape")
        _chart_markers(body, "circle")[0].dispatchEvent(spy)
        _flush(holder, result)
        assert spy.propagation_stopped is True
        _assert_no_tooltip(body)
        assert _active_keydown_records(recording) == []


@pytest.mark.spec("TEST-UICHART-003")
def test_chart_direct_marker_switch_keeps_single_document_listener() -> None:
    rows = [{"x": "A", "v": 10}, {"x": "B", "v": 20}, {"x": "C", "v": 30}]
    holder: dict[str, Any] = {}
    page = _tooltip_page(ui_headless.LineChart, {"data": rows, "x": "x", "y": "v"}, holder)
    with TestRenderer.render(page) as result:
        body = result.body_node
        assert body is not None
        recording = holder["recording"]

        _dispatch_on(_chart_markers(body, "circle")[0], "mouseenter")
        _flush(holder, result)
        _assert_tooltip_open(body, _chart_markers(body, "circle")[0], series="v", x_text="A", y_text="10")
        assert len(_active_keydown_records(recording)) == 1
        assert len(_keydown_registrations(recording)) == 1

        _dispatch_on(_chart_markers(body, "circle")[1], "mouseenter")
        _flush(holder, result)
        markers = _chart_markers(body, "circle")
        _assert_tooltip_open(body, markers[1], series="v", x_text="B", y_text="20")
        assert markers[0].getAttribute("aria-describedby") is None
        assert len(_active_keydown_records(recording)) == 1
        assert len(_keydown_registrations(recording)) == 1


@pytest.mark.spec("TEST-UICHART-003")
def test_chart_tooltip_clears_when_leaving_ready_states() -> None:
    rows = [{"x": "A", "v": 10}, {"x": "B", "v": 20}]

    def _to_loading(query_result: Any) -> None:
        query_result.is_loading.value = True

    def _to_error(query_result: Any) -> None:
        query_result.error.value = RuntimeError("boom")

    def _to_empty(query_result: Any) -> None:
        query_result.data.value = []

    cases = [
        ("loading", _to_loading),
        ("error", _to_error),
        ("empty", _to_empty),
    ]
    for expected_state, apply_transition in cases:
        fake_qr, _calls = _make_fake_query_result(data=rows)
        holder: dict[str, Any] = {}
        page = _tooltip_page(ui_headless.LineChart, {"data": fake_qr, "x": "x", "y": "v"}, holder)
        with TestRenderer.render(page) as result:
            body = result.body_node
            assert body is not None
            recording = holder["recording"]
            assert _root(body).getAttribute("data-state") == "ready"

            _dispatch_on(_chart_markers(body, "circle")[0], "mouseenter")
            _flush(holder, result)
            _assert_tooltip_open(body, _chart_markers(body, "circle")[0], series="v", x_text="A", y_text="10")
            assert len(_active_keydown_records(recording)) == 1

            apply_transition(fake_qr)
            _flush(holder, result)
            assert _root(body).getAttribute("data-state") == expected_state
            assert _tooltips(body) == []
            for marker in _chart_markers(body, "circle"):
                assert marker.getAttribute("aria-describedby") is None
            assert _active_keydown_records(recording) == []

            spy = _SpyKeydownEvent("Escape")
            _dispatch_document_keydown(recording, spy)
            assert spy.propagation_stopped is False


@pytest.mark.spec("TEST-UICHART-003")
def test_chart_tooltip_clears_on_dataset_update_while_ready() -> None:
    rows_signal: Signal[Any] = Signal([{"x": "A", "v": 10}, {"x": "B", "v": 20}])
    holder: dict[str, Any] = {}
    page = _tooltip_page(ui_headless.LineChart, {"data": rows_signal, "x": "x", "y": "v"}, holder)
    with TestRenderer.render(page) as result:
        body = result.body_node
        assert body is not None
        recording = holder["recording"]

        _dispatch_on(_chart_markers(body, "circle")[0], "mouseenter")
        _flush(holder, result)
        _assert_tooltip_open(body, _chart_markers(body, "circle")[0], series="v", x_text="A", y_text="10")
        assert len(_active_keydown_records(recording)) == 1

        rows_signal.value = [{"x": "A", "v": 99}, {"x": "B", "v": 88}]
        _flush(holder, result)
        assert _root(body).getAttribute("data-state") == "ready"
        _assert_no_tooltip(body)
        assert _active_keydown_records(recording) == []

        spy = _SpyKeydownEvent("Escape")
        _dispatch_document_keydown(recording, spy)
        assert spy.propagation_stopped is False


@pytest.mark.spec("TEST-UICHART-003")
def test_chart_unmount_via_switch_removes_document_listener() -> None:
    rows = [{"x": "A", "v": 10}, {"x": "B", "v": 20}]
    show_signal: Signal[bool] = Signal(True)
    holder: dict[str, Any] = {}

    @define_component(custom_element_name=_next_name("acc-uichart-tooltip-wrapper"))
    def Wrapper(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        root_dom_port = inject(DOM_PORT_KEY)
        recording = _RecordingDOMPort(root_dom_port)
        holder["recording"] = recording
        provide(DOM_PORT_KEY, recording)
        return ui_headless.LineChart({"data": rows, "x": "x", "y": "v"})

    @define_component(custom_element_name=_next_name("acc-uichart-tooltip-host"))
    def Page(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return switch(
            {"case": show_signal, "generator": lambda: Wrapper(None)},
            default=lambda: div(),
        )

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        recording = holder["recording"]
        assert _root(body).getAttribute("data-state") == "ready"

        _dispatch_on(_chart_markers(body, "circle")[0], "mouseenter")
        _flush(holder, result)
        _assert_tooltip_open(body, _chart_markers(body, "circle")[0], series="v", x_text="A", y_text="10")
        assert len(_active_keydown_records(recording)) == 1

        show_signal.value = False
        _flush(holder, result)
        assert _active_keydown_records(recording) == []
        assert [node for node in _find_all(body, lambda n: n.getAttribute("data-state") is not None)] == []

        spy = _SpyKeydownEvent("Escape")
        _dispatch_document_keydown(recording, spy)
        assert spy.propagation_stopped is False


@pytest.mark.spec("TEST-UICHART-003")
def test_chart_closed_tooltip_escape_propagates() -> None:
    rows = [{"x": "A", "v": 10}, {"x": "B", "v": 20}]
    holder: dict[str, Any] = {}
    page = _tooltip_page(ui_headless.LineChart, {"data": rows, "x": "x", "y": "v"}, holder)
    with TestRenderer.render(page) as result:
        body = result.body_node
        assert body is not None
        recording = holder["recording"]
        _assert_no_tooltip(body)

        spy = _SpyKeydownEvent("Escape")
        _chart_markers(body, "circle")[0].dispatchEvent(spy)
        _flush(holder, result)
        assert spy.propagation_stopped is False
        _assert_no_tooltip(body)
        assert _active_keydown_records(recording) == []

        _dispatch_on(_chart_markers(body, "circle")[0], "mouseenter")
        _flush(holder, result)
        _assert_tooltip_open(body, _chart_markers(body, "circle")[0], series="v", x_text="A", y_text="10")
        _dispatch_on(_chart_markers(body, "circle")[0], "mouseleave")
        _flush(holder, result)
        _assert_no_tooltip(body)
        assert _active_keydown_records(recording) == []

        document_spy = _SpyKeydownEvent("Escape")
        _dispatch_document_keydown(recording, document_spy)
        assert document_spy.propagation_stopped is False


@pytest.mark.spec("TEST-UICHART-003")
def test_chart_ssr_omits_tooltip_role_and_describedby() -> None:
    rows = [{"x": "A", "v": 10}, {"x": "B", "v": 20}]

    @define_component(custom_element_name=_next_name("acc-uichart-tooltip-ssr"))
    def Page(_context: ComponentContext[None]) -> Any:
        return ui_headless.LineChart({"data": rows, "x": "x", "y": "v"})

    html_text = _render_ssr_html(Page)
    markup = re.sub(r"<script\b[^>]*>.*?</script>", "", html_text, flags=re.DOTALL)
    assert "<svg" in markup
    assert 'role="tooltip"' not in markup
    assert "aria-describedby" not in markup
