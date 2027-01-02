from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TypedDict, assert_type

from webcompy.components import ComponentContext, ComponentGenerator
from webcompy.elements import div
from webcompy.flow import FlowUI, define_flow_component
from webcompy.router import Router
from webcompy.signal import ReadonlySignal, Signal
from webcompy_testing import TestRenderer


class TypingProps(TypedDict):
    label: str
    count: int


@dataclass
class TypingItem:
    id: int
    label: str


def test_define_flow_component_sync_and_async_overloads() -> None:
    @define_flow_component()
    def SyncOneArgFlow(ui: FlowUI) -> None:
        ui.mount(div["sync-one-arg"])

    @define_flow_component()
    async def AsyncOneArgFlow(ui: FlowUI) -> None:
        ui.mount(div["async-one-arg"])

    @define_flow_component()
    def SyncTwoArgFlow(ui: FlowUI, context: ComponentContext[TypingProps]) -> None:
        ui.mount(div[context.props["label"]])

    @define_flow_component()
    async def AsyncTwoArgFlow(ui: FlowUI, context: ComponentContext[TypingProps]) -> None:
        ui.mount(div[context.props["label"]])

    assert_type(SyncOneArgFlow, ComponentGenerator[Any])
    assert_type(AsyncOneArgFlow, ComponentGenerator[Any])
    assert_type(SyncTwoArgFlow, ComponentGenerator[TypingProps])
    assert_type(AsyncTwoArgFlow, ComponentGenerator[TypingProps])
    assert isinstance(SyncOneArgFlow, ComponentGenerator)
    assert isinstance(AsyncOneArgFlow, ComponentGenerator)
    assert isinstance(SyncTwoArgFlow, ComponentGenerator)
    assert isinstance(AsyncTwoArgFlow, ComponentGenerator)
    assert SyncOneArgFlow.custom_element_name == "sync-one-arg-flow"
    assert AsyncTwoArgFlow.custom_element_name == "async-two-arg-flow"


def test_router_page_wrapping_one_arg_flow_component() -> None:
    router = Router()

    @router.page("/x")
    @define_flow_component()
    def RoutableOneArgFlow(ui: FlowUI) -> None:
        ui.mount(div["routable-content"])

    assert_type(RoutableOneArgFlow, ComponentGenerator[Any])
    assert isinstance(RoutableOneArgFlow, ComponentGenerator)


def test_flowui_control_flow_and_input_typing() -> None:
    captured: dict[str, Any] = {}
    float_sig: Signal[float] = Signal(1.5)
    int_sig: Signal[int] = Signal(3)
    cond_sig: Signal[bool] = Signal(True)
    choice_sig: Signal[str] = Signal("a")
    items_sig: Signal[list[TypingItem]] = Signal([TypingItem(id=11, label="one"), TypingItem(id=22, label="two")])
    rows: list[dict[str, Any]] = [{"id": 1, "name": "Ada"}]

    def then_branch(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["typing-when-then"])

    def otherwise_branch(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["typing-when-otherwise"])

    def case_a(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["typing-switch-a"])

    def case_b(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["typing-switch-b"])

    def default_branch(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["typing-switch-default"])

    @define_flow_component("typing-flow-host")
    def TypingFlowHost(ui: FlowUI) -> None:
        float_slider = ui.slider(value=float_sig, min=0, max=10)
        assert_type(float_slider, Signal[float])
        captured["float_slider"] = float_slider
        int_slider = ui.slider(value=int_sig, min=0, max=10)
        assert_type(int_slider, Signal[int])
        captured["int_slider"] = int_slider

        when_result: None = ui.when(cond_sig, then_branch, otherwise_branch)
        captured["when_result"] = when_result
        switch_result: None = ui.switch(choice_sig, {"a": case_a, "b": case_b}, default=default_branch)
        captured["switch_result"] = switch_result
        each_result: None = ui.each(
            items_sig,
            lambda branch_ui, item: branch_ui.mount(div[str(item.id)]),
            key=lambda x: x.id,
        )
        captured["each_result"] = each_result

        def _on_select(keys: Any) -> None:
            captured.setdefault("events", []).append(keys)

        unselected: None = ui.data_table(rows, on_selection_change=_on_select)
        captured["unselected"] = unselected
        single_selection = ui.data_table(rows, selection="single", row_key="id", on_selection_change=_on_select)
        assert_type(single_selection, Signal[Any | None])
        captured["single"] = single_selection
        multi_selection = ui.data_table(rows, selection="multi", on_selection_change=_on_select)
        assert_type(multi_selection, Signal[list[Any]])
        captured["multi"] = multi_selection

        stream_signal = ui.write_stream(iter(["a", "b"]))
        assert_type(stream_signal, ReadonlySignal[str])
        captured["stream"] = stream_signal

    with TestRenderer.render(TypingFlowHost) as result:
        assert captured["float_slider"] is float_sig
        assert captured["int_slider"] is int_sig
        assert captured["when_result"] is None
        assert captured["switch_result"] is None
        assert captured["each_result"] is None
        assert result.find_by_text("typing-when-then") is not None
        assert result.find_by_text("typing-when-otherwise") is None
        assert result.find_by_text("typing-switch-a") is not None
        assert result.find_by_text("typing-switch-default") is None
        assert result.find_by_text("11") is not None
        assert result.find_by_text("22") is not None
        assert captured["unselected"] is None
        assert captured["single"].value is None
        assert captured["multi"].value == []
        assert captured["stream"].value == "ab"


class _TypingFigure:
    """Fake Matplotlib figure recording savefig calls."""

    def __init__(self) -> None:
        self.savefig_calls: list[dict[str, Any]] = []

    def savefig(
        self,
        buf: Any = None,
        format: str | None = None,
        dpi: int | None = None,
        bbox_inches: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Record the call and write PNG or SVG bytes to the buffer."""
        self.savefig_calls.append({"format": format, "dpi": dpi, "bbox_inches": bbox_inches, **kwargs})
        payload = b"<svg></svg>" if (format or "").lower() == "svg" else b"\x89PNG\r\n\x1a\n\x00typing-figure"
        if buf is not None and hasattr(buf, "write"):
            buf.write(payload)


def test_flow_typing_file_has_zero_ignore_directives() -> None:
    from pathlib import Path

    text = Path(__file__).read_text(encoding="utf-8")
    marker = "ign" + "ore"
    assert f"# type: {marker}" not in text
    assert f"# ty: {marker}" not in text
    assert f"# pyright: {marker}" not in text


def test_flowui_figure_dpi_close_figure_typing(monkeypatch: Any) -> None:
    import sys

    monkeypatch.delitem(sys.modules, "matplotlib.pyplot", raising=False)
    fig_obj = _TypingFigure()

    @define_flow_component("typing-flow-figure-sci-host")
    def TypingFigureHost(ui: FlowUI) -> None:
        ui.figure(fig_obj, dpi=150, close_figure=True)

    with TestRenderer.render(TypingFigureHost) as result:
        assert "webcompy-figure" in result.to_html()
        assert len(fig_obj.savefig_calls) == 1
        assert fig_obj.savefig_calls[0]["dpi"] == 150


def test_flowui_data_table_max_rows_typing() -> None:
    rows: list[dict[str, Any]] = [
        {"id": 1, "name": "Ada", "x": 0, "v": 10},
        {"id": 2, "name": "Bob", "x": 1, "v": 20},
        {"id": 3, "name": "Cid", "x": 2, "v": 30},
    ]
    captured: dict[str, Any] = {}

    @define_flow_component("typing-flow-table-sci-host")
    def TypingTableHost(ui: FlowUI) -> None:
        unselected: None = ui.data_table(rows, max_rows=2)
        captured["unselected"] = unselected
        single_selection = ui.data_table(rows, selection="single", row_key="id", max_rows=2)
        assert_type(single_selection, Signal[Any | None])
        captured["single"] = single_selection
        multi_selection = ui.data_table(rows, selection="multi", max_rows=2)
        assert_type(multi_selection, Signal[list[Any]])
        captured["multi"] = multi_selection

    with TestRenderer.render(TypingTableHost) as result:
        assert captured["unselected"] is None
        assert captured["single"].value is None
        assert captured["multi"].value == []
        assert "Cid" not in result.to_html()


def test_flowui_data_editor_and_charts_max_rows_typing() -> None:
    rows: list[dict[str, Any]] = [
        {"id": 1, "name": "Ada", "x": 0, "v": 10},
        {"id": 2, "name": "Bob", "x": 1, "v": 20},
        {"id": 3, "name": "Cid", "x": 2, "v": 30},
    ]
    captured: dict[str, Any] = {}

    @define_flow_component("typing-flow-editor-charts-sci-host")
    def TypingEditorChartsHost(ui: FlowUI) -> None:
        captured["editor"] = ui.data_editor(rows, max_rows=2)
        ui.line_chart(rows, max_rows=2)
        ui.bar_chart(rows, max_rows=2)
        ui.area_chart(rows, max_rows=2)
        ui.scatter_chart(rows, max_rows=2)

    with TestRenderer.render(TypingEditorChartsHost) as result:
        html_text = result.to_html()
        assert "webcompy-data-editor" in html_text
        assert "webcompy-line-chart" in html_text
        assert "webcompy-bar-chart" in html_text
        assert "webcompy-area-chart" in html_text
        assert "webcompy-scatter-chart" in html_text
        assert isinstance(captured["editor"], Signal)


def test_flowui_data_table_controlled_mode_typing() -> None:
    rows: list[dict[str, Any]] = [
        {"id": 1, "name": "Ada"},
        {"id": 2, "name": "Bob"},
    ]
    filter_sig: Signal[str] = Signal("")
    page_sig: Signal[int] = Signal(1)
    sort_by_sig: Signal[str | None] = Signal("name")
    sort_dir_sig: Signal[str] = Signal("ascending")
    total_sig: Signal[int] = Signal(10)
    loading_sig: Signal[bool] = Signal(False)
    fetching_sig: Signal[bool] = Signal(True)
    captured: dict[str, Any] = {}

    @define_flow_component("typing-flow-dt-controlled-host")
    def TypingControlledTableHost(ui: FlowUI) -> None:
        unselected: None = ui.data_table(
            rows,
            manual=True,
            manual_pagination=True,
            manual_sorting=True,
            manual_filtering=True,
            total_rows=total_sig,
            page=page_sig,
            on_page_change=lambda _p: None,
            filter_query=filter_sig,
            on_filter_change=lambda _q: None,
            filter_debounce_ms=150,
            sort_by=sort_by_sig,
            sort_direction=sort_dir_sig,
            on_sort_change=lambda _k, _d: None,
            on_export=lambda: None,
            loading=loading_sig,
            fetching=fetching_sig,
        )
        captured["unselected"] = unselected
        single_sel = ui.data_table(
            rows,
            selection="single",
            manual=True,
            total_rows=10,
            page=page_sig,
            on_page_change=lambda _p: None,
            filter_query=filter_sig,
            filter_debounce_ms=0,
            loading=False,
            fetching=False,
        )
        assert_type(single_sel, Signal[Any | None])
        captured["single"] = single_sel
        multi_sel = ui.data_table(
            rows,
            selection="multi",
            manual_pagination=True,
            manual_sorting=False,
            manual_filtering=False,
            total_rows=10,
            sort_by="name",
            sort_direction="descending",
            on_sort_change=lambda _k, _d: None,
            on_filter_change=lambda _q: None,
            on_export=lambda: None,
        )
        assert_type(multi_sel, Signal[list[Any]])
        captured["multi"] = multi_sel

    with TestRenderer.render(TypingControlledTableHost) as result:
        assert "Updating…" in result.to_html()
        assert captured["unselected"] is None
        assert captured["single"].value is None
        assert captured["multi"].value == []
