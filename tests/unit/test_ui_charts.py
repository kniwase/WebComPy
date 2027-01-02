"""Unit tests for the SVG chart components (headless and themed)."""

from __future__ import annotations

import math
import re
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, cast

import pytest

import webcompy.ui as ui
import webcompy.ui.components as ui_components
import webcompy.ui.headless as ui_headless
from webcompy.aio import AsyncState
from webcompy.components import ComponentContext, define_component
from webcompy.components._component import _active_app_context
from webcompy.data import QueryResult
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import Signal
from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing import TestRenderer, run_sync

_CHART_NAMES = ("LineChart", "BarChart", "AreaChart", "ScatterChart")
_page_counter = [0]


@dataclass
class _ChartRow:
    """Dataclass row used for chart normalization tests."""

    x: int
    v: int
    meta: str = "m"


class _DictRow:
    """Row object exposing a ``to_dict`` mapping."""

    def __init__(self, x: int, v: int) -> None:
        self._x = x
        self._v = v

    def to_dict(self) -> dict[str, Any]:
        """Return the row as a mapping."""
        return {"x": self._x, "v": self._v}


class _FakeAppCtx:
    """Minimal app context capturing unhandled errors via ``on_error``."""

    def __init__(self) -> None:
        from webcompy.components._libs import generate_id

        self._generate_id = generate_id
        self._counters: dict[str, int] = {}
        self._defer_depth = 0
        self._deferred_callbacks: list[Any] = []
        self._hydration_payload_closed = False
        self.errors: list[Exception] = []
        self._config = SimpleNamespace(on_error=self.errors.append)

    def _next_transfer_id(self, name: str) -> str:
        ordinal = self._counters.get(name, 0)
        self._counters[name] = ordinal + 1
        return f"{self._generate_id(name)}#{ordinal}"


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


def _page_for(component: Any, props: dict[str, Any]) -> Any:
    @define_component(custom_element_name=_next_name("unit-uichart"))
    def Page(
        _context: ComponentContext[None],
        _component: Any = component,
        _props: Any = props,
    ) -> Any:
        return _component(_props)

    return Page


def _flush(result: Any) -> None:
    run_sync(result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain())
    transition_port = result.transition_port
    if transition_port is not None:
        transition_port.flush_frame()


def _click(node: Any) -> None:
    node.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))


def _retry_button(body: Any) -> Any:
    for node in _by_tag(body, "button"):
        if "retry" in (node.textContent or "").lower():
            return node
    raise AssertionError("expected a Retry button")


def _series_nodes(body: Any, tag: str) -> list[Any]:
    return [node for node in _by_tag(body, tag) if node.getAttribute("data-series-index") is not None]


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
    rects.sort(key=lambda r: (r["x"], r["index"]))
    return rects


def _path_ds(body: Any) -> list[str]:
    return [node.getAttribute("d") or "" for node in _series_nodes(body, "path")]


def _path_points(d: str) -> list[tuple[float, float]]:
    numbers = [float(value) for value in re.findall(r"-?\d+(?:\.\d+)?(?:e[+-]?\d+)?", d)]
    return [(numbers[i], numbers[i + 1]) for i in range(0, len(numbers) - 1, 2)]


def _legend_text(body: Any) -> str:
    for node in _find_all(body, lambda n: True):
        classes = (node.getAttribute("class") or "").split()
        if any("legend" in token for token in classes):
            return node.textContent or ""
    return ""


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


def test_chart_namespace_parity_and_props_shape() -> None:
    for name in _CHART_NAMES:
        assert getattr(ui, name) is getattr(ui_components, name)
        assert getattr(ui, name) is not getattr(ui_headless, name)
        assert getattr(ui, f"{name}Props") is getattr(ui_components, f"{name}Props")
        assert getattr(ui, f"{name}Props") is not getattr(ui_headless, f"{name}Props")
        themed_props = getattr(ui_components, f"{name}Props")
        headless_props = getattr(ui_headless, f"{name}Props")
        expected = {
            "data",
            "x",
            "y",
            "title",
            "aria_label",
            "legend",
            "cls",
            "cls_svg",
            "cls_legend",
            "cls_tooltip",
        }
        assert expected <= set(themed_props.__annotations__)
        assert expected <= set(headless_props.__annotations__)
        assert themed_props.__total__ is False
        assert headless_props.__total__ is False
    assert ui_components.LineChart.custom_element_name == "webcompy-line-chart"
    assert ui_components.BarChart.custom_element_name == "webcompy-bar-chart"
    assert ui_components.AreaChart.custom_element_name == "webcompy-area-chart"
    assert ui_components.ScatterChart.custom_element_name == "webcompy-scatter-chart"
    assert ui_headless.LineChart.custom_element_name == "headless-line-chart"
    assert ui_headless.BarChart.custom_element_name == "headless-bar-chart"
    assert ui_headless.AreaChart.custom_element_name == "headless-area-chart"
    assert ui_headless.ScatterChart.custom_element_name == "headless-scatter-chart"
    for name in _CHART_NAMES:
        assert name in ui.__all__
        assert f"{name}Props" in ui.__all__
        assert name in ui_components.__all__
        assert name in ui_headless.__all__


def test_chart_components_render_ready_in_all_namespaces() -> None:
    props = {"data": [{"x": 1, "v": 2}, {"x": 2, "v": 3}]}
    for namespace in (ui_headless, ui_components, ui):
        for name in _CHART_NAMES:
            component = getattr(namespace, name)
            with TestRenderer.render(_page_for(component, props)) as result:
                body = result.body_node
                assert body is not None
                assert _root(body).getAttribute("data-state") == "ready"
                assert _by_tag(body, "svg")


def test_sparse_union_of_keys_row_normalization() -> None:
    rows = [{"a": 1}, {"b": 2, "a": 3}]
    with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": rows})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        by_index: dict[str, list[dict[str, Any]]] = {}
        for rect in _rects(body):
            by_index.setdefault(str(rect["index"]), []).append(rect)
        assert set(by_index) == {"0", "1"}
        heights_a = sorted(rect["height"] for rect in by_index["0"])
        assert heights_a[0] == pytest.approx(heights_a[1] / 3, rel=0.05)
        assert len(by_index["1"]) == 1
        legend = _legend_text(body)
        assert legend.index("a") < legend.index("b")


def test_dataclass_and_to_dict_rows_normalize_shallowly() -> None:
    dataclass_rows = [_ChartRow(x=1, v=10), _ChartRow(x=2, v=20)]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": dataclass_rows, "x": "x", "y": None})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        indices = {node.getAttribute("data-series-index") for node in _series_nodes(body, "path")}
        assert indices == {"0"}

    dict_rows = [_DictRow(1, 5), _DictRow(2, 7)]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": dict_rows, "x": "x", "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        assert _series_nodes(body, "path")


def test_duplicate_y_deduplicated_preserving_order() -> None:
    rows = [{"a": 1, "b": 10}, {"a": 2, "b": 20}]
    props = {"data": rows, "y": ["b", "a", "b"]}
    with TestRenderer.render(_page_for(ui_headless.LineChart, props)) as result:
        body = result.body_node
        assert body is not None
        indices = [node.getAttribute("data-series-index") for node in _series_nodes(body, "path")]
        assert indices == ["0", "1"]
        legend = _legend_text(body)
        assert legend.index("b") < legend.index("a")


@pytest.mark.parametrize(
    "bad_props",
    [
        {"x": 1},
        {"x": b"a"},
        {"y": 123},
        {"y": [1]},
        {"y": b"a"},
        {"y": bytearray(b"a")},
        {"y": memoryview(b"a")},
        {"y": ["v", 2]},
    ],
)
def test_invalid_x_and_y_types_raise_type_error(bad_props: dict[str, Any]) -> None:
    props: dict[str, Any] = {"data": [{"x": 1, "v": 2}], **bad_props}
    with pytest.raises(TypeError):
        TestRenderer.render(_page_for(ui_headless.LineChart, props))


def test_bool_none_and_non_numeric_explicit_y_cells_are_non_finite() -> None:
    rows = [
        {"v": 1},
        {"v": "x"},
        {"v": None},
        {"v": True},
        {"v": 3},
    ]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        ds = _path_ds(body)
        segments = sum(d.count("M") for d in ds)
        assert segments == 2
        for d in ds:
            assert all(math.isfinite(coord) for point in _path_points(d) for coord in point)

    with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert len(_rects(body)) == 2


def test_huge_int_is_treated_as_non_finite_without_crashing() -> None:
    huge = 10**400
    rows = [{"v": 1}, {"v": huge}, {"v": 3}]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        ds = _path_ds(body)
        assert sum(d.count("M") for d in ds) == 2
        for d in ds:
            assert all(math.isfinite(coord) for point in _path_points(d) for coord in point)

    with TestRenderer.render(_page_for(ui_headless.BarChart, {"data": rows, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert len(_rects(body)) == 2

    all_huge = [{"v": huge}, {"v": huge}]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": all_huge, "y": "v"})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "empty"
        assert _by_tag(body, "svg") == []


@pytest.mark.parametrize(
    "bad_data",
    [123, "abc", b"xy", bytearray(b"x"), memoryview(b"x"), {"a": 1}, [1, 2, 3]],
)
def test_invalid_data_types_raise_type_error(bad_data: Any) -> None:
    with pytest.raises(TypeError):
        TestRenderer.render(_page_for(ui_headless.LineChart, {"data": bad_data}))


def test_mixed_type_and_all_none_columns_are_not_inferred_numeric() -> None:
    rows = [
        {"a": 1, "b": "x", "c": None},
        {"a": 2, "b": None, "c": None},
        {"a": 3, "b": True, "c": None},
    ]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": rows})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        indices = {node.getAttribute("data-series-index") for node in _series_nodes(body, "path")}
        assert indices == {"0"}
        assert _legend_text(body) == ""

    all_none = [{"v": None}, {"v": None}]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": all_none})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "empty"
        assert _by_tag(body, "svg") == []


def test_partial_missing_y_and_empty_y_states() -> None:
    rows = [{"a": 1}, {"a": 2}]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": rows, "y": ["a", "missing"]})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        indices = {node.getAttribute("data-series-index") for node in _series_nodes(body, "path")}
        assert indices == {"0"}

    for props in ({"data": rows, "y": []}, {"data": rows, "y": ["missing"]}, {"data": rows, "x": "missing", "y": "a"}):
        with TestRenderer.render(_page_for(ui_headless.LineChart, props)) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "empty"
            assert _by_tag(body, "svg") == []


def test_queryresult_duck_typing_does_not_import_webcompy_data() -> None:
    script = (
        "import sys\n"
        "from webcompy.ui.headless import LineChart\n"
        "from webcompy.ui.components import LineChart as ThemedLineChart\n"
        "import webcompy.ui\n"
        "loaded = sorted(m for m in sys.modules if m == 'webcompy.data' or m.startswith('webcompy.data.'))\n"
        "assert not loaded, loaded\n"
        "assert LineChart is not None and ThemedLineChart is not None\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert completed.returncode == 0, completed.stderr


def test_retry_failing_refetch_contained_via_fake_app_ctx() -> None:
    async def boom() -> Any:
        raise RuntimeError("refetch boom")

    query_result, calls = _make_query_result(
        data=None,
        error=RuntimeError("initial boom"),
        state=AsyncState.ERROR,
        refetch_fn=boom,
    )
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": query_result})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "error"
            _click(_retry_button(body))
            _flush(result)
            assert calls == ["refetch"]
            matching = [e for e in app_ctx.errors if isinstance(e, RuntimeError)]
            assert len(matching) == 1
            assert "refetch boom" in str(matching[0])
            assert _root(body).getAttribute("data-state") == "error"
    finally:
        _active_app_context.reset(token)


def test_live_invalid_queryresult_from_loading_reports_typeerror_once() -> None:
    query_result, _calls = _make_query_result(data=None, state=AsyncState.LOADING)
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": query_result})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "loading"
            app_ctx.errors.clear()
            query_result.data.value = "bad"
            _flush(result)
            type_errors = [e for e in app_ctx.errors if isinstance(e, TypeError)]
            assert len(type_errors) == 1
            assert _root(body).getAttribute("data-state") == "empty"
            assert _by_tag(body, "svg") == []
    finally:
        _active_app_context.reset(token)


def test_live_signal_update_to_none_then_bad_reports_once_and_recovers() -> None:
    rows_signal: Signal[Any] = Signal([{"v": 1}, {"v": 2}])
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": rows_signal, "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "ready"

            app_ctx.errors.clear()
            rows_signal.value = None
            _flush(result)
            assert _root(body).getAttribute("data-state") == "empty"
            assert _by_tag(body, "svg") == []
            assert [e for e in app_ctx.errors if isinstance(e, TypeError)] == []

            rows_signal.value = "bad"
            _flush(result)
            assert _root(body).getAttribute("data-state") == "empty"
            type_errors = [e for e in app_ctx.errors if isinstance(e, TypeError)]
            assert len(type_errors) == 1

            rows_signal.value = [{"v": 5}, {"v": 6}]
            _flush(result)
            assert _root(body).getAttribute("data-state") == "ready"
    finally:
        _active_app_context.reset(token)


def test_same_component_multi_instance_active_tooltip_ids_are_unique() -> None:
    from webcompy.elements import raw as html

    rows = [{"x": "A", "v": 10}, {"x": "B", "v": 20}, {"x": "C", "v": 30}]
    props: Any = {"data": rows, "x": "x", "y": "v"}

    @define_component(custom_element_name=_next_name("unit-uichart-two-line"))
    def Page(_context: ComponentContext[None]) -> Any:
        return html.DIV(
            {},
            ui_headless.LineChart(cast("Any", dict(props))),
            ui_headless.LineChart(cast("Any", dict(props))),
        )

    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with TestRenderer.render(Page) as result:
            body = result.body_node
            assert body is not None
            roots = [node for node in _find_all(body, lambda n: n.getAttribute("data-state") == "ready")]
            assert len(roots) == 2
            for root in roots:
                markers = [node for node in _series_nodes(root, "circle") if node.getAttribute("tabindex") == "0"]
                assert markers
                markers[0].dispatchEvent(VirtualDOMEvent("focus", bubbles=True, cancelable=True))
            _flush(result)

            fresh_roots = [node for node in _find_all(body, lambda n: n.getAttribute("data-state") == "ready")]
            assert len(fresh_roots) == 2
            tooltip_ids: list[str] = []
            for root in fresh_roots:
                tooltips = [node for node in _find_all(root, lambda n: n.getAttribute("role") == "tooltip")]
                assert len(tooltips) == 1
                tooltip_id = tooltips[0].getAttribute("id")
                assert tooltip_id
                markers = [node for node in _series_nodes(root, "circle") if node.getAttribute("tabindex") == "0"]
                assert markers
                assert markers[0].getAttribute("aria-describedby") == tooltip_id
                tooltip_ids.append(tooltip_id)
            assert tooltip_ids[0] != tooltip_ids[1]
    finally:
        _active_app_context.reset(token)


def test_repeated_live_updates_do_not_grow_active_tooltip_consumers_unboundedly() -> None:
    import gc

    from webcompy.signal import Computed

    rows_signal: Signal[Any] = Signal([{"x": 1, "v": 10}, {"x": 2, "v": 20}, {"x": 3, "v": 15}])
    existing_signal_ids = {id(obj) for obj in gc.get_objects() if isinstance(obj, Signal)}
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": rows_signal, "x": "x", "y": "v"})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "ready"

            def _consumer_count(signal_node: Any) -> int:
                count = 0
                edge = signal_node.consumers
                while edge is not None:
                    count += 1
                    edge = edge.next_consumer
                return count

            def _computed_consumer_count(signal_node: Any) -> int:
                count = 0
                edge = signal_node.consumers
                while edge is not None:
                    if isinstance(edge.consumer, Computed):
                        count += 1
                    edge = edge.next_consumer
                return count

            def _find_active_tooltip() -> Any:
                candidates: dict[int, Any] = {}
                for obj in gc.get_objects():
                    if not isinstance(obj, Computed):
                        continue
                    edge = obj.producers
                    while edge is not None:
                        producer = edge.producer
                        if (
                            isinstance(producer, Signal)
                            and not isinstance(producer, Computed)
                            and id(producer) not in existing_signal_ids
                        ):
                            producer_value = producer.value
                            if producer_value is None or (isinstance(producer_value, dict) and "key" in producer_value):
                                candidates[id(producer)] = producer
                        edge = edge.next_producer
                assert candidates, "expected an active tooltip signal"
                best = max(candidates.values(), key=_computed_consumer_count)
                assert _computed_consumer_count(best) >= 3
                return best

            active_tooltip = _find_active_tooltip()
            baseline_count = _consumer_count(active_tooltip)
            baseline_computed_count = _computed_consumer_count(active_tooltip)
            assert baseline_count > 0

            for index in range(6):
                rows_signal.value = [{"x": 1, "v": 10 + index}, {"x": 2, "v": 20}, {"x": 3, "v": 15}]
                _flush(result)
                assert _root(body).getAttribute("data-state") == "ready"

            assert _consumer_count(active_tooltip) <= baseline_count
            assert _computed_consumer_count(active_tooltip) <= baseline_computed_count

            rows_signal.value = [{"x": 1, "v": float("nan")}, {"x": 2, "v": float("nan")}]
            _flush(result)
            assert _root(body).getAttribute("data-state") == "empty"
            assert _computed_consumer_count(active_tooltip) < baseline_computed_count

            rows_signal.value = [{"x": 1, "v": 10}, {"x": 2, "v": 20}]
            _flush(result)
            assert _root(body).getAttribute("data-state") == "ready"
            assert _computed_consumer_count(active_tooltip) >= 2

            rows_signal.value = []
            _flush(result)
            assert _root(body).getAttribute("data-state") == "empty"
            assert _computed_consumer_count(active_tooltip) < baseline_computed_count
    finally:
        _active_app_context.reset(token)


def test_retry_sync_scheduler_failure_is_reported_via_app_ctx() -> None:
    query_result, calls = _make_query_result(
        data=None,
        error=RuntimeError("initial boom"),
        state=AsyncState.ERROR,
    )
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": query_result})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "error"

            scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            original_schedule = scheduler.schedule

            def _failing_schedule(coro: Any, *, render: bool = False) -> Any:
                code = getattr(coro, "cr_code", None)
                if render or getattr(code, "co_name", None) != "_run_refetch":
                    return original_schedule(coro, render=render)
                raise RuntimeError("schedule boom")

            scheduler.schedule = _failing_schedule
            try:
                _click(_retry_button(body))
            finally:
                scheduler.schedule = original_schedule
            _flush(result)

            assert calls == []
            matching = [err for err in app_ctx.errors if isinstance(err, RuntimeError) and "schedule boom" in str(err)]
            assert len(matching) == 1
            assert _root(body).getAttribute("data-state") == "error"
    finally:
        _active_app_context.reset(token)


def test_categorical_ticks_stay_within_viewbox_when_leading_or_trailing_y_non_finite() -> None:
    short_rows = [
        {"x": "A", "y": float("nan")},
        {"x": "B", "y": 10},
        {"x": "C", "y": 20},
    ]
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": short_rows, "x": "x", "y": "y"})) as result:
        body = result.body_node
        assert body is not None
        x_labels = [node for node in _by_tag(body, "text") if node.getAttribute("text-anchor") == "middle"]
        texts = [node.textContent for node in x_labels]
        assert "A" not in texts
        assert "B" in texts and "C" in texts
        assert all(0.0 <= float(node.getAttribute("x") or "-1") <= 640.0 for node in x_labels)

    long_rows = (
        [{"x": "A", "y": float("nan")}]
        + [{"x": f"C{i}", "y": i} for i in range(1, 14)]
        + [{"x": "Z", "y": float("nan")}]
    )
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": long_rows, "x": "x", "y": "y"})) as result:
        body = result.body_node
        assert body is not None
        x_labels = [node for node in _by_tag(body, "text") if node.getAttribute("text-anchor") == "middle"]
        texts = [node.textContent for node in x_labels]
        assert texts == ["C1", "C13"]
        assert all(0.0 <= float(node.getAttribute("x") or "-1") <= 640.0 for node in x_labels)


class _SciNdarray:
    """Fake NumPy-like ``ndarray`` exposing ``ndim``, ``shape`` and ``tolist``."""

    def __init__(self, data: Any, *, ndim: int, shape: tuple[int, ...]) -> None:
        self._data = data
        self.ndim = ndim
        self.shape = shape
        self.dtype = "float64"

    def tolist(self) -> Any:
        """Return the nested Python payload."""
        return self._data

    def __len__(self) -> int:
        """Return the length of the first axis."""
        return int(self.shape[0]) if self.shape else 0

    def __iter__(self) -> Iterator[Any]:
        """Iterate over the first axis."""
        if self.ndim == 0:
            return iter(())
        return iter(self.tolist())

    def __getitem__(self, index: Any) -> Any:
        """Index into the nested payload."""
        return self.tolist()[index]


class _SciPyArrowTable:
    """Fake PyArrow ``Table``/``RecordBatch`` with ``to_pylist`` and ``column_names``."""

    def __init__(self, rows: list[dict[str, Any]], column_names: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.column_names = list(column_names)
        self.slice_calls: list[tuple[int, int | None]] = []

    def to_pylist(self) -> list[dict[str, Any]]:
        """Return row dictionaries."""
        return [dict(row) for row in self._rows]

    def slice(self, offset: int = 0, length: int | None = None) -> _SciPyArrowTable:
        """Record the slice and return a sliced copy."""
        self.slice_calls.append((offset, length))
        end = None if length is None else offset + length
        return _SciPyArrowTable(self._rows[offset:end], self.column_names)


class _SciArrowTableBytes:
    """Fake ``ArrowTableBytes`` wrapper with ``to_pyarrow()`` and bytes ``data``."""

    def __init__(self, table: _SciPyArrowTable) -> None:
        self.data = b"fake-arrow-ipc-bytes"
        self._table = table

    def to_pyarrow(self) -> _SciPyArrowTable:
        """Return the wrapped fake PyArrow table."""
        return self._table


class _SciPolarsFrame:
    """Fake polars ``DataFrame`` with ``to_dicts()``, ``columns`` and ``head``."""

    def __init__(self, rows: list[dict[str, Any]], columns: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.columns = list(columns)
        self.head_calls: list[int] = []

    def to_dicts(self) -> list[dict[str, Any]]:
        """Return row dictionaries."""
        return [dict(row) for row in self._rows]

    def head(self, n: int = 5) -> _SciPolarsFrame:
        """Record the call and return a truncated copy."""
        self.head_calls.append(n)
        return _SciPolarsFrame(self._rows[:n], self.columns)


class _SciPandasIloc:
    """Fake pandas ``iloc`` indexer recording slice accesses on its parent frame."""

    def __init__(self, parent: _SciPandasFrame) -> None:
        self._parent = parent

    def __getitem__(self, index: Any) -> _SciPandasFrame:
        """Record the slice and return a sliced frame copy."""
        self._parent.iloc_slices.append(index)
        return _SciPandasFrame(self._parent._rows[index], self._parent.columns)


class _SciPandasFrame:
    """Fake pandas ``DataFrame`` with ``to_dict(orient=...)``, ``columns`` and ``iterrows``/``dtypes``."""

    def __init__(self, rows: list[dict[str, Any]], columns: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.columns = list(columns)
        self.head_calls: list[int] = []
        self.iloc_slices: list[Any] = []

    @property
    def dtypes(self) -> dict[str, str]:
        """Return a fake dtype mapping."""
        return {name: "int64" for name in self.columns}

    def iterrows(self) -> Iterator[tuple[int, dict[str, Any]]]:
        """Yield ``(index, row)`` pairs."""
        for index, row in enumerate(self._rows):
            yield index, dict(row)

    def to_dict(self, orient: str = "dict") -> Any:
        """Return records or a columnar mapping depending on ``orient``."""
        if orient == "records":
            return [dict(row) for row in self._rows]
        return {name: [row.get(name) for row in self._rows] for name in self.columns}

    def head(self, n: int = 5) -> _SciPandasFrame:
        """Record the call and return a truncated copy."""
        self.head_calls.append(n)
        return _SciPandasFrame(self._rows[:n], self.columns)

    @property
    def iloc(self) -> _SciPandasIloc:
        """Return the fake ``iloc`` indexer."""
        return _SciPandasIloc(self)


def _sci_chart_rows() -> list[dict[str, Any]]:
    return [{"x": 1, "v": 10}, {"x": 2, "v": 20}]


def _sci_pandas_frame(
    rows: list[dict[str, Any]] | None = None,
    columns: list[str] | None = None,
) -> _SciPandasFrame:
    return _SciPandasFrame(
        rows if rows is not None else _sci_chart_rows(),
        columns if columns is not None else ["x", "v"],
    )


def _sci_polars_frame(
    rows: list[dict[str, Any]] | None = None,
    columns: list[str] | None = None,
) -> _SciPolarsFrame:
    return _SciPolarsFrame(
        rows if rows is not None else _sci_chart_rows(),
        columns if columns is not None else ["x", "v"],
    )


def _sci_pyarrow_table(
    rows: list[dict[str, Any]] | None = None,
    columns: list[str] | None = None,
) -> _SciPyArrowTable:
    return _SciPyArrowTable(
        rows if rows is not None else _sci_chart_rows(),
        columns if columns is not None else ["x", "v"],
    )


def _sci_arrow_bytes(table: _SciPyArrowTable | None = None) -> _SciArrowTableBytes:
    return _SciArrowTableBytes(table if table is not None else _sci_pyarrow_table())


def _sci_ndarray_1d(values: list[Any]) -> _SciNdarray:
    return _SciNdarray(list(values), ndim=1, shape=(len(values),))


def _sci_ndarray_2d(rows: list[list[Any]]) -> _SciNdarray:
    width = len(rows[0]) if rows else 0
    return _SciNdarray([list(row) for row in rows], ndim=2, shape=(len(rows), width))


def _sci_ndarray_0d(value: Any = 5) -> _SciNdarray:
    return _SciNdarray(value, ndim=0, shape=())


def _sci_ndarray_3d() -> _SciNdarray:
    return _SciNdarray([[[1]]], ndim=3, shape=(1, 1, 1))


def _sci_all_series_indices(body: Any) -> set[str]:
    nodes = _find_all(body, lambda n: n.getAttribute("data-series-index") is not None)
    return {str(node.getAttribute("data-series-index")) for node in nodes}


def _sci_marker_nodes(body: Any) -> list[Any]:
    return _find_all(body, lambda n: n.getAttribute("tabindex") == "0")


def _sci_aria_labels(body: Any) -> list[str]:
    nodes = _find_all(body, lambda n: bool(n.getAttribute("aria-label")))
    return [str(node.getAttribute("aria-label")) for node in nodes]


@pytest.mark.spec("REQ-UICHART-008")
@pytest.mark.parametrize("chart_name", _CHART_NAMES)
def test_scientific_1d_ndarray_mock_single_series_all_charts(chart_name: str) -> None:
    component = getattr(ui_headless, chart_name)
    with TestRenderer.render(_page_for(component, {"data": _sci_ndarray_1d([10, 20, 30])})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        assert _by_tag(body, "svg")
        assert _sci_all_series_indices(body) == {"0"}
        assert any(label.startswith("value:") for label in _sci_aria_labels(body))


def test_scientific_1d_ndarray_linechart_tooltip_references_value() -> None:
    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": _sci_ndarray_1d([10, 20, 30])})) as result:
        body = result.body_node
        assert body is not None
        markers = [node for node in _series_nodes(body, "circle") if node.getAttribute("tabindex") == "0"]
        assert markers
        markers[0].dispatchEvent(VirtualDOMEvent("focus", bubbles=True, cancelable=True))
        _flush(result)
        fresh_body = result.body_node
        assert fresh_body is not None
        tooltips = [node for node in _find_all(fresh_body, lambda n: n.getAttribute("role") == "tooltip")]
        assert tooltips
        assert "value" in (tooltips[0].textContent or "")


def test_scientific_real_numpy_1d_single_series_all_charts() -> None:
    np = cast("Any", pytest.importorskip("numpy"))
    for chart_name in _CHART_NAMES:
        component = getattr(ui_headless, chart_name)
        with TestRenderer.render(_page_for(component, {"data": np.array([10, 20, 30])})) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "ready"
            assert _sci_all_series_indices(body) == {"0"}
            assert any(label.startswith("value:") for label in _sci_aria_labels(body))

    with TestRenderer.render(_page_for(ui_headless.LineChart, {"data": np.array([[1, 10], [2, 20]])})) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        assert _by_tag(body, "svg")


@pytest.mark.spec("REQ-UICHART-008")
@pytest.mark.parametrize(
    "data,x_key,y_key",
    [
        pytest.param(_sci_pandas_frame(), "x", "v", id="pandas"),
        pytest.param(_sci_polars_frame(), "x", "v", id="polars"),
        pytest.param(_sci_pyarrow_table(), "x", "v", id="pyarrow"),
        pytest.param(_sci_arrow_bytes(), "x", "v", id="arrow-bytes"),
        pytest.param({"x": [1, 2], "v": [10, 20]}, "x", "v", id="columnar"),
        pytest.param(_sci_ndarray_2d([[1, 10], [2, 20]]), "col_0", "col_1", id="ndarray-2d"),
    ],
)
def test_scientific_inputs_plot_cleanly_in_linechart(data: Any, x_key: str, y_key: str) -> None:
    props: dict[str, Any] = {"data": data, "x": x_key, "y": y_key}
    with TestRenderer.render(_page_for(ui_headless.LineChart, props)) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        assert _by_tag(body, "svg")
        assert _sci_all_series_indices(body) == {"0"}
        assert _sci_marker_nodes(body)


@pytest.mark.spec("REQ-UICHART-008")
@pytest.mark.parametrize("chart_name", _CHART_NAMES)
def test_scientific_max_rows_caps_plotted_points(chart_name: str) -> None:
    component = getattr(ui_headless, chart_name)
    rows = [{"x": i, "v": i * 10} for i in range(4)]
    props: dict[str, Any] = {"data": rows, "x": "x", "y": "v", "max_rows": 2}
    with TestRenderer.render(_page_for(component, props)) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        assert len(_sci_marker_nodes(body)) == 2


def test_scientific_max_rows_caps_pandas_mock_points() -> None:
    rows = [{"x": i, "v": i * 10} for i in range(4)]
    props: dict[str, Any] = {"data": _sci_pandas_frame(rows, ["x", "v"]), "x": "x", "y": "v", "max_rows": 2}
    with TestRenderer.render(_page_for(ui_headless.LineChart, props)) as result:
        body = result.body_node
        assert body is not None
        assert _root(body).getAttribute("data-state") == "ready"
        assert len(_sci_marker_nodes(body)) == 2


@pytest.mark.parametrize(
    "max_rows,exc_type",
    [
        pytest.param(True, TypeError, id="bool"),
        pytest.param(-1, ValueError, id="negative"),
    ],
)
def test_scientific_invalid_max_rows_raises(max_rows: Any, exc_type: Any) -> None:
    props: dict[str, Any] = {"data": [{"x": 1, "v": 2}], "max_rows": max_rows}
    with pytest.raises(exc_type):
        TestRenderer.render(_page_for(ui_headless.LineChart, props))


@pytest.mark.parametrize(
    "bad_data",
    [
        pytest.param({"x": [1, 2], "v": [10]}, id="mismatched-columnar"),
        pytest.param(_sci_ndarray_0d(), id="ndarray-0d"),
        pytest.param(_sci_ndarray_3d(), id="ndarray-3d"),
    ],
)
def test_scientific_static_invalid_shapes_raise_value_error(bad_data: Any) -> None:
    with pytest.raises(ValueError):
        TestRenderer.render(_page_for(ui_headless.LineChart, {"data": bad_data}))


@pytest.mark.parametrize("bad_data", [{}, {"a": 1}, [1, 2, 3]], ids=["empty-dict", "scalar-dict", "scalars"])
def test_scientific_invalid_shapes_still_raise_type_error(bad_data: Any) -> None:
    with pytest.raises(TypeError):
        TestRenderer.render(_page_for(ui_headless.LineChart, {"data": bad_data}))


@pytest.mark.spec("REQ-UICHART-008")
@pytest.mark.parametrize(
    "source_kind,bad_kind",
    [
        pytest.param("signal", "mismatched", id="signal-mismatched"),
        pytest.param("signal", "ndarray-3d", id="signal-3d"),
        pytest.param("query_result", "mismatched", id="query-result-mismatched"),
        pytest.param("query_result", "ndarray-3d", id="query-result-3d"),
    ],
)
def test_scientific_live_bad_update_clears_chart_and_raises_value_error(source_kind: str, bad_kind: str) -> None:
    bad_data: Any = {"x": [1, 2], "v": [10]} if bad_kind == "mismatched" else _sci_ndarray_3d()
    rows_signal: Signal[Any] = Signal([{"x": 1, "v": 10}, {"x": 2, "v": 20}])
    query_result, _calls = _make_query_result(data=[{"x": 1, "v": 10}, {"x": 2, "v": 20}])
    data_value: Any = rows_signal if source_kind == "signal" else query_result
    props: dict[str, Any] = {"data": data_value, "x": "x", "y": "v"}
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with TestRenderer.render(_page_for(ui_headless.LineChart, props)) as result:
            body = result.body_node
            assert body is not None
            assert _root(body).getAttribute("data-state") == "ready"
            app_ctx.errors.clear()
            if source_kind == "signal":
                rows_signal.value = bad_data
            else:
                query_result.data.value = bad_data
            _flush(result)
            assert len([e for e in app_ctx.errors if isinstance(e, ValueError)]) == 1
            assert _root(body).getAttribute("data-state") == "empty"
            assert _by_tag(body, "svg") == []
    finally:
        _active_app_context.reset(token)
