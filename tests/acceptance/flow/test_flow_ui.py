"""Acceptance tests for imperative flow components, routing interop, and element interop."""

from __future__ import annotations

import re
from typing import Any, TypedDict

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, ComponentGenerator, WebComPyComponentException, define_component
from webcompy.elements import div, slot, span
from webcompy.exception import WebComPyException
from webcompy.flow import FlowUI, define_flow_component
from webcompy.reactive_view import reactive_view
from webcompy.router import Router, RouterView, SubRouter
from webcompy_testing import FakeHistoryPort, TestRenderer, render_app_html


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
