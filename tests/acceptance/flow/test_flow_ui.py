"""Acceptance tests for imperative flow components, routing interop, and element interop."""

from __future__ import annotations

import re
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, TypedDict

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, ComponentGenerator, WebComPyComponentException, define_component
from webcompy.elements import div, slot, span
from webcompy.exception import WebComPyException
from webcompy.flow import FlowUI, define_flow_component
from webcompy.forms import Field, use_field
from webcompy.reactive_view import reactive_view
from webcompy.router import Router, RouterView, SubRouter
from webcompy.signal import Computed, Signal
from webcompy_testing import FakeHistoryPort, TestRenderer, VirtualDOMEvent, render_app_html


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

    with TestRenderer.render(EachDupHost) as result:
        assert result.find_by_text("flow004-item-a") is not None
        with pytest.raises(WebComPyException):
            dup_items.value = ["a", "a"]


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
