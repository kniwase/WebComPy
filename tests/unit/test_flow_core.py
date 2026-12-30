"""Unit tests for the flow decorator, mount mapping, slot projection, and container unwinding."""

from __future__ import annotations

from typing import Any, TypedDict

import pytest

from webcompy.components import ComponentContext, ComponentGenerator, WebComPyComponentException, define_component
from webcompy.elements import div, slot, span
from webcompy.flow import FlowUI, define_flow_component
from webcompy_testing import TestRenderer


class UnitFlowProps(TypedDict):
    """Props carried by the two-argument unit flow builder."""

    name: str


def _wrapper_div(result: Any) -> Any:
    for node in result.query_selector_all("div"):
        if "main" in (node.getAttribute("class") or "").split():
            return node
    raise AssertionError("No wrapper div with class 'main' was rendered")


def test_decorator_derives_tag_and_returns_component_generator() -> None:
    @define_flow_component()
    def UnitDerivedFlow(ui: FlowUI) -> None:
        ui.mount(div["unit-derived-content"])

    assert isinstance(UnitDerivedFlow, ComponentGenerator)
    assert UnitDerivedFlow.custom_element_name == "unit-derived-flow"

    with TestRenderer.render(UnitDerivedFlow) as result:
        assert result.find_by_text("unit-derived-content") is not None


def test_decorator_explicit_tag_display_and_cls_reach_host_element() -> None:
    @define_flow_component("unit-flow-explicit", display="flex", cls="unit-host-cls")
    def UnitExplicitFlow(ui: FlowUI) -> None:
        ui.mount(div["unit-explicit-content"])

    assert UnitExplicitFlow.custom_element_name == "unit-flow-explicit"
    assert UnitExplicitFlow.display == "flex"

    with TestRenderer.render(UnitExplicitFlow) as result:
        host = result.query_selector("unit-flow-explicit")
        assert host is not None
        assert "unit-host-cls" in (host.getAttribute("class") or "").split()
        assert result.find_by_text("unit-explicit-content") is not None


def test_decorator_two_argument_builder_receives_typed_props() -> None:
    @define_flow_component("unit-flow-props-host")
    def UnitPropsFlow(ui: FlowUI, context: ComponentContext[UnitFlowProps]) -> None:
        ui.mount(div[context.props["name"]])

    assert UnitPropsFlow.custom_element_name == "unit-flow-props-host"

    @define_component("unit-flow-props-root")
    def PropsRoot(context: ComponentContext[None]) -> Any:
        return UnitPropsFlow(UnitFlowProps(name="unit-props-value"))

    with TestRenderer.render(PropsRoot) as result:
        assert result.find_by_text("unit-props-value") is not None


def test_single_word_builder_name_raises_component_exception() -> None:
    with pytest.raises(WebComPyComponentException):

        @define_flow_component()
        def Counter(ui: FlowUI) -> None:
            ui.mount(div["unit-counter-content"])


def test_bare_decorator_without_parentheses_raises_component_exception() -> None:
    def bare_builder(ui: FlowUI) -> None:
        ui.mount(div["unit-bare-content"])

    bare_decorator: Any = define_flow_component
    with pytest.raises(WebComPyComponentException):
        bare_decorator(bare_builder)


def test_container_stack_unwinds_without_appending_partial_container_on_exception() -> None:
    @define_flow_component("unit-flow-container-host")
    def ContainerHost(ui: FlowUI) -> None:
        any_ui: Any = ui
        try:
            with any_ui.columns(2):
                ui.mount(div["partial-container-content"])
                raise RuntimeError("boom")
        except RuntimeError:
            pass
        ui.mount(div["after-unwind-content"])

    with TestRenderer.render(ContainerHost) as result:
        html_text = result.to_html()
        assert "after-unwind-content" in html_text
        assert "partial-container-content" not in html_text


def test_mount_without_kwargs_renders_zero_arg_generator_without_wrapper_div() -> None:
    @define_component("unit-flow-mount-inner")
    def MountInner(context: ComponentContext[None]) -> Any:
        return div(id="unit-bare-inner")["bare-inner"]

    @define_flow_component("unit-flow-bare-host")
    def BareMountHost(ui: FlowUI) -> None:
        ui.mount(MountInner)

    with TestRenderer.render(BareMountHost) as result:
        divs = result.query_selector_all("div")
        assert len(divs) == 1
        assert divs[0].getAttribute("id") == "unit-bare-inner"
        assert result.find_by_text("bare-inner") is not None


def test_mount_with_layout_kwargs_wraps_element_target_with_css_and_cls() -> None:
    @define_flow_component("unit-flow-styled-host")
    def StyledMountHost(ui: FlowUI) -> None:
        ui.mount(
            div(id="unit-styled-inner")["styled-inner"],
            grow=0,
            shrink=0,
            span=2,
            width="100%",
            height="auto",
            align="center",
            justify="start",
            padding="8px",
            cls="main",
        )

    with TestRenderer.render(StyledMountHost) as result:
        wrapper = _wrapper_div(result)
        style_text = wrapper.getAttribute("style") or ""
        for expected_style in (
            "grid-column: span 2",
            "flex-grow: 0",
            "flex-shrink: 0",
            "width: 100%",
            "height: auto",
            "align-self: center",
            "justify-self: start",
            "padding: 8px",
        ):
            assert expected_style in style_text
        inner = result.find_by_attribute("id", "unit-styled-inner")
        assert inner is not None
        assert result.find_by_text("styled-inner") is not None


def test_mount_rejects_invalid_layout_values() -> None:
    invalid_cases: list[dict[str, Any]] = [
        {"span": 0},
        {"span": True},
        {"span": 1.5},
        {"grow": -1},
        {"grow": True},
        {"shrink": -1},
        {"shrink": True},
        {"shrink": 10**400},
    ]

    def make_bad_host(bound_kwargs: dict[str, Any], tag: str) -> Any:
        @define_flow_component(tag)
        def BadMountHost(ui: FlowUI) -> None:
            any_ui: Any = ui
            any_ui.mount(div["unit-bad-target"], **bound_kwargs)

        return BadMountHost

    for index, kwargs in enumerate(invalid_cases):
        bad_host = make_bad_host(kwargs, f"unit-flow-bad-{index}")
        with pytest.raises(ValueError), TestRenderer.render(bad_host):
            pass


def test_mount_rejects_non_element_non_generator_target_with_type_error() -> None:
    @define_flow_component("unit-flow-bad-type")
    def BadTypeHost(ui: FlowUI) -> None:
        any_ui: Any = ui
        any_ui.mount(123)

    with pytest.raises(TypeError), TestRenderer.render(BadTypeHost):
        pass


def test_slot_projects_default_and_named_parent_content() -> None:
    @define_flow_component("unit-flow-slot-host")
    def SlotHost(ui: FlowUI) -> None:
        ui.slot()
        ui.slot("header")

    @define_component("unit-flow-slot-root")
    def SlotRoot(context: ComponentContext[None]) -> Any:
        return SlotHost()[slot("header")[span["unit-slot-header"]], span["unit-slot-default"]]

    with TestRenderer.render(SlotRoot) as result:
        assert result.find_by_text("unit-slot-default") is not None
        assert result.find_by_text("unit-slot-header") is not None
