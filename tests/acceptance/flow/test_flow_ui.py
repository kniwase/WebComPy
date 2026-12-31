"""Acceptance tests for imperative flow components, routing interop, and element interop."""

from __future__ import annotations

import asyncio
import contextlib
import re
from collections.abc import Coroutine
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, TypedDict, assert_type, cast

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, ComponentGenerator, WebComPyComponentException, define_component
from webcompy.di import provide
from webcompy.elements import div, slot, span
from webcompy.exception import WebComPyException
from webcompy.flow import FlowUI, define_flow_component
from webcompy.forms import Field, use_field
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY
from webcompy.reactive_view import reactive_view
from webcompy.router import Router, RouterView, SubRouter
from webcompy.signal import Computed, ReadonlySignal, Signal
from webcompy_testing import (
    FakeAsyncSchedulerPort,
    FakeHistoryPort,
    TestRenderer,
    VirtualDOMEvent,
    create_test_app,
    render_app_html,
    run_sync,
)


class UserProps(TypedDict):
    """Props carried by the two-argument flow panel used in these tests."""

    name: str


def _make_router() -> Router:
    return Router(history=FakeHistoryPort(mode="history"), preload=False)


def _router_root(tag: str) -> Any:
    @define_component(custom_element_name=tag)
    def RouterRoot(context: ComponentContext[None]) -> Any:
        return RouterView()

    return RouterRoot


def _render_ssr(root: Any, router: Router, path: str) -> str:
    app = WebComPyApp(root_component=root, router=router, config=WebComPyAppConfig(base_url="/"))
    return render_app_html(
        app,
        path,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )


def _find_div_tag(html_text: str, class_name: str) -> str:
    for match in re.finditer(r"<div\b[^>]*>", html_text):
        tag = match.group(0)
        class_match = re.search(r'class="([^"]*)"', tag)
        if class_match is not None and class_name in class_match.group(1).split():
            return tag
    raise AssertionError(f"No div with class {class_name!r} in rendered html")


@pytest.mark.spec("TEST-FLOW-001")
def test_sync_flow_component_derives_tag_and_renders() -> None:
    @define_flow_component()
    def SalesDashboard(ui: FlowUI) -> None:
        ui.mount(div["sales-dashboard-content"])

    assert isinstance(SalesDashboard, ComponentGenerator)
    assert SalesDashboard.custom_element_name == "sales-dashboard"

    with TestRenderer.render(SalesDashboard) as result:
        host = result.query_selector("sales-dashboard")
        assert host is not None
        assert result.find_by_text("sales-dashboard-content") is not None


@pytest.mark.spec("TEST-FLOW-001")
def test_async_two_argument_flow_component_derives_tag_and_renders_props() -> None:
    @define_flow_component()
    async def UserPanel(ui: FlowUI, context: ComponentContext[UserProps]) -> None:
        ui.mount(div[context.props["name"]])

    assert isinstance(UserPanel, ComponentGenerator)
    assert UserPanel.custom_element_name == "user-panel"

    @define_component("flow001-user-root")
    def UserRoot(context: ComponentContext[None]) -> Any:
        return UserPanel(UserProps(name="Ada Flow"))

    with TestRenderer.render(UserRoot) as result:
        host = result.query_selector("user-panel")
        assert host is not None
        assert result.find_by_text("Ada Flow") is not None


@pytest.mark.spec("TEST-FLOW-001")
def test_single_word_and_bare_flow_decorators_raise_component_exception() -> None:
    with pytest.raises(WebComPyComponentException):

        @define_flow_component()
        def Counter(ui: FlowUI) -> None:
            ui.mount(div["counter-content"])

    def bare_builder(ui: FlowUI) -> None:
        ui.mount(div["bare-content"])

    bare_decorator: Any = define_flow_component
    with pytest.raises(WebComPyComponentException):
        bare_decorator(bare_builder)


@pytest.mark.spec("TEST-FLOW-001")
def test_explicit_tag_display_and_cls_apply_to_host_element() -> None:
    @define_flow_component("flow001-explicit-host", display="block", cls="flow001-page")
    def ExplicitHost(ui: FlowUI) -> None:
        ui.mount(div["explicit-content"])

    assert ExplicitHost.custom_element_name == "flow001-explicit-host"
    assert ExplicitHost.display == "block"

    with TestRenderer.render(ExplicitHost) as result:
        host = result.query_selector("flow001-explicit-host")
        assert host is not None
        assert "flow001-page" in (host.getAttribute("class") or "").split()
        assert result.find_by_text("explicit-content") is not None


@pytest.mark.spec("TEST-FLOW-002")
def test_router_and_subrouter_decorators_stack_outside_flow_components() -> None:
    router = _make_router()

    @router.page("/metrics")
    @define_flow_component(display="block", cls="flow002-page")
    def MetricsPage(ui: FlowUI) -> None:
        ui.mount(div["metrics-content"])

    assert MetricsPage.custom_element_name == "metrics-page"
    assert MetricsPage.display == "block"

    sub = SubRouter(prefix="/docs")

    @sub.page("/guide")
    @define_flow_component("flow002-guide-host")
    def GuidePage(ui: FlowUI) -> None:
        ui.mount(div["guide-content"])

    @sub.layout
    @define_flow_component("flow002-docs-layout")
    def DocsLayout(ui: FlowUI) -> None:
        ui.mount(div["docs-layout-marker"])
        ui.mount(RouterView())

    router.include_router(sub)

    @router.not_found
    @define_flow_component("flow002-missing-host")
    def MissingPage(ui: FlowUI) -> None:
        ui.mount(div["missing-content"])

    metrics_html = _render_ssr(_router_root("flow002-root-metrics"), router, "/metrics")
    assert "<metrics-page" in metrics_html
    assert "metrics-content" in metrics_html
    assert "flow002-page" in metrics_html

    guide_html = _render_ssr(_router_root("flow002-root-guide"), router, "/docs/guide")
    assert "docs-layout-marker" in guide_html
    assert "guide-content" in guide_html

    missing_html = _render_ssr(_router_root("flow002-root-missing"), router, "/no-such-flow-route")
    assert "missing-content" in missing_html


@pytest.mark.spec("TEST-FLOW-002")
def test_outer_router_host_option_on_flow_component_raises_router_exception() -> None:
    router = _make_router()

    with pytest.raises(WebComPyException, match="cls") as excinfo:

        @router.page("/bad", cls="x")
        @define_flow_component("flow002-bad-host")
        def BadPage(ui: FlowUI) -> None:
            ui.mount(div["bad-content"])

    assert type(excinfo.value).__name__ == "WebComPyRouterException"


@pytest.mark.spec("TEST-FLOW-003")
def test_flow_component_renders_inside_reactive_view() -> None:
    @define_flow_component("flow003-reactive-host")
    def ReactiveFlowHost(ui: FlowUI) -> None:
        ui.mount(div["flow-in-reactive"])

    @define_component("flow003-reactive-root")
    def ReactiveRoot(context: ComponentContext[None]) -> Any:
        with reactive_view:
            return div[ReactiveFlowHost()]

    with TestRenderer.render(ReactiveRoot) as result:
        assert result.query_selector("flow003-reactive-host") is not None
        assert result.find_by_text("flow-in-reactive") is not None


@pytest.mark.spec("TEST-FLOW-003")
def test_ui_slot_projects_parent_default_and_named_content() -> None:
    @define_flow_component("flow003-slot-host")
    def SlotReceiver(ui: FlowUI) -> None:
        ui.slot()
        ui.slot("header")

    @define_component("flow003-slot-root")
    def SlotRoot(context: ComponentContext[None]) -> Any:
        return SlotReceiver()[slot("header")[span["slot-header-003"]], span["slot-default-003"]]

    with TestRenderer.render(SlotRoot) as result:
        assert result.find_by_text("slot-default-003") is not None
        assert result.find_by_text("slot-header-003") is not None


@pytest.mark.spec("TEST-FLOW-003")
def test_ui_mount_router_view_without_kwargs_renders_without_wrapper_div() -> None:
    router = _make_router()

    @router.page("/inner003")
    def InnerPage003(context: ComponentContext[Any]) -> Any:
        return div(id="inner-003")["inner-content-003"]

    @define_flow_component("flow003-bare-host")
    def BareMountHost(ui: FlowUI) -> None:
        ui.mount(RouterView())

    @define_component("flow003-bare-root")
    def BareRoot(context: ComponentContext[None]) -> Any:
        return BareMountHost()

    html_text = _render_ssr(BareRoot, router, "/inner003")
    assert "inner-content-003" in html_text
    assert (
        re.search(r"<flow003-bare-host[^>]*>[^<]*(?:<inner003-page[^>]*>[^<]*)?<div[^>]*\bid=\"inner-003\"", html_text)
        is not None
    )


@pytest.mark.spec("TEST-FLOW-003")
def test_ui_mount_router_view_with_layout_kwargs_applies_wrapper_div_and_css() -> None:
    router = _make_router()

    @router.page("/inner003s")
    def InnerPage003Styled(context: ComponentContext[Any]) -> Any:
        return div(id="inner-003s")["inner-content-003s"]

    @define_flow_component("flow003-styled-host")
    def StyledMountHost(ui: FlowUI) -> None:
        ui.mount(
            RouterView(),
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

    @define_component("flow003-styled-root")
    def StyledRoot(context: ComponentContext[None]) -> Any:
        return StyledMountHost()

    html_text = _render_ssr(StyledRoot, router, "/inner003s")
    assert "inner-content-003s" in html_text

    wrapper_tag = _find_div_tag(html_text, "main")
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
        assert expected_style in wrapper_tag
    assert html_text.index(wrapper_tag) < html_text.index('id="inner-003s"')


@pytest.mark.spec("TEST-FLOW-003")
def test_ui_mount_rejects_invalid_layout_values_and_targets() -> None:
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
            any_ui.mount(div["bad-target"], **bound_kwargs)

        return BadMountHost

    for index, kwargs in enumerate(invalid_cases):
        bad_host = make_bad_host(kwargs, f"flow003-bad-{index}")
        with pytest.raises(ValueError), TestRenderer.render(bad_host):
            pass

    @define_flow_component("flow003-bad-type")
    def BadTypeHost(ui: FlowUI) -> None:
        any_ui: Any = ui
        any_ui.mount(123)

    with pytest.raises(TypeError), TestRenderer.render(BadTypeHost):
        pass


def _acc_is_hidden(node: Any) -> bool:
    current = node
    while current is not None:
        getter = getattr(current, "getAttribute", None)
        if getter is not None and getter("hidden") is not None:
            return True
        current = getattr(current, "parentNode", None)
    return False


def _acc_click_button(result: Any, label: str) -> None:
    for node in result.query_selector_all("button"):
        if (node.textContent or "").strip().lower() == label.lower():
            node.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
            return
    raise AssertionError(f"expected a button labelled {label!r}")


def _acc_inputs(result: Any, input_type: str) -> list[Any]:
    return [node for node in result.query_selector_all("input") if node.getAttribute("type") == input_type]


@pytest.mark.spec("TEST-FLOW-004")
def test_flow_show_toggles_hidden_and_accepts_static_inputs() -> None:
    cond: Signal[bool] = Signal(False)
    builder_calls = [0]

    @define_flow_component("flow004-show-host")
    def ShowHost(ui: FlowUI) -> None:
        builder_calls[0] += 1
        with ui.show(cond):
            ui.mount(div(id="flow004-show-marker")["flow004-show-content"])

    with TestRenderer.render(ShowHost) as result:
        marker = result.find_by_attribute("id", "flow004-show-marker")
        assert marker is not None
        assert result.find_by_text("flow004-show-content") is not None
        assert _acc_is_hidden(marker) is True
        cond.value = True
        marker = result.find_by_attribute("id", "flow004-show-marker")
        assert marker is not None
        assert _acc_is_hidden(marker) is False
        cond.value = False
        marker = result.find_by_attribute("id", "flow004-show-marker")
        assert marker is not None
        assert _acc_is_hidden(marker) is True
    assert builder_calls == [1]

    @define_flow_component("flow004-show-static-true")
    def ShowStaticTrue(ui: FlowUI) -> None:
        with ui.show(True):
            ui.mount(div(id="flow004-static-true")["flow004-static-true-content"])

    with TestRenderer.render(ShowStaticTrue) as result:
        marker = result.find_by_attribute("id", "flow004-static-true")
        assert marker is not None
        assert _acc_is_hidden(marker) is False

    @define_flow_component("flow004-show-static-false")
    def ShowStaticFalse(ui: FlowUI) -> None:
        with ui.show(False):
            ui.mount(div(id="flow004-static-false")["flow004-static-false-content"])

    with TestRenderer.render(ShowStaticFalse) as result:
        marker = result.find_by_attribute("id", "flow004-static-false")
        assert marker is not None
        assert result.find_by_text("flow004-static-false-content") is not None
        assert _acc_is_hidden(marker) is True


@pytest.mark.spec("TEST-FLOW-004")
def test_flow_when_and_switch_branches() -> None:
    cond: Signal[bool] = Signal(True)

    def then_branch(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["flow004-when-then"])

    def otherwise_branch(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["flow004-when-otherwise"])

    @define_flow_component("flow004-when-host")
    def WhenHost(ui: FlowUI) -> None:
        ui.when(cond, then_branch, otherwise_branch)

    with TestRenderer.render(WhenHost) as result:
        assert result.find_by_text("flow004-when-then") is not None
        assert result.find_by_text("flow004-when-otherwise") is None
        cond.value = False
        assert result.find_by_text("flow004-when-then") is None
        assert result.find_by_text("flow004-when-otherwise") is not None

    @define_flow_component("flow004-when-only-host")
    def WhenOnlyHost(ui: FlowUI) -> None:
        ui.when(cond, then_branch)

    with TestRenderer.render(WhenOnlyHost) as result:
        assert result.find_by_text("flow004-when-then") is None
        cond.value = True
        assert result.find_by_text("flow004-when-then") is not None

    value: Signal[str] = Signal("a")

    def case_a(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["flow004-switch-a"])

    def case_b(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["flow004-switch-b"])

    def default_branch(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["flow004-switch-default"])

    @define_flow_component("flow004-switch-host")
    def SwitchHost(ui: FlowUI) -> None:
        ui.switch(value, {"a": case_a, "b": case_b})

    with TestRenderer.render(SwitchHost) as result:
        assert result.find_by_text("flow004-switch-a") is not None
        value.value = "b"
        assert result.find_by_text("flow004-switch-b") is not None
        value.value = "missing"
        assert result.find_by_text("flow004-switch-a") is None
        assert result.find_by_text("flow004-switch-b") is None

    @define_flow_component("flow004-switch-default-host")
    def SwitchDefaultHost(ui: FlowUI) -> None:
        ui.switch(value, {"a": case_a}, default_branch)

    with TestRenderer.render(SwitchDefaultHost) as result:
        assert result.find_by_text("flow004-switch-default") is not None
        value.value = "a"
        assert result.find_by_text("flow004-switch-a") is not None
        assert result.find_by_text("flow004-switch-default") is None

    bool_value: Signal[Any] = Signal(True)

    def case_one(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["flow004-switch-one"])

    def case_zero(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["flow004-switch-zero"])

    @define_flow_component("flow004-switch-mapping-host")
    def SwitchMappingHost(ui: FlowUI) -> None:
        ui.switch(bool_value, {1: case_one, 0: case_zero})

    with TestRenderer.render(SwitchMappingHost) as result:
        assert result.find_by_text("flow004-switch-one") is not None
        bool_value.value = False
        assert result.find_by_text("flow004-switch-zero") is not None


@pytest.mark.spec("TEST-FLOW-004")
def test_flow_each_keyed_unkeyed_zero_child_and_duplicate_key() -> None:
    items: Signal[list[str]] = Signal(["a", "b"])
    builder_calls = [0]

    def render_item(branch_ui: FlowUI, item: str) -> None:
        branch_ui.mount(div(id=f"flow004-each-{item}")[f"flow004-item-{item}"])

    @define_flow_component("flow004-each-keyed-host")
    def EachKeyedHost(ui: FlowUI) -> None:
        builder_calls[0] += 1
        ui.each(items, render_item, key=lambda item: item)

    with TestRenderer.render(EachKeyedHost) as result:
        node_a = result.find_by_attribute("id", "flow004-each-a")
        node_b = result.find_by_attribute("id", "flow004-each-b")
        assert node_a is not None
        assert node_b is not None
        items.value = ["b", "a", "c"]
        assert result.find_by_text("flow004-item-a") is not None
        assert result.find_by_text("flow004-item-b") is not None
        assert result.find_by_text("flow004-item-c") is not None
        assert result.find_by_attribute("id", "flow004-each-a") is node_a
        assert result.find_by_attribute("id", "flow004-each-b") is node_b
    assert builder_calls == [1]

    unkeyed_items: Signal[list[str]] = Signal(["a", "b"])

    def render_unkeyed(branch_ui: FlowUI, item: str) -> None:
        branch_ui.mount(div[f"flow004-unkeyed-{item}"])

    @define_flow_component("flow004-each-unkeyed-host")
    def EachUnkeyedHost(ui: FlowUI) -> None:
        ui.each(unkeyed_items, render_unkeyed)

    with TestRenderer.render(EachUnkeyedHost) as result:
        assert result.find_by_text("flow004-unkeyed-a") is not None
        unkeyed_items.value = ["c"]
        assert result.find_by_text("flow004-unkeyed-a") is None
        assert result.find_by_text("flow004-unkeyed-b") is None
        assert result.find_by_text("flow004-unkeyed-c") is not None

    zero_items: Signal[list[str]] = Signal(["a", "", "b"])

    def render_zero(branch_ui: FlowUI, item: str) -> None:
        if item:
            branch_ui.mount(div[f"flow004-zero-{item}"])

    @define_flow_component("flow004-each-zero-host")
    def EachZeroHost(ui: FlowUI) -> None:
        ui.each(zero_items, render_zero, key=lambda item: item)

    with TestRenderer.render(EachZeroHost) as result:
        assert result.find_by_text("flow004-zero-a") is not None
        assert result.find_by_text("flow004-zero-b") is not None

    dup_items: Signal[list[str]] = Signal(["a", "b"])

    @define_flow_component("flow004-each-dup-host")
    def EachDupHost(ui: FlowUI) -> None:
        ui.each(dup_items, render_item, key=lambda item: item)

    with _acc_captured_render(EachDupHost) as (result, errors):
        assert result.find_by_text("flow004-item-a") is not None
        errors.clear()
        try:
            dup_items.value = ["a", "a"]
        finally:
            dup_errors = [err for err in errors if isinstance(err, WebComPyException)]
        assert len(dup_errors) == 1
        assert "Duplicate key" in str(dup_errors[0])
        assert "'a'" in str(dup_errors[0])
        assert result.find_by_text("flow004-item-a") is not None
        assert result.find_by_text("flow004-item-b") is not None


@pytest.mark.spec("TEST-FLOW-006")
def test_flow_parameter_form_committed_name_keys_dirty_apply_reset() -> None:
    committed: Signal[int] = Signal(5)
    first_text: Signal[str] = Signal("x")
    calls: list[dict[str, Any]] = []
    captured: dict[str, Any] = {}
    readings: list[bool] = []

    @define_flow_component("flow006-form-host")
    def FormHost(ui: FlowUI) -> None:
        with ui.parameter_form(on_apply=lambda values: calls.append(dict(values))) as form:
            captured["form"] = form
            captured["rate"] = ui.slider(name="rate", value=committed, min=0, max=10)
            draft: Any = form.drafts["rate"]
            draft.value = 9
            readings.append(bool(form.dirty.value))
            draft.value = 5
            readings.append(bool(form.dirty.value))
            ui.text_input(name="field_0", value=first_text)
            ui.text_input(value=Signal("y"))

    with TestRenderer.render(FormHost) as result:
        form = captured["form"]
        assert captured["rate"] is committed
        assert readings == [True, False]
        assert set(form.drafts.keys()) == {"rate", "field_0", "field_1"}
        range_inputs = _acc_inputs(result, "range")
        assert range_inputs
        assert range_inputs[0].getAttribute("name") == "rate"
        text_inputs = _acc_inputs(result, "text")
        assert text_inputs[0].getAttribute("name") == "field_0"
        assert text_inputs[1].getAttribute("name") is None
        draft: Any = form.drafts["rate"]
        draft.value = 9
        assert committed.value == 5
        assert form.dirty.value is True
        _acc_click_button(result, "Reset")
        assert calls == []
        assert draft.value == 5
        assert form.dirty.value is False
        draft.value = 9
        form.drafts["field_1"].value = "Y"
        _acc_click_button(result, "Apply")
        assert committed.value == 9
        assert calls == [{"rate": 9, "field_0": "x", "field_1": "Y"}]
        assert form.dirty.value is False
        _acc_click_button(result, "Apply")
        assert calls == [{"rate": 9, "field_0": "x", "field_1": "Y"}]


@pytest.mark.spec("TEST-FLOW-006")
def test_flow_parameter_form_name_and_validator_rejections() -> None:
    def too_small(value: Any) -> str | None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        return "too small" if value < 1 else None

    @define_flow_component("flow006-form-blank-host")
    def BlankHost(ui: FlowUI) -> None:
        with ui.parameter_form():
            ui.text_input(name="", value=Signal("x"))

    with pytest.raises(WebComPyException), TestRenderer.render(BlankHost):
        pass

    @define_flow_component("flow006-form-duplicate-host")
    def DuplicateHost(ui: FlowUI) -> None:
        with ui.parameter_form():
            ui.text_input(name="rate", value=Signal("x"))
            ui.text_input(name="rate", value=Signal("y"))

    with pytest.raises(WebComPyException), TestRenderer.render(DuplicateHost):
        pass

    @define_flow_component("flow006-form-field-validators-host")
    def FieldValidatorsHost(ui: FlowUI) -> None:
        my_field = use_field(Signal(5))
        with ui.parameter_form():
            ui.slider(field=my_field, validators=(), min=0, max=10)

    with pytest.raises(WebComPyException), TestRenderer.render(FieldValidatorsHost):
        pass

    @define_flow_component("flow006-form-field-value-host")
    def FieldValueHost(ui: FlowUI) -> None:
        my_field = use_field(Signal(5))
        with ui.parameter_form():
            ui.slider(field=my_field, value=None, min=0, max=10)

    with pytest.raises(WebComPyException), TestRenderer.render(FieldValueHost):
        pass

    @define_flow_component("flow006-form-nonwritable-host")
    def NonWritableHost(ui: FlowUI) -> None:
        with ui.parameter_form():
            ui.slider(value=Computed(lambda: 5), validators=[too_small], min=0, max=10)

    with pytest.raises(WebComPyException), TestRenderer.render(NonWritableHost):
        pass

    committed: Signal[int] = Signal(5)
    calls: list[dict[str, Any]] = []
    captured: dict[str, Any] = {}

    @define_flow_component("flow006-form-external-host")
    def ExternalHost(ui: FlowUI) -> None:
        with ui.parameter_form(on_apply=lambda values: calls.append(dict(values))) as form:
            captured["form"] = form
            captured["returned"] = ui.slider(
                name="count",
                value=committed,
                validators=[too_small],
                min=0,
                max=10,
            )

    with TestRenderer.render(ExternalHost) as result:
        form = captured["form"]
        assert captured["returned"] is committed
        draft: Any = form.drafts["count"]
        assert isinstance(draft, Field)
        draft.value.value = 0
        _acc_click_button(result, "Apply")
        assert calls == []
        assert committed.value == 5
        draft.value.value = 9
        _acc_click_button(result, "Apply")
        assert committed.value == 9
        assert calls == [{"count": 9}]


@pytest.mark.spec("TEST-FLOW-006")
def test_flow_parameter_form_data_editor_inside_form() -> None:
    @dataclass
    class AccRow:
        name: str
        age: int = 0

    my_field = use_field(Signal([{"a": 1}]), name="rows_field")
    calls: list[dict[str, Any]] = []
    captured: dict[str, Any] = {}

    @define_flow_component("flow006-editor-field-host")
    def EditorFieldHost(ui: FlowUI) -> None:
        with ui.parameter_form(on_apply=lambda values: calls.append(dict(values))) as form:
            captured["form"] = form
            captured["returned"] = ui.data_editor(field=my_field, name="editor_rows")

    with TestRenderer.render(EditorFieldHost) as result:
        form = captured["form"]
        assert captured["returned"] is my_field.value
        draft: Any = form.drafts["editor_rows"]
        assert isinstance(draft, Field)
        assert draft.name == "rows_field"
        assert form.dirty.value is False
        draft.value.value = [{"a": 2}]
        _acc_click_button(result, "Apply")
        assert my_field.value.value == [{"a": 2}]
        assert calls == [{"editor_rows": [{"a": 2}]}]

    seed_maps: list[dict[str, Any]] = [{"a": 1}]
    seed_rows: list[AccRow] = [AccRow(name="ada", age=36)]
    seed_captured: dict[str, Any] = {}

    @define_flow_component("flow006-editor-seeds-host")
    def EditorSeedsHost(ui: FlowUI) -> None:
        with ui.parameter_form() as form:
            seed_captured["form"] = form
            seed_captured["maps"] = ui.data_editor(value=seed_maps, name="maps")
            seed_captured["rows"] = ui.data_editor(value=seed_rows, name="rows")
            seed_captured["empty"] = ui.data_editor(value=None, name="empty")

    with TestRenderer.render(EditorSeedsHost):
        assert seed_captured["maps"].value == [{"a": 1}]
        assert seed_captured["maps"].value is not seed_maps
        assert seed_captured["maps"].value[0] is not seed_maps[0]
        assert seed_captured["rows"].value == [{"name": "ada", "age": 36}]
        assert seed_captured["empty"].value == []
        assert seed_captured["form"].dirty.value is False

    @define_flow_component("flow006-editor-invalid-host")
    def EditorInvalidHost(ui: FlowUI) -> None:
        with ui.parameter_form():
            ui.data_editor(value=123)

    with pytest.raises(TypeError), TestRenderer.render(EditorInvalidHost):
        pass

    committed_rows: Signal[list[dict[str, Any]]] = Signal([{"a": 1}])
    row_calls: list[dict[str, Any]] = []
    row_captured: dict[str, Any] = {}

    @define_flow_component("flow006-editor-signal-host")
    def EditorSignalHost(ui: FlowUI) -> None:
        with ui.parameter_form(on_apply=lambda values: row_calls.append(dict(values))) as form:
            row_captured["form"] = form
            row_captured["returned"] = ui.data_editor(value=committed_rows, name="rows")

    with TestRenderer.render(EditorSignalHost) as result:
        assert row_captured["returned"] is committed_rows
        row_draft: Any = row_captured["form"].drafts["rows"]
        assert isinstance(row_draft, Field)
        row_draft.value.value = [{"a": 5}]
        _acc_click_button(result, "Apply")
        assert committed_rows.value == [{"a": 5}]
        assert row_calls == [{"rows": [{"a": 5}]}]

    async def refetch_rows() -> Any:
        return [{"a": 1}]

    fake_query: Any = SimpleNamespace(
        data=Signal([{"a": 1}]),
        error=Signal(None),
        state=Signal("success"),
        is_loading=Signal(False),
        is_fetching=Signal(False),
        is_stale=Signal(False),
        refetch=refetch_rows,
    )
    bad_cases: list[tuple[str, Any, Any]] = [
        ("flow006-editor-bad-tuple", Signal(({"a": 1},)), None),
        ("flow006-editor-bad-none", Signal(None), None),
        ("flow006-editor-bad-dataclass", Signal([AccRow(name="ada")]), None),
        ("flow006-editor-bad-none-field", None, use_field(Signal(None))),
        ("flow006-editor-bad-tuple-field", None, Field(Signal(({"a": 1},)))),
        ("flow006-editor-bad-query", fake_query, None),
    ]
    for tag, bound_value, bound_field in bad_cases:

        def make_bad_editor(
            bound_value: Any = bound_value, bound_field: Any = bound_field, bound_tag: str = tag
        ) -> Any:
            @define_flow_component(bound_tag)
            def BadEditorHost(ui: FlowUI) -> None:
                with ui.parameter_form():
                    if bound_field is not None:
                        ui.data_editor(field=bound_field)
                    else:
                        ui.data_editor(value=bound_value)

            return BadEditorHost

        with pytest.raises(WebComPyException), TestRenderer.render(make_bad_editor()):
            pass


@pytest.mark.spec("TEST-FLOW-006")
def test_flow_parameter_form_lifecycle_dispose_and_nesting(monkeypatch: pytest.MonkeyPatch) -> None:
    from webcompy.ui.headless import ParameterFormController

    @define_flow_component("flow006-form-nested-host")
    def NestedHost(ui: FlowUI) -> None:
        with ui.parameter_form(), ui.parameter_form():
            ui.mount(div["flow006-nested-content"])

    with pytest.raises(WebComPyException), TestRenderer.render(NestedHost):
        pass

    dispose_calls: list[int] = []
    original_dispose = ParameterFormController.dispose

    def counting_dispose(self: ParameterFormController) -> None:
        dispose_calls.append(id(self))
        original_dispose(self)

    monkeypatch.setattr(ParameterFormController, "dispose", counting_dispose)

    abort_captured: dict[str, Any] = {}

    @define_flow_component("flow006-form-abort-host")
    def AbortHost(ui: FlowUI) -> None:
        with ui.parameter_form() as form:
            abort_captured["form_id"] = id(form)
            ui.slider(name="rate", value=Signal(5), min=0, max=10)
            raise RuntimeError("flow006-abort")

    with pytest.raises(RuntimeError, match="flow006-abort"), TestRenderer.render(AbortHost):
        pass
    assert abort_captured["form_id"] in dispose_calls
    dispose_calls.clear()

    post_captured: dict[str, Any] = {}

    @define_flow_component("flow006-form-post-exit-host")
    def PostExitHost(ui: FlowUI) -> None:
        with ui.parameter_form() as form:
            post_captured["form_id"] = id(form)
            ui.slider(name="rate", value=Signal(5), min=0, max=10)
        raise RuntimeError("flow006-after-form")

    with pytest.raises(RuntimeError, match="flow006-after-form"), TestRenderer.render(PostExitHost):
        pass
    assert post_captured["form_id"] in dispose_calls
    dispose_calls.clear()

    branch_captured: dict[str, Any] = {}

    def failing_branch(branch_ui: FlowUI) -> None:
        raise RuntimeError("flow006-branch-boom")

    @define_flow_component("flow006-form-branch-host")
    def BranchHost(ui: FlowUI) -> None:
        with ui.parameter_form() as form:
            branch_captured["form_id"] = id(form)
            ui.slider(name="rate", value=Signal(5), min=0, max=10)
        ui.when(Signal(True), failing_branch)

    inside_count: int | None = None
    try:
        with TestRenderer.render(BranchHost):
            inside_count = len(dispose_calls)
    except (RuntimeError, WebComPyException):
        inside_count = len(dispose_calls)
    assert inside_count is not None
    assert inside_count >= 1
    assert branch_captured["form_id"] in dispose_calls


def _acc_find_all(node: Any, predicate: Any) -> list[Any]:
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
            for index in range(children.length - 1, -1, -1):
                stack.append(children[index])
    return found


def _acc_fake_query(data: Any = None, error: Any = None, loading: bool = False) -> Any:
    async def refetch() -> Any:
        return data

    return SimpleNamespace(
        data=Signal(data),
        error=Signal(error),
        state=Signal("success"),
        is_loading=Signal(loading),
        is_fetching=Signal(False),
        is_stale=Signal(False),
        refetch=refetch,
    )


class _AccSpyScheduler(FakeAsyncSchedulerPort):
    def __init__(self) -> None:
        super().__init__()
        self.scheduled_render: list[bool] = []
        self._captured_coroutines: list[Coroutine[Any, Any, Any]] = []

    def schedule(self, coro: Coroutine[Any, Any, Any], *, render: bool = False) -> asyncio.Task[Any]:
        self.scheduled_render.append(render)
        self._captured_coroutines.append(coro)
        task = super().schedule(coro, render=render)
        original_cancel = task.cancel

        def _cancel_and_close(*_args: Any, **_kwargs: Any) -> Any:
            result = original_cancel()
            with contextlib.suppress(Exception):
                coro.close()
            return result

        cast("Any", task).cancel = _cancel_and_close
        return task

    def close_unawaited(self) -> None:
        for coro in list(self._captured_coroutines):
            with contextlib.suppress(Exception):
                coro.close()
        for pending in list(self._coroutines):
            with contextlib.suppress(Exception):
                pending.close()
        self._coroutines.clear()
        self._render_coroutines.clear()


_acc_capture_counter = [0]


@contextlib.contextmanager
def _acc_captured_render(page: Any) -> Any:
    errors: list[Exception] = []
    _acc_capture_counter[0] += 1

    @define_component(custom_element_name=f"flow-acc-capture-root-{_acc_capture_counter[0]}")
    def EmptyRoot(context: ComponentContext[None]) -> Any:
        return div()

    app = create_test_app(root_component=EmptyRoot, on_error=errors.append)
    ctx = app.create_render_context("/")
    try:
        with TestRenderer.render(page, parent_scope=ctx.di_scope) as result:
            yield result, errors
    finally:
        ctx.dispose()


def _acc_enable_live_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.utils.is_live_client", lambda: True)
    monkeypatch.setattr("webcompy.flow.is_live_client", lambda: True, raising=False)


def _acc_dispatch(node: Any, event_type: str) -> None:
    node.dispatchEvent(VirtualDOMEvent(event_type, bubbles=True, cancelable=True))


def _acc_edit_first_editor_cell(result: Any, text: str) -> None:
    tbodies = result.query_selector_all("tbody")
    controls = _acc_find_all(
        tbodies[0], lambda n: getattr(n, "nodeName", "").upper() in {"INPUT", "SELECT", "TEXTAREA"}
    )
    control = controls[0]
    control.value = text
    with contextlib.suppress(Exception):
        control.setAttribute("value", text)
    _acc_dispatch(control, "input")
    _acc_dispatch(control, "change")


def _acc_table_checkboxes(result: Any) -> list[Any]:
    boxes: list[Any] = []
    for tbody in result.query_selector_all("tbody"):
        for node in _acc_find_all(tbody, lambda n: getattr(n, "nodeName", "").upper() == "INPUT"):
            if (node.getAttribute("type") or "").lower() == "checkbox":
                boxes.append(node)
    return boxes


def _acc_select_table_row(result: Any, index: int) -> None:
    checkbox = _acc_table_checkboxes(result)[index]
    checkbox.checked = True
    _acc_dispatch(checkbox, "click")
    _acc_dispatch(checkbox, "change")


@pytest.mark.spec("TEST-FLOW-005")
def test_flow_inputs_return_live_signals_forward_cls_and_reject_legacy_kwargs() -> None:
    caller_slider: Signal[int] = Signal(3)
    caller_combo: Signal[str] = Signal("a")
    captured: dict[str, Any] = {}

    @define_flow_component("flow005-inputs-host")
    def InputsHost(ui: FlowUI) -> None:
        captured["slider"] = ui.slider(value=caller_slider, min=0, max=10, cls="flow005-slider-cls")
        captured["auto_text"] = ui.text_input(cls="flow005-text-cls")
        captured["combo"] = ui.combobox(
            value=caller_combo,
            options=[{"value": "a", "label": "Alpha"}, {"value": "b", "label": "Beta"}],
        )
        with ui.columns(2, cls="flow005-columns-cls"):
            ui.text("flow005-column-content")
        ui.mount(div["flow005-mounted"], cls="flow005-mount-cls")

    with TestRenderer.render(InputsHost) as result:
        html_text = result.to_html()
        assert captured["slider"] is caller_slider
        assert captured["combo"] is caller_combo
        assert isinstance(captured["auto_text"], Signal)
        assert captured["auto_text"].value == ""
        for token in ("flow005-slider-cls", "flow005-text-cls", "flow005-columns-cls", "flow005-mount-cls"):
            assert token in html_text

    @define_flow_component("flow005-form-cls-host")
    def FormClsHost(ui: FlowUI) -> None:
        with ui.parameter_form(cls="flow005-form-cls"):
            ui.slider(value=Signal(1), min=0, max=10)

    with TestRenderer.render(FormClsHost) as result:
        assert "flow005-form-cls" in result.to_html()

    @define_flow_component("flow005-validators-slider-host")
    def ValidatorsSliderHost(ui: FlowUI) -> None:
        ui.slider(value=Signal(1), validators=(), min=0, max=10)

    with pytest.raises(WebComPyException), TestRenderer.render(ValidatorsSliderHost):
        pass

    @define_flow_component("flow005-validators-combo-host")
    def ValidatorsComboHost(ui: FlowUI) -> None:
        ui.combobox(value=Signal("a"), validators=(), options=["a"])

    with pytest.raises(WebComPyException), TestRenderer.render(ValidatorsComboHost):
        pass

    @define_flow_component("flow005-validators-editor-host")
    def ValidatorsEditorHost(ui: FlowUI) -> None:
        ui.data_editor(value=[{"a": 1}], validators=())

    with pytest.raises(WebComPyException), TestRenderer.render(ValidatorsEditorHost):
        pass

    @define_flow_component("flow005-legacy-text-host")
    def LegacyTextHost(ui: FlowUI) -> None:
        any_ui: Any = ui
        any_ui.text("hi", class_name="legacy")

    with pytest.raises(TypeError), TestRenderer.render(LegacyTextHost):
        pass

    @define_flow_component("flow005-legacy-slot-host")
    def LegacySlotHost(ui: FlowUI) -> None:
        any_ui: Any = ui
        any_ui.slot(class_name="legacy")

    with pytest.raises(TypeError), TestRenderer.render(LegacySlotHost):
        pass


@pytest.mark.spec("TEST-FLOW-007")
def test_flow_toggle_link_aliases_and_data_table_selection() -> None:
    toggle_sig: Signal[bool] = Signal(True)
    cond: Signal[bool] = Signal(True)
    captured: dict[str, Any] = {}

    def on_branch(branch_ui: FlowUI) -> None:
        branch_ui.mount(div["flow007-switch-branch"])

    @define_flow_component("flow007-toggle-host")
    def ToggleHost(ui: FlowUI) -> None:
        captured["toggle"] = ui.toggle(value=toggle_sig)
        ui.switch(cond, {True: on_branch})
        ui.link_button("Docs", "https://example.com")
        ui.metric("Revenue", "42", delta="+1")
        with ui.columns(2):
            ui.text("flow007-column-content")
        with ui.expander("More details"):
            ui.text("flow007-expander-content")
        captured["files"] = ui.file_uploader()

    rows = [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}, {"id": 3, "name": "Charlie"}]

    @define_flow_component("flow007-table-host")
    def TableHost(ui: FlowUI) -> None:
        captured["none"] = ui.data_table(rows)
        captured["single"] = ui.data_table(rows, selection="single", row_key="id")
        captured["multi_rows"] = ui.data_table(rows, selection="multi")

    @define_flow_component("flow007-table-bad-host")
    def BadTableHost(ui: FlowUI) -> None:
        any_ui: Any = ui
        any_ui.data_table(rows, selection="bad")

    with TestRenderer.render(ToggleHost) as result:
        html_text = result.to_html()
        assert captured["toggle"] is toggle_sig
        assert result.query_selector("webcompy-switch") is not None
        assert result.find_by_text("flow007-switch-branch") is not None
        assert result.query_selector("webcompy-link-button") is not None
        anchor = result.query_selector("a")
        assert anchor is not None
        assert anchor.getAttribute("href") == "https://example.com"
        assert "Docs" in (anchor.textContent or "")
        assert "webcompy-stat" in html_text
        assert "Revenue" in html_text
        assert "webcompy-grid" in html_text
        assert "webcompy-collapse" in html_text
        assert "More details" in html_text
        assert "flow007-expander-content" not in html_text
        assert "webcompy-file-dropzone" in html_text
        assert isinstance(captured["files"], Signal)
        _acc_click_button(result, "More details")
        assert "flow007-expander-content" in result.to_html()
        cond.value = False
        assert result.find_by_text("flow007-switch-branch") is None

    with TestRenderer.render(TableHost) as result:
        assert captured["none"] is None
        single = captured["single"]
        assert isinstance(single, Signal)
        assert single.value is None
        _acc_select_table_row(result, 1)
        assert single.value == 2
        multi_rows = captured["multi_rows"]
        assert isinstance(multi_rows, Signal)
        _acc_select_table_row(result, 4)
        assert multi_rows.value == [{"id": 2, "name": "Bob"}]
        assert all(isinstance(row, dict) for row in multi_rows.value)

    with pytest.raises(ValueError), TestRenderer.render(BadTableHost):
        pass


@pytest.mark.spec("TEST-FLOW-008")
def test_flow_write_dispatch_and_write_stream_lifecycle(monkeypatch: pytest.MonkeyPatch) -> None:
    qr = _acc_fake_query(data=[{"a": 1}])
    captured: dict[str, Any] = {}

    @define_flow_component("flow008-write-host")
    def WriteHost(ui: FlowUI) -> None:
        ui.write(div["flow008-element-content"])
        ui.write(qr)
        ui.write([{"a": 1}])
        ui.write("# Flow008 Heading")
        ui.write({"key": "value"})
        ui.write(b"flow008-bytes")
        ui.write([1, 2, 3])
        ui.write([])
        captured["sync"] = ui.write_stream(iter(["a", 1, "b"]))

    with TestRenderer.render(WriteHost) as result:
        html_text = result.to_html()
        assert "flow008-element-content" in html_text
        assert "webcompy-data-table" in html_text
        assert "webcompy-markdown" in html_text
        assert "Flow008 Heading" in html_text
        assert "webcompy-json-viewer" in html_text
        assert "webcompy-figure" in html_text
        assert "webcompy-text" in html_text
        assert "[1, 2, 3]" in html_text
        assert captured["sync"].value == "a1b"

    live_spy = _AccSpyScheduler()
    live_cap: dict[str, Any] = {}
    _acc_enable_live_client(monkeypatch)

    async def live_stream() -> Any:
        yield "x"
        yield 2

    @define_flow_component("flow008-stream-live-host")
    def LiveStreamHost(ui: FlowUI) -> None:
        provide(ASYNC_SCHEDULER_PORT_KEY, live_spy)
        live_cap["ret"] = ui.write_stream(live_stream())

    with TestRenderer.render(LiveStreamHost) as result:
        assert live_spy.scheduled_render == [False]
        assert live_cap["ret"].value == ""
        run_sync(live_spy.drain())
        assert live_cap["ret"].value == "x2"
        assert "x2" in result.to_html()
    live_spy.close_unawaited()

    monkeypatch.undo()
    nonlive_spy = _AccSpyScheduler()
    nonlive_cap: dict[str, Any] = {}

    async def nonlive_stream() -> Any:
        yield "never-rendered"

    @define_flow_component("flow008-stream-nonlive-host")
    def NonLiveStreamHost(ui: FlowUI) -> None:
        provide(ASYNC_SCHEDULER_PORT_KEY, nonlive_spy)
        nonlive_cap["ret"] = ui.write_stream(nonlive_stream())

    with TestRenderer.render(NonLiveStreamHost) as result:
        assert nonlive_spy.scheduled_render == []
        assert nonlive_cap["ret"].value == ""
        assert "never-rendered" not in result.to_html()
    nonlive_spy.close_unawaited()

    _acc_enable_live_client(monkeypatch)

    def sync_error_stream() -> Any:
        yield "a"
        raise RuntimeError("flow008-sync-boom")

    sync_cap: dict[str, Any] = {}

    @define_flow_component("flow008-stream-sync-error-host")
    def SyncErrorHost(ui: FlowUI) -> None:
        sync_cap["ret"] = ui.write_stream(sync_error_stream())

    with _acc_captured_render(SyncErrorHost) as (_result, errors):
        assert sync_cap["ret"].value == "a"
        assert len([e for e in errors if isinstance(e, RuntimeError)]) == 1

    async def async_error_stream() -> Any:
        yield "a"
        raise RuntimeError("flow008-async-boom")

    error_spy = _AccSpyScheduler()
    async_cap: dict[str, Any] = {}

    @define_flow_component("flow008-stream-async-error-host")
    def AsyncErrorHost(ui: FlowUI) -> None:
        provide(ASYNC_SCHEDULER_PORT_KEY, error_spy)
        async_cap["ret"] = ui.write_stream(async_error_stream())

    with _acc_captured_render(AsyncErrorHost) as (_result, errors):
        run_sync(error_spy.drain())
        assert async_cap["ret"].value == "a"
        assert len([e for e in errors if isinstance(e, RuntimeError)]) == 1
    error_spy.close_unawaited()

    async def cancelled_stream() -> Any:
        yield "a"
        raise asyncio.CancelledError()

    cancel_spy = _AccSpyScheduler()
    cancel_cap: dict[str, Any] = {}

    @define_flow_component("flow008-stream-cancelled-host")
    def CancelledHost(ui: FlowUI) -> None:
        provide(ASYNC_SCHEDULER_PORT_KEY, cancel_spy)
        cancel_cap["ret"] = ui.write_stream(cancelled_stream())

    with _acc_captured_render(CancelledHost) as (_result, errors):
        try:
            run_sync(cancel_spy.drain())
            assert cancel_cap["ret"].value == "a"
            assert errors == []
        finally:
            cancel_spy.close_unawaited()


@pytest.mark.spec("TEST-FLOW-010")
def test_flow_data_editor_outside_form_returns_and_query_result_sync() -> None:
    my_field = use_field(Signal([{"a": 1}]))
    committed: Signal[list[dict[str, Any]]] = Signal([{"a": 2}])
    captured: dict[str, Any] = {}

    @define_flow_component("flow010-returns-host")
    def ReturnsHost(ui: FlowUI) -> None:
        captured["field_ret"] = ui.data_editor(field=my_field)
        captured["sig_ret"] = ui.data_editor(value=committed)
        captured["none_ret"] = ui.data_editor(value=None)
        captured["omitted_ret"] = ui.data_editor()
        captured["rows_ret"] = ui.data_editor(value=[{"a": 3}])

    with TestRenderer.render(ReturnsHost):
        assert captured["field_ret"] is my_field.value
        assert captured["sig_ret"] is committed
        assert captured["none_ret"].value == []
        assert captured["omitted_ret"].value == []
        assert captured["rows_ret"].value == [{"a": 3}]

    qr = _acc_fake_query(data=[{"name": "Alice"}])
    reset: Signal[Any] = Signal(0)
    changes: list[Any] = []
    captured2: dict[str, Any] = {}

    def on_change(rows: list[dict[str, Any]]) -> None:
        changes.append([dict(row) for row in rows])
        if rows:
            rows[0]["name"] = "MUTATED"

    @define_flow_component("flow010-qr-host")
    def QrHost(ui: FlowUI) -> None:
        captured2["ret"] = ui.data_editor(value=qr, reset_token=reset, on_change=on_change)

    with TestRenderer.render(QrHost) as result:
        ret = captured2["ret"]
        assert ret.value == [{"name": "Alice"}]
        _acc_edit_first_editor_cell(result, "Alicia")
        assert changes == [[{"name": "Alicia"}]]
        assert ret.value == [{"name": "Alicia"}]
        assert qr.data.value == [{"name": "Alice"}]
        qr.data.value = [{"name": "Bob"}]
        assert ret.value == [{"name": "Alicia"}]
        reset.value = 1
        assert ret.value == [{"name": "Bob"}]
        qr.is_loading.value = True
        assert ret.value == []
        qr.is_loading.value = False
        assert ret.value == [{"name": "Bob"}]

    cond: Signal[bool] = Signal(True)
    unmount_qr = _acc_fake_query(data=[{"name": "Alice"}])
    unmount_cap: dict[str, Any] = {}
    unmount_changes: list[Any] = []

    @define_flow_component("flow010-qr-unmount-host")
    def UnmountHost(ui: FlowUI) -> None:
        def branch(branch_ui: FlowUI) -> None:
            unmount_cap["ret"] = branch_ui.data_editor(value=unmount_qr, on_change=unmount_changes.append)

        ui.when(cond, branch)

    with TestRenderer.render(UnmountHost):
        ret = unmount_cap["ret"]
        assert ret.value == [{"name": "Alice"}]
        cond.value = False
        change_count = len(unmount_changes)
        unmount_qr.data.value = [{"name": "Carol"}]
        unmount_qr.error.value = RuntimeError("after unmount")
        assert ret.value == [{"name": "Alice"}]
        assert len(unmount_changes) == change_count

    invalid_qr = _acc_fake_query(data=[{"name": "Alice"}])
    invalid_cap: dict[str, Any] = {}

    @define_flow_component("flow010-qr-invalid-host")
    def InvalidHost(ui: FlowUI) -> None:
        invalid_cap["ret"] = ui.data_editor(value=invalid_qr)

    with _acc_captured_render(InvalidHost) as (result, errors):
        assert invalid_cap["ret"].value == [{"name": "Alice"}]
        _acc_edit_first_editor_cell(result, "Alicia")
        errors.clear()
        invalid_qr.data.value = "bad"
        assert invalid_cap["ret"].value == []
        assert len([e for e in errors if isinstance(e, TypeError)]) == 1


@pytest.mark.spec("TEST-FLOW-009")
def test_flow_public_api_strict_typing_contract_and_zero_ignores() -> None:
    router = _make_router()
    captured: dict[str, Any] = {}
    rows: list[dict[str, Any]] = [{"id": 1, "name": "Ada"}, {"id": 2, "name": "Grace"}]
    float_sig: Signal[float] = Signal(0.5)
    int_sig: Signal[int] = Signal(2)

    @router.page("/typed009")
    @define_flow_component("flow009-typed-host")
    def TypedPage009(ui: FlowUI) -> None:
        float_slider = ui.slider(value=float_sig, min=0, max=10)
        assert_type(float_slider, Signal[float])
        captured["float_slider"] = float_slider
        int_slider = ui.slider(value=int_sig, min=0, max=10)
        assert_type(int_slider, Signal[int])
        captured["int_slider"] = int_slider
        captured["unselected"] = ui.data_table(rows)
        single_selection = ui.data_table(rows, selection="single", row_key="id")
        assert_type(single_selection, Signal[Any | None])
        captured["single"] = single_selection
        multi_selection = ui.data_table(rows, selection="multi")
        assert_type(multi_selection, Signal[list[Any]])
        captured["multi"] = multi_selection
        stream_signal = ui.write_stream(iter(["flow", "009"]))
        assert_type(stream_signal, ReadonlySignal[str])
        captured["stream"] = stream_signal

    assert_type(TypedPage009, ComponentGenerator[Any])
    assert isinstance(TypedPage009, ComponentGenerator)

    with TestRenderer.render(TypedPage009):
        assert captured["float_slider"] is float_sig
        assert captured["int_slider"] is int_sig
        assert captured["unselected"] is None
        assert captured["single"].value is None
        assert captured["multi"].value == []
        assert captured["stream"].value == "flow009"

    repo_root = Path(__file__).resolve().parents[3]
    ignore_pattern = re.compile(r"#\s*(?:type|ty|pyright):\s*ignore\b")
    flow_dir = repo_root / "packages" / "webcompy" / "src" / "webcompy" / "flow"
    flow_sources = sorted(flow_dir.rglob("*.py"))
    assert flow_sources
    for source_path in flow_sources:
        assert ignore_pattern.search(source_path.read_text(encoding="utf-8")) is None
    for source_path in (
        repo_root / "tests" / "unit" / "test_flow_typing.py",
        repo_root / "tests" / "acceptance" / "flow" / "test_flow_ui.py",
    ):
        assert ignore_pattern.search(source_path.read_text(encoding="utf-8")) is None
