"""Acceptance tests tracing scientific data adapter requirements across UI and FlowUI."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from datetime import datetime
from types import SimpleNamespace
from typing import Any, cast

import pytest

import webcompy.ui as ui
from webcompy.components import ComponentContext, define_component
from webcompy.flow import FlowUI, define_flow_component
from webcompy.signal import Signal
from webcompy_testing import TestRenderer, VirtualDOMEvent

PNG_BYTES = b"\x89PNG\r\n\x1a\nfake-png-payload"
SVG_BYTES = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"></svg>'


class NAType:
    """Stand-in for pandas missing value sentinel."""

    def __repr__(self) -> str:
        return "<NA>"


class NaTType:
    """Stand-in for pandas missing timestamp sentinel."""

    def __repr__(self) -> str:
        return "NaT"


class Timestamp:
    """Stand-in for pandas Timestamp exposing to_pydatetime()."""

    def __init__(self, value: datetime) -> None:
        self.value = value

    def to_pydatetime(self) -> datetime:
        return self.value


class FakeNumpyScalar:
    """Stand-in for a NumPy 0D scalar."""

    def __init__(self, value: Any) -> None:
        self.value = value
        self.dtype = "int64"
        self.ndim = 0

    def item(self) -> Any:
        return self.value


class FakePandasFrame:
    """Duck-typed pandas DataFrame stand-in."""

    def __init__(self, rows: list[dict[str, Any]], columns: list[str]) -> None:
        self.rows = rows
        self.columns = list(columns)
        self.dtypes = {name: "object" for name in columns}

    def iterrows(self) -> list[tuple[int, dict[str, Any]]]:
        return list(enumerate(self.rows))

    def to_dict(self, orient: str = "records") -> list[dict[str, Any]]:
        assert orient == "records"
        return [dict(row) for row in self.rows]


class FakePolarsFrame:
    """Duck-typed polars DataFrame stand-in."""

    def __init__(self, rows: list[dict[str, Any]], columns: list[str]) -> None:
        self.rows = rows
        self.columns = list(columns)

    def to_dicts(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self.rows]


class FakePyArrowTable:
    """Duck-typed PyArrow Table stand-in."""

    def __init__(self, rows: list[dict[str, Any]], columns: list[str]) -> None:
        self.rows = rows
        self.column_names = list(columns)

    def to_pylist(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self.rows]


class FakeArrowTableBytes:
    """Duck-typed ArrowTableBytes wrapper stand-in."""

    def __init__(self, table: FakePyArrowTable) -> None:
        self.data = b"arrow-ipc"
        self.table = table

    def to_pyarrow(self) -> FakePyArrowTable:
        return self.table


class FakeNdarray:
    """Duck-typed NumPy ndarray stand-in."""

    def __init__(self, data: Any, *, ndim: int, shape: tuple[int, ...]) -> None:
        self.data = data
        self.ndim = ndim
        self.shape = shape

    def tolist(self) -> Any:
        return self.data


class FakeMatplotlibFigure:
    """Duck-typed Matplotlib Figure stand-in."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def savefig(self, target: Any, **kwargs: Any) -> None:
        self.calls.append(dict(kwargs))
        fmt = kwargs.get("format", "png")
        target.write(SVG_BYTES if fmt == "svg" else PNG_BYTES)


class FakeMatplotlibAxes:
    """Duck-typed Matplotlib Axes stand-in."""

    def __init__(self, figure: FakeMatplotlibFigure) -> None:
        self.figure = figure


class FakePilImage:
    """Duck-typed PIL Image stand-in."""

    def __init__(self) -> None:
        self.size = (2, 2)
        self.mode = "RGB"
        self.formats: list[str] = []

    def save(self, target: Any, format: str | None = None, **kwargs: Any) -> None:
        self.formats.append(format or "PNG")
        target.write(PNG_BYTES)


def find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current is None:
            continue
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children is not None:
            for idx in range(children.length - 1, -1, -1):
                stack.append(children[idx])
    return found


def by_tag(root: Any, tag: str) -> list[Any]:
    lowered = tag.lower()
    return find_all(root, lambda n: str(getattr(n, "nodeName", "")).lower() == lowered)


def header_texts(root: Any) -> list[str]:
    return [(node.textContent or "").strip() for node in by_tag(root, "th")]


def body_rows(root: Any) -> list[list[str]]:
    tbodies = by_tag(root, "tbody")
    if not tbodies:
        return []
    return [[(td.textContent or "").strip() for td in by_tag(tr, "td")] for tr in by_tag(tbodies[0], "tr")]


def click_button(root: Any, label: str) -> None:
    target = label.lower()
    buttons = find_all(
        root,
        lambda n: (
            str(getattr(n, "nodeName", "")).lower() == "button"
            and (target in (n.textContent or "").lower() or target in (n.getAttribute("aria-label") or "").lower())
        ),
    )
    assert buttons, f"button matching {label!r} not found"
    buttons[0].dispatchEvent(VirtualDOMEvent("click"))


def render_component(component: Any, props: dict[str, Any], tag: str) -> Any:
    @define_component(custom_element_name=tag)
    def Page(context: ComponentContext[None]) -> Any:
        return component(cast("Any", dict(props)))

    return TestRenderer.render(Page)


@pytest.mark.spec("TEST-UIDATA-009")
def test_acceptance_data_table_scientific_adapters() -> None:
    rows = [
        {
            "id": 1,
            "when": Timestamp(datetime(2026, 1, 2, 3, 4)),
            "score": FakeNumpyScalar(10),
            "note": NAType(),
        },
        {"id": 2, "when": NaTType(), "score": FakeNumpyScalar(20), "note": "ok"},
        {"id": 3, "when": NaTType(), "score": FakeNumpyScalar(30), "note": "cap"},
    ]
    with render_component(
        ui.DataTable,
        {"data": FakePandasFrame(rows, ["id", "when", "score", "note"]), "max_rows": 2},
        "acc-sci-table-pandas",
    ) as result:
        assert header_texts(result.body_node) == ["id", "when", "score", "note"]
        parsed = body_rows(result.body_node)
        assert len(parsed) == 2
        assert "2026-01-02" in parsed[0][1]
        assert parsed[0][2] == "10"
        assert parsed[0][3] == ""

    with render_component(
        ui.DataTable,
        {"data": FakeArrowTableBytes(FakePyArrowTable([{"k": "a", "v": 1}], ["k", "v"]))},
        "acc-sci-table-arrow",
    ) as result:
        assert header_texts(result.body_node) == ["k", "v"]
        assert body_rows(result.body_node) == [["a", "1"]]

    with render_component(
        ui.DataTable,
        {"data": FakePolarsFrame([{"p": 7}], ["p"])},
        "acc-sci-table-polars",
    ) as result:
        assert body_rows(result.body_node) == [["7"]]

    with render_component(
        ui.DataTable,
        {"data": FakeNdarray([[1, 2], [3, 4]], ndim=2, shape=(2, 2))},
        "acc-sci-table-2d",
    ) as result:
        assert header_texts(result.body_node) == ["col_0", "col_1"]
        assert body_rows(result.body_node) == [["1", "2"], ["3", "4"]]

    with render_component(
        ui.DataTable,
        {"data": {"x": [1, 2], "y": [3, 4]}},
        "acc-sci-table-columnar",
    ) as result:
        assert header_texts(result.body_node) == ["x", "y"]
        assert body_rows(result.body_node) == [["1", "3"], ["2", "4"]]

    with render_component(
        ui.DataTable,
        {"data": FakePandasFrame([], ["id", "name"]), "exportable": True, "empty_message": "Empty"},
        "acc-sci-table-zero",
    ) as result:
        assert header_texts(result.body_node) == ["id", "name"]
        assert "Empty" in result.to_html()
        click_button(result.body_node, "export")
        assert result.download_port is not None
        assert result.download_port.downloads[0].data == b"id,name\r\n"

    for bad_max_rows, exc in ((True, TypeError), (-1, ValueError)):
        with (
            pytest.raises(exc),
            render_component(ui.DataTable, {"data": [], "max_rows": bad_max_rows}, "acc-sci-table-bad-max"),
        ):
            pass

    for bad_data, exc in (
        ({}, TypeError),
        ({"a": 1}, TypeError),
        ([1, 2, 3], TypeError),
        ({"a": [1], "b": [1, 2]}, ValueError),
        (FakeNdarray(1, ndim=0, shape=()), ValueError),
        (FakeNdarray([[[1]]], ndim=3, shape=(1, 1, 1)), ValueError),
    ):
        with pytest.raises(exc), render_component(ui.DataTable, {"data": bad_data}, "acc-sci-table-bad-data"):
            pass


@pytest.mark.spec("TEST-UICHART-008")
def test_acceptance_charts_scientific_adapters() -> None:
    one_d = FakeNdarray([10, 20, 30], ndim=1, shape=(3,))
    for idx, chart in enumerate((ui.LineChart, ui.BarChart, ui.AreaChart, ui.ScatterChart)):
        with render_component(chart, {"data": one_d}, f"acc-sci-chart-1d-{idx}") as result:
            series_nodes = find_all(result.body_node, lambda n: n.getAttribute("data-series-index") is not None)
            assert series_nodes
            assert {n.getAttribute("data-series-index") for n in series_nodes} == {"0"}

    with render_component(
        ui.LineChart,
        {"data": {"x": [0, 1, 2], "y": [10, 20, 30]}, "x": "x", "y": "y", "max_rows": 2},
        "acc-sci-chart-max",
    ) as result:
        markers = find_all(
            result.body_node,
            lambda n: str(getattr(n, "nodeName", "")).lower() == "circle" and n.getAttribute("tabindex") == "0",
        )
        assert len(markers) == 2

    with (
        pytest.raises(ValueError),
        render_component(ui.LineChart, {"data": {"a": [1], "b": [1, 2]}}, "acc-sci-chart-mismatch"),
    ):
        pass

    with pytest.raises(TypeError), render_component(ui.LineChart, {"data": {"a": 1}}, "acc-sci-chart-scalar-map"):
        pass


@pytest.mark.spec("TEST-UIEDIT-018")
def test_acceptance_data_editor_scientific_adapters() -> None:
    changes: list[list[dict[str, Any]]] = []
    with render_component(
        ui.DataEditor,
        {
            "value": FakePandasFrame([{"name": "Ada"}, {"name": "Grace"}, {"name": "Linus"}], ["name"]),
            "max_rows": 2,
            "on_change": changes.append,
        },
        "acc-sci-editor-pandas",
    ) as result:
        assert header_texts(result.body_node) == ["name"]
        inputs = by_tag(result.body_node, "input")
        assert len(inputs) == 2
        inputs[0].value = "Alicia"
        inputs[0].dispatchEvent(VirtualDOMEvent("input"))
        assert changes[-1] == [{"name": "Alicia"}, {"name": "Grace"}]

    reset_token: Signal[int] = Signal(0)
    with render_component(
        ui.DataEditor,
        {
            "value": FakePandasFrame([], ["id", "name"]),
            "num_rows": "dynamic",
            "reset_token": reset_token,
        },
        "acc-sci-editor-zero",
    ) as result:
        assert header_texts(result.body_node) == ["id", "name"]
        click_button(result.body_node, "add row")
        assert len(by_tag(result.body_node, "tr")) == 2
        reset_token.value = 1
        assert header_texts(result.body_node) == ["id", "name"]

    with render_component(
        ui.DataEditor,
        {"value": {"a": []}},
        "acc-sci-editor-empty-colmap",
    ) as result:
        assert 'data-state="empty"' in result.to_html()
        assert header_texts(result.body_node) == ["a"]


@pytest.mark.spec("TEST-UISCI-008")
def test_acceptance_figure_scientific_coercion(monkeypatch: pytest.MonkeyPatch) -> None:
    fig = FakeMatplotlibFigure()
    axes = FakeMatplotlibAxes(fig)
    monkeypatch.delitem(sys.modules, "matplotlib.pyplot", raising=False)
    with render_component(
        ui.Figure,
        {"src": axes, "alt": "Axes plot", "dpi": 150, "close_figure": True, "mime_type": "image/svg+xml"},
        "acc-sci-figure-axes",
    ) as result:
        assert "matplotlib.pyplot" not in sys.modules
        assert len(fig.calls) == 1
        assert fig.calls[0]["dpi"] == 150
        assert fig.calls[0]["format"] == "svg"
        click_button(result.body_node, "download")
        assert result.download_port is not None
        assert result.download_port.downloads[0].mime_type == "image/svg+xml"
        assert len(fig.calls) == 1

    closed: list[Any] = []
    monkeypatch.setitem(sys.modules, "matplotlib.pyplot", cast("Any", SimpleNamespace(close=closed.append)))
    fig2 = FakeMatplotlibFigure()
    with render_component(
        ui.Figure,
        {"src": fig2, "alt": "Fallback", "mime_type": "image/jpeg", "close_figure": True},
        "acc-sci-figure-fallback",
    ) as result:
        assert closed == [fig2]
        click_button(result.body_node, "download")
        assert result.download_port is not None
        assert result.download_port.downloads[0].mime_type == "image/png"
        assert len(fig2.calls) == 1

    pil = FakePilImage()
    with render_component(ui.Figure, {"src": pil, "alt": "PIL image"}, "acc-sci-figure-pil") as result:
        click_button(result.body_node, "download")
        assert result.download_port is not None
        assert result.download_port.downloads[0].mime_type == "image/png"
        assert pil.formats == ["PNG"]


@pytest.mark.spec("TEST-FLOW-011")
def test_acceptance_flow_ui_scientific_dispatch_and_options(monkeypatch: pytest.MonkeyPatch) -> None:
    closed: list[Any] = []
    monkeypatch.setitem(sys.modules, "matplotlib.pyplot", cast("Any", SimpleNamespace(close=closed.append)))
    fig = FakeMatplotlibFigure()
    fig_explicit = FakeMatplotlibFigure()

    @define_flow_component(custom_element_name="acc-sci-flow-host")
    def FlowHost(flow: FlowUI) -> None:
        flow.write(FakePandasFrame([{"c": 1}], ["c"]))
        flow.write(FakeNdarray([5, 6], ndim=1, shape=(2,)))
        flow.write(FakeNdarray([[[1]]], ndim=3, shape=(1, 1, 1)))
        flow.write({"col_a": [1, 2], "col_b": [3, 4]})
        flow.write(fig)
        flow.write(FakePilImage())
        flow.figure(fig_explicit, dpi=150, close_figure=True)
        flow.data_table([{"id": i} for i in range(4)], max_rows=2)
        flow.line_chart([{"x": i, "y": i} for i in range(4)], x="x", y="y", max_rows=2)
        with flow.parameter_form(on_apply=lambda _vals: None):
            flow.data_editor(FakePandasFrame([], ["id", "label"]), name="rows", num_rows="dynamic")

    with TestRenderer.render(FlowHost) as result:
        html_out = result.to_html()
        assert "webcompy-data-table" in html_out
        assert "webcompy-json-viewer" in html_out
        assert "webcompy-figure" in html_out
        assert closed == [fig_explicit]
        assert fig_explicit.calls[0]["dpi"] == 150
        assert "id" in header_texts(result.body_node)
        assert "label" in header_texts(result.body_node)
        markers = find_all(
            result.body_node,
            lambda n: str(getattr(n, "nodeName", "")).lower() == "circle" and n.getAttribute("tabindex") == "0",
        )
        assert len(markers) == 2
        assert cast("Sequence[Any]", by_tag(result.body_node, "table"))
