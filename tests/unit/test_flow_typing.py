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
