"""Acceptance tests for the SVG chart components (public APIs only)."""

from __future__ import annotations

import contextlib
import math
import re
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast, get_type_hints

import pytest

import webcompy.ui as ui
import webcompy.ui.components as ui_components
import webcompy.ui.headless as ui_headless
from webcompy.aio import AsyncState
from webcompy.components import ComponentContext, define_component
from webcompy.data import QueryResult
from webcompy.di import DIScope, inject, provide
from webcompy.elements import div, switch
from webcompy.ports import (
    ASYNC_SCHEDULER_PORT_KEY,
    BLOB_URL_PORT_KEY,
    DOM_PORT_KEY,
    DOWNLOAD_PORT_KEY,
    HOST_PORT_KEY,
)
from webcompy.signal import Signal
from webcompy_testing import (
    FakeBlobUrlPort,
    FakeBrowserHostPort,
    FakeDownloadPort,
    TestRenderer,
    VirtualDOMEvent,
    create_test_app,
    render_app_html,
    run_sync,
)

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


class _QueuingHostPort(FakeBrowserHostPort):
    """Fake host port that defers macro tasks until flushed."""

    def __init__(self) -> None:
        super().__init__()
        self.tasks: list[Any] = []

    def schedule_macro_task(self, callback: Any) -> None:
        self.tasks.append(callback)

    def flush(self) -> None:
        while self.tasks:
            callback = self.tasks.pop(0)
            callback()


class _CountingBlobUrlPort(FakeBlobUrlPort):
    """Fake blob URL port counting ``create_object_url`` calls."""

    def __init__(self) -> None:
        super().__init__()
        self.create_calls = 0

    def create_object_url(
        self,
        data: bytes | bytearray | memoryview,
        mime_type: str = "application/octet-stream",
    ) -> str:
        self.create_calls += 1
        return super().create_object_url(data, mime_type)


_INVALID_MEDIA_URLS = [
    "",
    "   ",
    " https://example.com",
    "//evil.example/x",
    r" /\evil.example/x",
    r"/ \evil.example/x",
    r" \evil.example/x",
    r"\evil.example/x",
    r"\\evil.example/x",
    r"/\evil.example/x",
    r"\/evil.example/x",
    "ht tp://example.com/a.mp3",
    "java script:1",
    "http:foo",
    "https:foo",
    "http://",
    "https://",
    "http: //evil.com",
    "https: //evil.com",
    "http:/ /evil.com",
    "https:/ /evil.com",
    "https: / /evil.com",
    "http://\u00a0evil.com",
    "http://evil .com",
    "blob:",
    "blob: ",
    "blob://",
    "blob:// ",
    "blob://\u00a0",
    "blob:// /",
    "blob: /",
    "blob:///",
    "blob:?",
    "blob:#",
    "blob:\u00a0",
    "java\tscript:1",
    "/media/clip\x00.mp3",
    "https://example.com/a\nb",
    "\x7fjavascript:1",
    "vbscript:1",
    "data:text/html,x",
    "file:///etc/passwd",
]


def _media_scope(blob_port: Any, download_port: Any) -> DIScope:
    scope = DIScope()
    scope.provide(BLOB_URL_PORT_KEY, blob_port)
    scope.provide(DOWNLOAD_PORT_KEY, download_port)
    return scope


@contextlib.contextmanager
def _rendered_media(
    component: Any,
    props: dict[str, Any],
    blob_port: Any,
    download_port: Any,
    holder: Any = None,
) -> Any:
    with TestRenderer.render(
        _page_for(component, props, holder=holder),
        parent_scope=_media_scope(blob_port, download_port),
    ) as result:
        yield result


@contextlib.contextmanager
def _media_captured_render(page: Any, blob_port: Any, download_port: Any) -> Any:
    errors: list[Exception] = []

    @define_component(custom_element_name=_next_name("acc-uichart-media-empty-root"))
    def EmptyRoot(_context: ComponentContext[None]) -> Any:
        return div()

    app = create_test_app(root_component=EmptyRoot, on_error=errors.append)
    ctx = app.create_render_context("/")
    parent_scope = DIScope(parent=ctx.di_scope)
    parent_scope.provide(BLOB_URL_PORT_KEY, blob_port)
    parent_scope.provide(DOWNLOAD_PORT_KEY, download_port)
    try:
        with TestRenderer.render(page, parent_scope=parent_scope) as result:
            yield result, errors
    finally:
        ctx.dispose()


def _switch_media_page(
    component: Any,
    props: dict[str, Any],
    holder: dict[str, Any],
    queued_host: Any,
    show_signal: Any,
) -> Any:
    @define_component(custom_element_name=_next_name("acc-uichart-media-wrapper"))
    def Wrapper(
        _context: ComponentContext[None],
        _component: Any = component,
        _props: Any = props,
        _host: Any = queued_host,
    ) -> Any:
        provide(HOST_PORT_KEY, _host)
        return _component(_props)

    @define_component(custom_element_name=_next_name("acc-uichart-media-host"))
    def Page(
        _context: ComponentContext[None],
        _show: Any = show_signal,
        _holder: Any = holder,
    ) -> Any:
        _holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return switch(
            {"case": _show, "generator": lambda: Wrapper(None)},
            default=lambda: div(),
        )

    return Page


def _media_node(body: Any, tag: str) -> Any:
    nodes = _by_tag(body, tag)
    assert len(nodes) == 1, f"expected exactly one <{tag}> element, found {len(nodes)}"
    return nodes[0]


def _has_attr(node: Any, name: str) -> bool:
    return node.getAttribute(name) is not None


def _button_by_label(body: Any, label: str) -> Any:
    for node in _by_tag(body, "button"):
        if (node.textContent or "").strip() == label:
            return node
    return None


def _download_button(body: Any, label: str) -> Any:
    button = _button_by_label(body, label)
    assert button is not None, f"expected a {label!r} button"
    assert button.getAttribute("type") == "button"
    return button


def _base_blob_url(src_attr: str) -> str:
    return src_attr.split("#", 1)[0]


def _media_tag_markup(html_text: str, tag: str) -> str:
    cleaned = re.sub(r"<script\b[^>]*>.*?</script>", "", html_text, flags=re.DOTALL)
    match = re.search(rf"<{tag}\b[^>]*>", cleaned)
    assert match is not None, f"expected a <{tag}> element in SSR markup"
    return match.group(0)


def _assert_no_data_state(body: Any) -> None:
    offenders = [node for node in _find_all(body, lambda n: n.getAttribute("data-state") is not None)]
    assert offenders == []


def _assert_media_playback_attrs(component: Any, tag: str, url: str) -> None:
    with TestRenderer.render(_page_for(component, {"src": url})) as result:
        body = result.body_node
        assert body is not None
        _assert_no_data_state(body)
        node = _media_node(body, tag)
        assert node.getAttribute("src") == url
        assert _has_attr(node, "controls")
        assert not _has_attr(node, "autoplay")
        assert not _has_attr(node, "loop")
        assert not _has_attr(node, "muted")
        assert node.getAttribute("aria-label") is None

    with TestRenderer.render(_page_for(component, {"src": url, "controls": False})) as result:
        body = result.body_node
        assert body is not None
        node = _media_node(body, tag)
        assert not _has_attr(node, "controls")

    with TestRenderer.render(
        _page_for(component, {"src": url, "autoplay": True, "loop": True, "muted": True})
    ) as result:
        body = result.body_node
        assert body is not None
        node = _media_node(body, tag)
        assert _has_attr(node, "controls")
        assert _has_attr(node, "autoplay")
        assert _has_attr(node, "loop")
        assert _has_attr(node, "muted")

    with TestRenderer.render(_page_for(component, {"src": url, "aria_label": "Podcast theme"})) as result:
        body = result.body_node
        assert body is not None
        node = _media_node(body, tag)
        assert node.getAttribute("aria-label") == "Podcast theme"

    with TestRenderer.render(_page_for(component, {"src": url, "aria_label": None})) as result:
        body = result.body_node
        assert body is not None
        node = _media_node(body, tag)
        assert node.getAttribute("aria-label") is None


def _assert_start_time_url_fragments(component: Any, tag: str, cases: list[tuple[Any, str]]) -> None:
    base_url = "https://example.com/clip#old"
    for start_time, expected_fragment in cases:
        props: dict[str, Any] = {"src": base_url, "start_time": start_time}
        with TestRenderer.render(_page_for(component, props)) as result:
            body = result.body_node
            assert body is not None
            node = _media_node(body, tag)
            assert node.getAttribute("src") == f"https://example.com/clip{expected_fragment}"


def _assert_none_src_omitted(component: Any, tag: str) -> None:
    omitted_cases: list[dict[str, Any]] = [
        {},
        {"src": None},
        {"src": Signal[Any](None)},
        {"src": None, "start_time": 60},
        {"start_time": 60},
    ]
    for props in omitted_cases:
        with TestRenderer.render(_page_for(component, props)) as result:
            body = result.body_node
            assert body is not None
            node = _media_node(body, tag)
            assert node.getAttribute("src") is None
            assert _has_attr(node, "controls")

    if tag == "video":
        with TestRenderer.render(_page_for(component, {"src": None, "poster": None})) as result:
            body = result.body_node
            assert body is not None
            assert _media_node(body, tag).getAttribute("poster") is None

    src_signal: Signal[Any] = Signal(b"v1")
    holder: dict[str, Any] = {}
    with TestRenderer.render(_page_for(component, {"src": src_signal}, holder=holder)) as result:
        body = result.body_node
        assert body is not None
        assert _media_node(body, tag).getAttribute("src") is not None
        src_signal.value = None
        _flush(holder, result)
        assert _media_node(body, tag).getAttribute("src") is None
        src_signal.value = b""
        _flush(holder, result)
        assert _media_node(body, tag).getAttribute("src") is not None

    ssr_cases: list[dict[str, Any]] = [
        {},
        {"src": None, "start_time": 60},
        {"src": b"v1", "start_time": 12.5},
    ]
    for props in ssr_cases:
        html_text = _render_ssr_html(_page_for(component, props))
        markup = _media_tag_markup(html_text, tag)
        assert "src=" not in markup
        assert 'src="None"' not in html_text
        assert "#t=" not in markup
        assert "None" not in markup


def _assert_download_matrix(
    component: Any,
    tag: str,
    label: str,
    cases: list[tuple[dict[str, Any], str, str, str]],
) -> None:
    for extra_props, expected_filename, expected_mime, expected_playback_mime in cases:
        blob_port = _CountingBlobUrlPort()
        download_port = FakeDownloadPort()
        holder: dict[str, Any] = {}
        props: dict[str, Any] = {"src": b"payload", "downloadable": True, **extra_props}
        with _rendered_media(component, props, blob_port, download_port, holder=holder) as result:
            body = result.body_node
            assert body is not None
            node = _media_node(body, tag)
            src_attr = node.getAttribute("src")
            assert src_attr is not None
            base_url = _base_blob_url(src_attr)
            assert base_url in blob_port.blobs
            assert blob_port.blobs[base_url] == (b"payload", expected_playback_mime)
            button = _download_button(body, label)
            assert not _has_attr(button, "disabled")
            _click(button)
            _flush(holder, result)
            assert len(download_port.downloads) == 1
            record = download_port.downloads[0]
            assert record.data == b"payload"
            assert record.filename == expected_filename
            assert record.mime_type == expected_mime


def _assert_live_download_latest(component: Any, tag: str, label: str) -> None:
    src_signal: Signal[Any] = Signal(b"v1")
    blob_port = _CountingBlobUrlPort()
    download_port = FakeDownloadPort()
    holder: dict[str, Any] = {}
    props: dict[str, Any] = {
        "src": src_signal,
        "downloadable": True,
        "mime_type": "audio/mpeg" if tag == "audio" else "video/mp4",
    }
    with _rendered_media(component, props, blob_port, download_port, holder=holder) as result:
        body = result.body_node
        assert body is not None
        button = _download_button(body, label)
        assert not _has_attr(button, "disabled")
        _click(button)
        _flush(holder, result)
        assert len(download_port.downloads) == 1
        assert download_port.downloads[0].data == b"v1"

        src_signal.value = b"v2"
        _flush(holder, result)
        button = _download_button(body, label)
        assert not _has_attr(button, "disabled")
        _click(button)
        _flush(holder, result)
        assert len(download_port.downloads) == 2
        assert download_port.downloads[1].data == b"v2"

        src_signal.value = None
        _flush(holder, result)
        assert _media_node(body, tag).getAttribute("src") is None
        button = _download_button(body, label)
        assert _has_attr(button, "disabled")

        src_signal.value = b""
        _flush(holder, result)
        assert _media_node(body, tag).getAttribute("src") is not None
        button = _download_button(body, label)
        assert not _has_attr(button, "disabled")
        _click(button)
        _flush(holder, result)
        assert len(download_port.downloads) == 3
        assert download_port.downloads[2].data == b""


def _assert_blob_lifecycle(component: Any, tag: str, start_time: Any, fragment: str) -> None:
    src_signal: Signal[Any] = Signal(b"v1")
    show_signal: Signal[bool] = Signal(True)
    blob_port = _CountingBlobUrlPort()
    download_port = FakeDownloadPort()
    queued_host = _QueuingHostPort()
    holder: dict[str, Any] = {}
    props: dict[str, Any] = {"src": src_signal, "start_time": start_time, "downloadable": True}
    page = _switch_media_page(component, props, holder, queued_host, show_signal)
    with TestRenderer.render(page, parent_scope=_media_scope(blob_port, download_port)) as result:
        body = result.body_node
        assert body is not None
        first_src = _media_node(body, tag).getAttribute("src")
        assert first_src is not None
        first_base = _base_blob_url(first_src)
        assert first_src == f"{first_base}{fragment}"
        assert blob_port.blobs[first_base][0] == b"v1"
        assert first_base in blob_port.active_urls

        src_signal.value = b"v2"
        _flush(holder, result)
        second_src = _media_node(body, tag).getAttribute("src")
        assert second_src is not None
        second_base = _base_blob_url(second_src)
        assert second_base != first_base
        assert second_src == f"{second_base}{fragment}"
        assert blob_port.blobs[second_base][0] == b"v2"
        assert second_base in blob_port.active_urls
        assert first_base in blob_port.active_urls
        assert first_base not in blob_port.revoked_urls
        assert queued_host.tasks

        queued_host.flush()
        assert first_base in blob_port.revoked_urls
        assert first_base not in blob_port.active_urls
        assert second_base in blob_port.active_urls

        src_signal.value = None
        _flush(holder, result)
        assert _media_node(body, tag).getAttribute("src") is None
        queued_host.flush()
        assert second_base in blob_port.revoked_urls
        assert blob_port.active_urls == set()

        src_signal.value = b"v3"
        _flush(holder, result)
        third_src = _media_node(body, tag).getAttribute("src")
        assert third_src is not None
        third_base = _base_blob_url(third_src)
        assert third_base in blob_port.active_urls

        show_signal.value = False
        _flush(holder, result)
        assert _by_tag(body, tag) == []
        assert third_base in blob_port.revoked_urls
        assert third_base not in blob_port.active_urls
        assert blob_port.active_urls == set()


@pytest.mark.spec("TEST-UICHART-004")
def test_audio_player_playback_attrs_aria_and_no_data_state() -> None:
    _assert_media_playback_attrs(ui_headless.AudioPlayer, "audio", "https://example.com/a.mp3")

    with TestRenderer.render(_page_for(ui.AudioPlayer, {"src": "https://example.com/a.mp3"})) as result:
        body = result.body_node
        assert body is not None
        node = _media_node(body, "audio")
        assert node.getAttribute("src") == "https://example.com/a.mp3"
        assert _has_attr(node, "controls")


@pytest.mark.spec("TEST-UICHART-004")
def test_audio_player_start_time_fragments() -> None:
    _assert_start_time_url_fragments(
        ui_headless.AudioPlayer,
        "audio",
        [(60, "#t=60"), (5, "#t=5"), (0, "#old"), (None, "#old"), (-0.0, "#old")],
    )

    blob_port = _CountingBlobUrlPort()
    download_port = FakeDownloadPort()
    with _rendered_media(
        ui_headless.AudioPlayer,
        {"src": b"v1", "start_time": 12.5},
        blob_port,
        download_port,
    ) as result:
        body = result.body_node
        assert body is not None
        src_attr = _media_node(body, "audio").getAttribute("src")
        assert src_attr is not None
        base_url = _base_blob_url(src_attr)
        assert src_attr == f"{base_url}#t=12.5"
        assert blob_port.blobs[base_url] == (b"v1", "audio/mpeg")

    blob_port = _CountingBlobUrlPort()
    download_port = FakeDownloadPort()
    with _rendered_media(ui_headless.AudioPlayer, {"src": b"v1"}, blob_port, download_port) as result:
        body = result.body_node
        assert body is not None
        src_attr = _media_node(body, "audio").getAttribute("src")
        assert src_attr is not None
        assert src_attr == _base_blob_url(src_attr)
        assert "#" not in src_attr


@pytest.mark.spec("TEST-UICHART-004")
def test_audio_player_none_src_omitted_in_csr_and_ssr() -> None:
    _assert_none_src_omitted(ui_headless.AudioPlayer, "audio")


@pytest.mark.spec("TEST-UICHART-004")
def test_audio_player_download_button_mime_and_filename_matrix() -> None:
    cases: list[tuple[dict[str, Any], str, str, str]] = [
        ({}, "audio.mp3", "audio/mpeg", "audio/mpeg"),
        ({"mime_type": "audio/wav", "filename": "clip"}, "clip.wav", "audio/wav", "audio/wav"),
        (
            {"mime_type": "AUDIO/OGG; codecs=opus"},
            "audio.ogg",
            "audio/ogg",
            "AUDIO/OGG; codecs=opus",
        ),
        ({"mime_type": "   "}, "audio.mp3", "audio/mpeg", "audio/mpeg"),
        ({"mime_type": "; codecs=opus"}, "audio.mp3", "audio/mpeg", "audio/mpeg"),
        ({"mime_type": "audio/x-custom", "filename": "clip."}, "clip", "audio/x-custom", "audio/x-custom"),
        ({"mime_type": "audio/x-custom"}, "audio", "audio/x-custom", "audio/x-custom"),
        ({"mime_type": "audio/mpeg", "filename": "clip."}, "clip.mp3", "audio/mpeg", "audio/mpeg"),
        ({"mime_type": "audio/mpeg", "filename": ".mp3"}, ".mp3", "audio/mpeg", "audio/mpeg"),
        ({"mime_type": "audio/mpeg", "filename": ".hidden"}, ".hidden.mp3", "audio/mpeg", "audio/mpeg"),
        ({"mime_type": "audio/mpeg", "filename": "clip.mp3."}, "clip.mp3", "audio/mpeg", "audio/mpeg"),
        ({"mime_type": "audio/mpeg", "filename": "dir/.mp3"}, "dir/.mp3", "audio/mpeg", "audio/mpeg"),
        ({"mime_type": "audio/ogg", "filename": "clip.ogg"}, "clip.ogg", "audio/ogg", "audio/ogg"),
        ({"mime_type": "audio/wav", "filename": None}, "audio.wav", "audio/wav", "audio/wav"),
    ]
    _assert_download_matrix(ui_headless.AudioPlayer, "audio", "Download audio", cases)

    for props in ({"src": b"payload"}, {"src": b"payload", "downloadable": False}):
        with TestRenderer.render(_page_for(ui_headless.AudioPlayer, props)) as result:
            body = result.body_node
            assert body is not None
            assert _button_by_label(body, "Download audio") is None

    with TestRenderer.render(
        _page_for(ui_headless.AudioPlayer, {"src": "https://example.com/a.mp3", "downloadable": True})
    ) as result:
        body = result.body_node
        assert body is not None
        button = _download_button(body, "Download audio")
        assert _has_attr(button, "disabled")

    with TestRenderer.render(_page_for(ui_headless.AudioPlayer, {"src": None, "downloadable": True})) as result:
        body = result.body_node
        assert body is not None
        button = _download_button(body, "Download audio")
        assert _has_attr(button, "disabled")

    blob_port = _CountingBlobUrlPort()
    download_port = FakeDownloadPort()
    holder: dict[str, Any] = {}
    with _rendered_media(
        ui_headless.AudioPlayer,
        {"src": b"", "downloadable": True},
        blob_port,
        download_port,
        holder=holder,
    ) as result:
        body = result.body_node
        assert body is not None
        button = _download_button(body, "Download audio")
        assert not _has_attr(button, "disabled")
        _click(button)
        _flush(holder, result)
        assert len(download_port.downloads) == 1
        assert download_port.downloads[0].data == b""
        assert download_port.downloads[0].filename == "audio.mp3"


@pytest.mark.spec("TEST-UICHART-004")
def test_audio_player_live_download_uses_latest_binary_and_disabled_state() -> None:
    _assert_live_download_latest(ui_headless.AudioPlayer, "audio", "Download audio")


@pytest.mark.spec("TEST-UICHART-004")
def test_audio_player_blob_url_macro_task_and_switch_unmount_revocation() -> None:
    _assert_blob_lifecycle(ui_headless.AudioPlayer, "audio", 12.5, "#t=12.5")


@pytest.mark.spec("TEST-UICHART-005")
def test_video_player_playback_attrs_aria_and_no_data_state() -> None:
    _assert_media_playback_attrs(ui_headless.VideoPlayer, "video", "https://example.com/v.mp4")

    with TestRenderer.render(_page_for(ui.VideoPlayer, {"src": "https://example.com/v.mp4"})) as result:
        body = result.body_node
        assert body is not None
        node = _media_node(body, "video")
        assert node.getAttribute("src") == "https://example.com/v.mp4"
        assert _has_attr(node, "controls")


@pytest.mark.spec("TEST-UICHART-005")
def test_video_player_start_time_fragments() -> None:
    _assert_start_time_url_fragments(
        ui_headless.VideoPlayer,
        "video",
        [(3, "#t=3"), (0, "#old"), (None, "#old"), (-0.0, "#old")],
    )

    blob_port = _CountingBlobUrlPort()
    download_port = FakeDownloadPort()
    with _rendered_media(
        ui_headless.VideoPlayer,
        {"src": b"v1", "start_time": 3},
        blob_port,
        download_port,
    ) as result:
        body = result.body_node
        assert body is not None
        src_attr = _media_node(body, "video").getAttribute("src")
        assert src_attr is not None
        base_url = _base_blob_url(src_attr)
        assert src_attr == f"{base_url}#t=3"
        assert blob_port.blobs[base_url] == (b"v1", "video/mp4")


@pytest.mark.spec("TEST-UICHART-005")
def test_video_player_none_src_omitted_in_csr_and_ssr() -> None:
    _assert_none_src_omitted(ui_headless.VideoPlayer, "video")


@pytest.mark.spec("TEST-UICHART-005")
def test_video_player_poster_validation_and_omission() -> None:
    with TestRenderer.render(
        _page_for(ui_headless.VideoPlayer, {"src": "https://example.com/v.mp4", "poster": "https://example.com/p.jpg"})
    ) as result:
        body = result.body_node
        assert body is not None
        assert _media_node(body, "video").getAttribute("poster") == "https://example.com/p.jpg"

    for poster in (None,):
        with TestRenderer.render(
            _page_for(ui_headless.VideoPlayer, {"src": "https://example.com/v.mp4", "poster": poster})
        ) as result:
            body = result.body_node
            assert body is not None
            assert _media_node(body, "video").getAttribute("poster") is None

    with TestRenderer.render(_page_for(ui_headless.VideoPlayer, {"src": "https://example.com/v.mp4"})) as result:
        body = result.body_node
        assert body is not None
        assert _media_node(body, "video").getAttribute("poster") is None


@pytest.mark.spec("TEST-UICHART-005")
def test_video_player_ordered_tracks_and_absent_optional_attrs() -> None:
    tracks = [
        {
            "src": "https://example.com/en.vtt",
            "kind": "subtitles",
            "srclang": "en",
            "label": "English",
            "default": True,
        },
        {"src": "/fr.vtt", "kind": "captions"},
        {"src": "https://example.com/de.vtt"},
    ]
    with TestRenderer.render(
        _page_for(ui_headless.VideoPlayer, {"src": "https://example.com/v.mp4", "tracks": tracks})
    ) as result:
        body = result.body_node
        assert body is not None
        track_nodes = _by_tag(body, "track")
        assert len(track_nodes) == 3
        assert [node.getAttribute("src") for node in track_nodes] == [
            "https://example.com/en.vtt",
            "/fr.vtt",
            "https://example.com/de.vtt",
        ]
        first, second, third = track_nodes
        assert first.getAttribute("kind") == "subtitles"
        assert first.getAttribute("srclang") == "en"
        assert first.getAttribute("label") == "English"
        assert _has_attr(first, "default")
        assert second.getAttribute("kind") == "captions"
        for node in (second, third):
            assert node.getAttribute("srclang") is None
            assert node.getAttribute("label") is None
            assert not _has_attr(node, "default")
        assert third.getAttribute("kind") is None
        for node in track_nodes:
            for attr_name in ("kind", "srclang", "label"):
                assert node.getAttribute(attr_name) != "None"

    with TestRenderer.render(_page_for(ui_headless.VideoPlayer, {"src": "https://example.com/v.mp4"})) as result:
        body = result.body_node
        assert body is not None
        assert _by_tag(body, "track") == []

    with TestRenderer.render(
        _page_for(ui_headless.VideoPlayer, {"src": "https://example.com/v.mp4", "tracks": None})
    ) as result:
        body = result.body_node
        assert body is not None
        assert _by_tag(body, "track") == []


@pytest.mark.spec("TEST-UICHART-005")
def test_video_player_download_button_mime_and_filename_matrix() -> None:
    cases: list[tuple[dict[str, Any], str, str, str]] = [
        ({}, "video.mp4", "video/mp4", "video/mp4"),
        ({"mime_type": "video/webm", "filename": "clip"}, "clip.webm", "video/webm", "video/webm"),
        (
            {"mime_type": "VIDEO/MP4; codecs=avc1"},
            "video.mp4",
            "video/mp4",
            "VIDEO/MP4; codecs=avc1",
        ),
        ({"mime_type": "   "}, "video.mp4", "video/mp4", "video/mp4"),
        ({"mime_type": "; codecs=avc1"}, "video.mp4", "video/mp4", "video/mp4"),
        ({"mime_type": "video/x-custom", "filename": "clip."}, "clip", "video/x-custom", "video/x-custom"),
        ({"mime_type": "video/x-custom"}, "video", "video/x-custom", "video/x-custom"),
        ({"mime_type": "video/mp4", "filename": "clip."}, "clip.mp4", "video/mp4", "video/mp4"),
        ({"mime_type": "video/mp4", "filename": ".mp4"}, ".mp4", "video/mp4", "video/mp4"),
        ({"mime_type": "video/mp4", "filename": "clip.mp4."}, "clip.mp4", "video/mp4", "video/mp4"),
        ({"mime_type": "video/mp4", "filename": "dir/.mp4"}, "dir/.mp4", "video/mp4", "video/mp4"),
        ({"mime_type": "video/mp4", "filename": "clip.mp4"}, "clip.mp4", "video/mp4", "video/mp4"),
        ({"mime_type": "video/webm", "filename": None}, "video.webm", "video/webm", "video/webm"),
    ]
    _assert_download_matrix(ui_headless.VideoPlayer, "video", "Download video", cases)

    for props in ({"src": b"payload"}, {"src": b"payload", "downloadable": False}):
        with TestRenderer.render(_page_for(ui_headless.VideoPlayer, props)) as result:
            body = result.body_node
            assert body is not None
            assert _button_by_label(body, "Download video") is None

    with TestRenderer.render(
        _page_for(ui_headless.VideoPlayer, {"src": "https://example.com/v.mp4", "downloadable": True})
    ) as result:
        body = result.body_node
        assert body is not None
        button = _download_button(body, "Download video")
        assert _has_attr(button, "disabled")

    with TestRenderer.render(_page_for(ui_headless.VideoPlayer, {"src": None, "downloadable": True})) as result:
        body = result.body_node
        assert body is not None
        button = _download_button(body, "Download video")
        assert _has_attr(button, "disabled")

    blob_port = _CountingBlobUrlPort()
    download_port = FakeDownloadPort()
    holder: dict[str, Any] = {}
    with _rendered_media(
        ui_headless.VideoPlayer,
        {"src": b"", "downloadable": True},
        blob_port,
        download_port,
        holder=holder,
    ) as result:
        body = result.body_node
        assert body is not None
        button = _download_button(body, "Download video")
        assert not _has_attr(button, "disabled")
        _click(button)
        _flush(holder, result)
        assert len(download_port.downloads) == 1
        assert download_port.downloads[0].data == b""
        assert download_port.downloads[0].filename == "video.mp4"


@pytest.mark.spec("TEST-UICHART-005")
def test_video_player_live_download_uses_latest_binary_and_disabled_state() -> None:
    _assert_live_download_latest(ui_headless.VideoPlayer, "video", "Download video")


@pytest.mark.spec("TEST-UICHART-005")
def test_video_player_blob_url_macro_task_and_switch_unmount_revocation() -> None:
    _assert_blob_lifecycle(ui_headless.VideoPlayer, "video", 3, "#t=3")


@pytest.mark.spec("TEST-UICHART-006")
def test_media_valid_urls_spaces_uppercase_scheme_start_time_and_preload() -> None:
    players = [(ui_headless.AudioPlayer, "audio"), (ui_headless.VideoPlayer, "video")]
    valid_urls = [
        "/media/my song.mp3",
        "https://example.com/my song.mp3",
        "HTTPS://example.com/a.mp3",
        "blob:https://example.com/uuid",
    ]
    for component, tag in players:
        for url in valid_urls:
            with TestRenderer.render(_page_for(component, {"src": url})) as result:
                body = result.body_node
                assert body is not None
                assert _media_node(body, tag).getAttribute("src") == url

        with TestRenderer.render(
            _page_for(component, {"src": "https://example.com/clip", "start_time": 1e-7})
        ) as result:
            body = result.body_node
            assert body is not None
            assert _media_node(body, tag).getAttribute("src") == "https://example.com/clip#t=0.0000001"

        with TestRenderer.render(
            _page_for(component, {"src": "https://example.com/clip#old", "start_time": -0.0})
        ) as result:
            body = result.body_node
            assert body is not None
            assert _media_node(body, tag).getAttribute("src") == "https://example.com/clip#old"

        with TestRenderer.render(_page_for(component, {"src": "https://example.com/clip", "preload": ""})) as result:
            body = result.body_node
            assert body is not None
            assert _media_node(body, tag).getAttribute("preload") == ""

        with TestRenderer.render(_page_for(component, {"src": "https://example.com/clip", "preload": None})) as result:
            body = result.body_node
            assert body is not None
            assert _media_node(body, tag).getAttribute("preload") is None

        with TestRenderer.render(
            _page_for(component, {"src": "https://example.com/clip", "preload": "metadata"})
        ) as result:
            body = result.body_node
            assert body is not None
            assert _media_node(body, tag).getAttribute("preload") == "metadata"

    with TestRenderer.render(
        _page_for(
            ui_headless.VideoPlayer,
            {"src": "https://example.com/v.mp4", "poster": "https://example.com/my poster.jpg"},
        )
    ) as result:
        body = result.body_node
        assert body is not None
        assert _media_node(body, "video").getAttribute("poster") == "https://example.com/my poster.jpg"


@pytest.mark.spec("TEST-UICHART-006")
def test_media_invalid_urls_rejected_on_src_poster_and_track_src() -> None:
    for component, _tag in ((ui_headless.AudioPlayer, "audio"), (ui_headless.VideoPlayer, "video")):
        for bad_url in _INVALID_MEDIA_URLS:
            with pytest.raises(ValueError), TestRenderer.render(_page_for(component, {"src": bad_url})):
                pass

    for bad_url in _INVALID_MEDIA_URLS:
        with (
            pytest.raises(ValueError),
            TestRenderer.render(
                _page_for(ui_headless.VideoPlayer, {"src": "https://example.com/v.mp4", "poster": bad_url})
            ),
        ):
            pass

    for bad_url in _INVALID_MEDIA_URLS:
        with (
            pytest.raises(ValueError),
            TestRenderer.render(
                _page_for(
                    ui_headless.VideoPlayer,
                    {"src": "https://example.com/v.mp4", "tracks": [{"src": bad_url}]},
                )
            ),
        ):
            pass


@pytest.mark.spec("TEST-UICHART-006")
def test_media_invalid_initial_src_types_raise_type_error() -> None:
    bad_src_values: list[Any] = [Signal("https://example.com/clip"), 123]
    for component in (ui_headless.AudioPlayer, ui_headless.VideoPlayer):
        for bad_src in bad_src_values:
            with pytest.raises(TypeError), TestRenderer.render(_page_for(component, {"src": bad_src})):
                pass


@pytest.mark.spec("TEST-UICHART-006")
def test_media_live_invalid_src_mutation_clears_src_disables_and_skips_create() -> None:
    players = [
        (ui_headless.AudioPlayer, "audio", "Download audio"),
        (ui_headless.VideoPlayer, "video", "Download video"),
    ]
    for component, tag, label in players:
        src_signal: Signal[Any] = Signal(b"x")
        blob_port = _CountingBlobUrlPort()
        download_port = FakeDownloadPort()
        holder: dict[str, Any] = {}
        page = _page_for(component, {"src": src_signal, "downloadable": True}, holder=holder)
        with _media_captured_render(page, blob_port, download_port) as (result, errors):
            body = result.body_node
            assert body is not None
            assert _media_node(body, tag).getAttribute("src") is not None
            assert blob_port.create_calls == 1
            button = _download_button(body, label)
            assert not _has_attr(button, "disabled")

            errors.clear()
            create_calls_before = blob_port.create_calls
            src_signal.value = "bad"
            _flush(holder, result)

            type_errors = [error for error in errors if isinstance(error, TypeError)]
            assert len(type_errors) == 1
            assert _media_node(body, tag).getAttribute("src") is None
            button = _download_button(body, label)
            assert _has_attr(button, "disabled")
            assert blob_port.create_calls == create_calls_before


@pytest.mark.spec("TEST-UICHART-006")
def test_media_invalid_start_time_preload_mime_type_and_filename_raise_value_error() -> None:
    players = (ui_headless.AudioPlayer, ui_headless.VideoPlayer)

    bad_start_times: list[Any] = [True, "5", -1, float("nan"), float("inf"), float("-inf"), 10**400]
    for component in players:
        for bad_start_time in bad_start_times:
            with (
                pytest.raises(ValueError),
                TestRenderer.render(
                    _page_for(component, {"src": "https://example.com/clip", "start_time": bad_start_time})
                ),
            ):
                pass

    for component in players:
        with (
            pytest.raises(ValueError),
            TestRenderer.render(_page_for(component, {"src": "https://example.com/clip", "preload": "invalid"})),
        ):
            pass

    for component in players:
        with pytest.raises(ValueError), TestRenderer.render(_page_for(component, {"src": b"x", "mime_type": 123})):
            pass

    bad_filenames: list[Any] = ["  ", ".", "..", "...", " . . ", 123]
    for component in players:
        for bad_filename in bad_filenames:
            with (
                pytest.raises(ValueError),
                TestRenderer.render(
                    _page_for(component, {"src": b"x", "filename": bad_filename, "downloadable": False})
                ),
            ):
                pass


@pytest.mark.spec("TEST-UICHART-007")
def test_all_chart_and_media_components_append_cls_after_defaults() -> None:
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
                root_tokens = (_root(body).getAttribute("class") or "").split()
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
                assert tooltip_nodes
                tooltip_tokens = (tooltip_nodes[0].getAttribute("class") or "").split()
                tooltip_defaults = [token for token in tooltip_tokens if "tooltip" in token and token != "my-tooltip"]
                assert tooltip_defaults
                assert tooltip_tokens.index(tooltip_defaults[0]) < tooltip_tokens.index("my-tooltip")

    media_cases: list[tuple[Any, str]] = [
        (ui_headless.AudioPlayer, "webcompy-headless-audio-player"),
        (ui.AudioPlayer, "webcompy-audio-player"),
        (ui_headless.VideoPlayer, "webcompy-headless-video-player"),
        (ui.VideoPlayer, "webcompy-video-player"),
    ]
    for component, default_root in media_cases:
        with TestRenderer.render(
            _page_for(component, {"src": "https://example.com/clip", "cls": "my-media"})
        ) as result:
            body = result.body_node
            assert body is not None
            matched = False
            for node in _find_all(body, lambda n: True):
                tokens: list[str] = [str(token) for token in (node.getAttribute("class") or "").split()]
                if "my-media" in tokens:
                    assert default_root in tokens
                    assert tokens.index(default_root) < tokens.index("my-media")
                    matched = True
            assert matched


@pytest.mark.spec("TEST-UICHART-007")
def test_all_chart_and_media_components_reject_legacy_class_props() -> None:
    rows = [{"v": 1}, {"v": 2}]
    for _label, component in _components():
        for legacy_key in ("class_name", "class_custom"):
            bad_props = {"data": rows, legacy_key: "legacy"}
            with pytest.raises(TypeError, match=legacy_key), TestRenderer.render(_page_for(component, bad_props)):
                pass

    media_components = (ui_headless.AudioPlayer, ui_headless.VideoPlayer, ui.AudioPlayer, ui.VideoPlayer)
    for component in media_components:
        for legacy_key in ("class_name", "class_custom"):
            bad_props = {"src": "https://example.com/clip", legacy_key: "legacy"}
            with pytest.raises(TypeError, match=legacy_key), TestRenderer.render(_page_for(component, bad_props)):
                pass


@pytest.mark.spec("TEST-UICHART-007")
def test_chart_and_media_three_namespace_parity_and_shared_media_track() -> None:
    names = ["LineChart", "BarChart", "AreaChart", "ScatterChart", "AudioPlayer", "VideoPlayer"]
    for name in names:
        assert getattr(ui, name) is getattr(ui_components, name)
        assert getattr(ui, name) is not getattr(ui_headless, name)
        props_name = f"{name}Props"
        assert getattr(ui, props_name) is getattr(ui_components, props_name)
        assert getattr(ui, props_name) is not getattr(ui_headless, props_name)

    assert ui.MediaTrack is ui_components.MediaTrack
    assert ui.MediaTrack is ui_headless.MediaTrack

    annotations = getattr(ui.MediaTrack, "__annotations__", {})
    assert set(annotations) == {"src", "kind", "srclang", "label", "default"}
    hints = get_type_hints(ui.MediaTrack, include_extras=True)
    assert hints["src"] is str
    for optional_key in ("kind", "srclang", "label", "default"):
        assert str(hints[optional_key]).startswith("typing.NotRequired")
