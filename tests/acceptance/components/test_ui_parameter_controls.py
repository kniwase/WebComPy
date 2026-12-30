"""Acceptance tests for UI parameter controls, the clipboard port, and lifecycle-safe composables."""

from __future__ import annotations

import asyncio
import importlib
import inspect
import warnings
from types import SimpleNamespace
from typing import Any, cast

import pytest

import webcompy.ports as ports_module
import webcompy.ui as ui
import webcompy.ui.components as ui_components
import webcompy.ui.composables as ui_composables
import webcompy.ui.headless as ui_headless
from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope, inject
from webcompy.elements import DomNodeRef
from webcompy.elements import raw as html
from webcompy.elements.generators import suspense
from webcompy.elements.raw import noderef
from webcompy.exception import WebComPyException
from webcompy.forms import use_field
from webcompy.ports import (
    ASYNC_SCHEDULER_PORT_KEY,
    CLIPBOARD_PORT_KEY,
    DOM_PORT_KEY,
    HOST_PORT_KEY,
    ClipboardPort,
)
from webcompy.reactive_view import reactive_view
from webcompy.signal import Signal, use_computed
from webcompy.ui.composables import use_focus_trap, use_id, use_media_query, use_outside_click
from webcompy_server import configure_server_context
from webcompy_server.ports import ServerClipboardPort
from webcompy_testing import (
    DownloadRecord,
    FakeClipboardPort,
    TestRenderer,
    VirtualDOMEvent,
    create_test_app,
    render_app_html,
    run_sync,
)

_ALL_PARAMETER_CONTROLS = {
    "Slider": "slider",
    "SelectSlider": "select-slider",
    "NumberInput": "number-input",
    "SegmentedControl": "segmented-control",
    "DateInput": "date-input",
    "DateRangeInput": "date-range-input",
    "ColorInput": "color-input",
    "ParameterForm": "parameter-form",
    "CopyButton": "copy-button",
    "DownloadButton": "download-button",
}

_CLS_SUBPARTS = {
    "Slider": ("cls_input", "webcompy-slider-input"),
    "SelectSlider": ("cls_input", "webcompy-select-slider-input"),
    "NumberInput": ("cls_input", "webcompy-number-input-input"),
    "SegmentedControl": ("cls_option", "webcompy-segmented-control-option"),
    "DateInput": ("cls_input", "webcompy-date-input-input"),
    "DateRangeInput": ("cls_start", "webcompy-date-range-input-start"),
    "ColorInput": ("cls_text", "webcompy-color-input-text"),
    "ParameterForm": ("cls_apply", "webcompy-parameter-form-apply"),
    "CopyButton": ("cls_status", "webcompy-copy-button-status"),
    "DownloadButton": ("cls_label", "webcompy-download-button-label"),
}


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if predicate(current):
            found.append(current)
        if hasattr(current, "childNodes"):
            for i in range(current.childNodes.length - 1, -1, -1):
                child = current.childNodes[i]
                if child is not None and hasattr(child, "childNodes"):
                    stack.append(child)
    return found


def _by_tag(root: Any, tag: str) -> list[Any]:
    upper = tag.upper()
    return _find_all(root, lambda n: getattr(n, "nodeName", "") == upper)


def _by_role(root: Any, role: str) -> list[Any]:
    return _find_all(root, lambda n: hasattr(n, "getAttribute") and n.getAttribute("role") == role)


def _by_class_token(body: Any, token: str) -> list[Any]:
    return _find_all(body, lambda n: token in (n.getAttribute("class") or "").split())


def _dispatch(node: Any, event_type: str, key: str | None = None) -> None:
    event = VirtualDOMEvent(event_type, bubbles=True, cancelable=True)
    if key is not None:
        cast("Any", event).key = key
    node.dispatchEvent(event)


def _click(node: Any) -> None:
    _dispatch(node, "click")


def _set_and_dispatch(node: Any, value: Any, event_type: str = "input") -> None:
    node.value = value
    _dispatch(node, event_type)


def _type_into(node: Any, value: Any) -> None:
    node.value = value
    _dispatch(node, "input")
    _dispatch(node, "change")


def _type_empty_with_validity(node: Any, bad_input: bool) -> None:
    node.value = ""
    node.validity = SimpleNamespace(badInput=bad_input)
    _dispatch(node, "input")
    _dispatch(node, "change")


def _dom_value(node: Any) -> Any:
    value = getattr(node, "value", None)
    if value not in (None, ""):
        return value
    return node.getAttribute("value")


def _input_by_type(body: Any, input_type: str, index: int = 0) -> Any:
    inputs = _find_all(body, lambda n: n.nodeName == "INPUT" and n.getAttribute("type") == input_type)
    assert len(inputs) > index
    return inputs[index]


def _is_disabled(node: Any) -> bool:
    return node.getAttribute("disabled") is not None or bool(getattr(node, "disabled", False))


def _error_region_id(body: Any) -> Any:
    region = next(n for n in _find_all(body, lambda n: n.getAttribute("role") == "alert"))
    return region.getAttribute("id")


def _stepper(body: Any, direction: str) -> Any:
    want = "increase" if direction == "up" else "decrease"
    buttons = _find_all(body, lambda n: n.nodeName == "BUTTON")
    for node in buttons:
        label = (node.getAttribute("aria-label") or "").lower()
        text = (node.textContent or "").strip().lower()
        if want in label or want in text:
            return node
    symbol = "+" if direction == "up" else "-"
    for node in buttons:
        if (node.textContent or "").strip() == symbol:
            return node
    raise AssertionError(f"expected a {direction} stepper button")


def _segmented_options() -> list[Any]:
    return [
        {"value": "a", "label": "A"},
        {"value": "b", "label": "B", "disabled": True},
        {"value": "c", "label": "C"},
        {"value": "d", "label": "D", "disabled": True},
    ]


def _radios(body: Any) -> list[Any]:
    return _find_all(body, lambda n: n.getAttribute("role") == "radio")


def _checked_indices(body: Any) -> list[int]:
    return [i for i, node in enumerate(_radios(body)) if node.getAttribute("aria-checked") == "true"]


def _press_key_on_checked(body: Any, key: str) -> None:
    radios = _radios(body)
    checked = _checked_indices(body)
    _dispatch(radios[checked[0]] if checked else radios[0], "keydown", key=key)


def _button_by_label(body: Any, label: str) -> Any:
    for node in _find_all(body, lambda n: n.nodeName == "BUTTON"):
        if (node.textContent or "").strip().lower() == label.lower():
            return node
    raise AssertionError(f"expected a button labelled {label!r}")


def _clipboard_state(body: Any) -> str | None:
    for node in _find_all(body, lambda n: n.getAttribute("data-state") in ("idle", "copied", "error")):
        return node.getAttribute("data-state")
    return None


def _minimal_parameter_props(name: str) -> dict[str, Any]:
    if name == "Slider":
        return {"value": Signal(0), "min": 0, "max": 10}
    if name == "SelectSlider":
        return {"value": Signal("low"), "options": ["low", "high"]}
    if name == "NumberInput":
        return {"value": Signal(0), "min": 0, "max": 10}
    if name == "SegmentedControl":
        return {"value": Signal("a"), "options": _segmented_options()}
    if name == "DateInput":
        return {"value": Signal("2026-01-15")}
    if name == "DateRangeInput":
        return {"value": Signal(("2026-01-01", "2026-01-31"))}
    if name == "ColorInput":
        return {"value": Signal("#112233")}
    if name == "ParameterForm":
        return {"fields": {"count": Signal(5)}, "on_apply": lambda values: None}
    if name == "CopyButton":
        return {"text": "hello"}
    return {"data": "hello", "filename": "hello.txt"}


class _FakeClipboard:
    def __init__(self) -> None:
        self.written: list[str] = []

    async def writeText(self, text: str) -> None:
        self.written.append(text)


@pytest.mark.spec("TEST-PORT-040")
def test_clipboard_port_exports_browser_guards_and_server_noop(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "ClipboardPort" in ports_module.__all__
    assert "CLIPBOARD_PORT_KEY" in ports_module.__all__
    assert ClipboardPort.noop is False

    clip_mod = importlib.import_module("webcompy.ports._browser._clipboard")
    clipboard = _FakeClipboard()
    browser_with_clipboard = SimpleNamespace(navigator=SimpleNamespace(clipboard=clipboard))
    browser_without_clipboard = SimpleNamespace(navigator=SimpleNamespace())

    monkeypatch.setattr("webcompy.ports._browser._clipboard.IS_BROWSER_MAIN", False)
    monkeypatch.setattr("webcompy.ports._browser._clipboard._raw_browser", browser_with_clipboard)
    with pytest.raises(WebComPyException):
        clip_mod.BrowserClipboardPort()

    monkeypatch.setattr("webcompy.ports._browser._clipboard.IS_BROWSER_MAIN", True)
    monkeypatch.setattr("webcompy.ports._browser._clipboard._raw_browser", browser_without_clipboard)
    with pytest.raises(WebComPyException):
        clip_mod.BrowserClipboardPort()

    monkeypatch.setattr("webcompy.ports._browser._clipboard._raw_browser", browser_with_clipboard)
    browser_port = clip_mod.BrowserClipboardPort()
    assert browser_port.noop is False
    run_sync(browser_port.write_text("hello"))
    assert clipboard.written == ["hello"]

    server_port = ServerClipboardPort()
    assert server_port.noop is True
    assert run_sync(server_port.write_text("hello")) is None


@pytest.mark.spec("TEST-PORTPROV-020")
def test_clipboard_port_provisioning_server_testrenderer_and_override() -> None:
    app = WebComPyApp(root_component=cast("Any", lambda _ctx: None), config=WebComPyAppConfig())
    configure_server_context(app)
    ctx = app.create_render_context("/", initial_theme=None)
    try:
        port = ctx.di_scope.inject(CLIPBOARD_PORT_KEY)
        assert isinstance(port, ServerClipboardPort)
        assert port.noop is True
        assert ctx.di_scope.inject(CLIPBOARD_PORT_KEY) is port

        override = FakeClipboardPort()
        ctx.di_scope.provide(CLIPBOARD_PORT_KEY, override)
        assert ctx.di_scope.inject(CLIPBOARD_PORT_KEY) is override
    finally:
        ctx.dispose()

    @define_component(custom_element_name="acc-portprov020")
    def Page(_context: ComponentContext[None]) -> Any:
        return html.DIV({}, "page")

    with TestRenderer.render(Page) as result:
        assert isinstance(result.clipboard_port, FakeClipboardPort)
        assert result.clipboard_port.noop is False

    override = FakeClipboardPort()
    parent_scope = DIScope()
    parent_scope.provide(CLIPBOARD_PORT_KEY, override)
    with TestRenderer.render(Page, parent_scope=parent_scope) as result:
        assert result.clipboard_port is override


@pytest.mark.spec("TEST-TESTMOD-025")
def test_fake_clipboard_port_recording_failure_and_result_exposure() -> None:
    import webcompy_testing

    assert "FakeClipboardPort" in webcompy_testing.__all__

    port = FakeClipboardPort()
    assert port.noop is False
    assert port.written == []
    assert port.fail_with is None
    run_sync(port.write_text("abc"))
    run_sync(port.write_text("def"))
    assert port.written == ["abc", "def"]

    failing = FakeClipboardPort(fail_with=PermissionError("denied"))
    with pytest.raises(PermissionError, match="denied"):
        run_sync(failing.write_text("abc"))
    assert failing.written == []

    @define_component(custom_element_name="acc-testmod025")
    def Page(_context: ComponentContext[None]) -> Any:
        return html.DIV({}, "page")

    with TestRenderer.render(Page) as result:
        assert isinstance(result.clipboard_port, FakeClipboardPort)
        assert result.clipboard_port.noop is False
        run_sync(result.clipboard_port.write_text("abc"))
        assert result.clipboard_port.written == ["abc"]


@pytest.mark.spec("TEST-UICOMP-005")
def test_lifecycle_safe_ui_composables(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("use_id", "use_outside_click", "use_focus_trap", "use_media_query"):
        assert name in ui_composables.__all__
        assert callable(getattr(ui_composables, name))

    id_params = inspect.signature(use_id).parameters
    assert id_params["prefix"].default == "wc"
    click_params = inspect.signature(use_outside_click).parameters
    assert tuple(click_params) == ("ref", "handler", "enabled", "capture")
    assert click_params["enabled"].kind == inspect.Parameter.KEYWORD_ONLY
    assert click_params["enabled"].default is True
    assert click_params["capture"].kind == inspect.Parameter.KEYWORD_ONLY
    assert click_params["capture"].default is True
    trap_params = inspect.signature(use_focus_trap).parameters
    assert tuple(trap_params) == ("ref", "enabled")
    assert trap_params["enabled"].kind == inspect.Parameter.KEYWORD_ONLY
    assert trap_params["enabled"].default is True
    media_params = inspect.signature(use_media_query).parameters
    assert tuple(media_params) == ("query", "default")
    assert media_params["default"].kind == inspect.Parameter.KEYWORD_ONLY
    assert media_params["default"].default is False

    seen: list[tuple[list[str], str]] = []

    @define_component(custom_element_name="acc-uicomp005-id")
    def IdPage(context: ComponentContext[None]) -> Any:
        ids = [use_id(), use_id(), use_id("custom")]
        seen.append((ids, context.transfer_id))
        return html.DIV({}, ids[0])

    with TestRenderer.render(IdPage):
        pass
    with TestRenderer.render(IdPage):
        pass
    assert len(seen) == 2
    assert seen[0][1] == seen[1][1]
    assert seen[0][0] == seen[1][0]
    assert len(set(seen[0][0])) == 3
    assert seen[0][0][0].startswith("wc")
    assert seen[0][0][1].startswith("wc")
    assert seen[0][0][2].startswith("custom")
    transfer_id = seen[0][1]
    assert transfer_id in seen[0][0][0] or transfer_id.replace("#", "-") in seen[0][0][0]

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        use_outside_click(DomNodeRef(), lambda _ev: None)
        use_focus_trap(DomNodeRef())
        media_default = use_media_query("(max-width: 640px)", default=True)
    outside_warnings = [w for w in caught if issubclass(w.category, UserWarning)]
    assert len(outside_warnings) == 3
    assert all("outside" in str(w.message) for w in outside_warnings)
    assert media_default.value is True

    holder: dict[str, Any] = {}

    def click_event(target: Any) -> SimpleNamespace:
        return SimpleNamespace(target=target, type="click", composedPath=lambda target=target: [target])

    click_calls: list[Any] = []
    click_ref = DomNodeRef()
    show_click = Signal(True)

    @define_component(custom_element_name="acc-uicomp005-click-child")
    def ClickChild(_context: ComponentContext[None]) -> Any:
        holder["dom"] = inject(DOM_PORT_KEY)
        use_outside_click(click_ref, lambda ev: click_calls.append(ev))
        return html.DIV({noderef: click_ref, "data-testid": "click-panel"}, html.SPAN({}, "inside"))

    @define_component(custom_element_name="acc-uicomp005-click-host")
    def ClickHost(_context: ComponentContext[None]) -> Any:
        with reactive_view:
            if show_click.value:
                return ClickChild()
            return html.SPAN({}, "off")

    with TestRenderer.render(ClickHost) as result:
        dom = holder["dom"]
        panel = result.find_by_attribute("data-testid", "click-panel")
        assert panel is not None
        dom.dispatch_document_event("click", click_event(panel))
        assert click_calls == []
        dom.dispatch_document_event("click", click_event(result.body_node))
        assert len(click_calls) == 1
        show_click.value = False
        assert result.find_by_attribute("data-testid", "click-panel") is None
        dom.dispatch_document_event("click", click_event(result.body_node))
        assert len(click_calls) == 1

    trap_ref = DomNodeRef()
    show_trap = Signal(True)

    @define_component(custom_element_name="acc-uicomp005-trap-child")
    def TrapChild(_context: ComponentContext[None]) -> Any:
        holder["dom"] = inject(DOM_PORT_KEY)
        holder["host"] = inject(HOST_PORT_KEY, default=None)
        use_focus_trap(trap_ref)
        return html.DIV(
            {noderef: trap_ref, "data-testid": "trap-panel"},
            html.BUTTON({}, "first"),
            html.BUTTON({}, "last"),
        )

    @define_component(custom_element_name="acc-uicomp005-trap-host")
    def TrapHost(_context: ComponentContext[None]) -> Any:
        with reactive_view:
            if show_trap.value:
                return TrapChild()
            return html.SPAN({}, "off")

    def active_element() -> Any:
        host_port = holder.get("host")
        if host_port is None:
            return None
        getter = host_port.create_js_global_getter(
            "document",
            wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
        )
        return getter()

    prevented: list[bool] = []

    def tab_event(shift: bool) -> Any:
        return SimpleNamespace(
            key="Tab",
            shiftKey=shift,
            preventDefault=lambda: prevented.append(True),
        )

    with TestRenderer.render(TrapHost) as result:
        panel = result.find_by_attribute("data-testid", "trap-panel")
        assert panel is not None
        assert result.body_node is not None
        first = panel.childNodes[0]
        last = panel.childNodes[1]
        dom = holder["dom"]

        last.focus()
        assert active_element() is last
        dom.dispatch_document_event("keydown", tab_event(False))
        assert active_element() is first
        assert prevented == [True]

        first.focus()
        assert active_element() is first
        dom.dispatch_document_event("keydown", tab_event(True))
        assert active_element() is last
        assert prevented == [True, True]

        result.body_node.focus()
        dom.dispatch_document_event("keydown", tab_event(False))
        assert active_element() is first
        assert prevented == [True, True, True]

        result.body_node.focus()
        dom.dispatch_document_event("keydown", tab_event(True))
        assert active_element() is last
        assert prevented == [True, True, True, True]

        show_trap.value = False
        assert result.find_by_attribute("data-testid", "trap-panel") is None
        dom.dispatch_document_event("keydown", tab_event(False))
        assert prevented == [True, True, True, True]

    media_query = "(max-width: 640px)"
    captured_match: dict[str, Any] = {}
    show_media = Signal(True)

    @define_component(custom_element_name="acc-uicomp005-mq-child")
    def MediaChild(_context: ComponentContext[None]) -> Any:
        match = use_media_query(media_query)
        captured_match["match"] = match
        label = use_computed(lambda: str(match.value))
        return html.DIV({"data-testid": "mq"}, label)

    @define_component(custom_element_name="acc-uicomp005-mq-host")
    def MediaHost(_context: ComponentContext[None]) -> Any:
        with reactive_view:
            if show_media.value:
                return MediaChild()
            return html.SPAN({}, "off")

    with TestRenderer.render(MediaHost) as result:
        port = result.media_query_port
        assert port is not None
        node = result.find_by_attribute("data-testid", "mq")
        assert node is not None
        assert captured_match["match"].value is False
        assert node.textContent == "False"
        port.set_query(media_query, True)
        assert captured_match["match"].value is True
        assert node.textContent == "True"
        show_media.value = False
        assert result.find_by_attribute("data-testid", "mq") is None
        port.set_query(media_query, False)
        assert captured_match["match"].value is True

    monkeypatch.setattr("webcompy.elements.types._suspense.is_live_client", lambda: True)
    async_captured: dict[str, Any] = {}

    @define_component(custom_element_name="acc-uicomp005-async-child")
    async def AsyncChild(context: Any) -> Any:
        await asyncio.sleep(0)
        async_captured["match"] = use_media_query(media_query)
        async_captured["called"] = True
        raise RuntimeError("boom")

    @define_component(custom_element_name="acc-uicomp005-async-root")
    def AsyncRoot(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return html.DIV(
            {},
            suspense(
                fallback=lambda: html.P({}, "loading"),
                children=lambda: AsyncChild(None),
                error_fallback=lambda: html.P({"data-testid": "error-fallback"}, "error"),
            ),
        )

    with TestRenderer.render(AsyncRoot) as result:
        run_sync(holder["scheduler"].drain())
        assert async_captured.get("called") is True
        assert result.find_by_attribute("data-testid", "error-fallback") is not None
        port = result.media_query_port
        assert port is not None
        port.set_query(media_query, True)
        assert async_captured["match"].value is False

    @define_component(custom_element_name="acc-uicomp005-ssr")
    def SsrPage(_context: ComponentContext[None]) -> Any:
        match = use_media_query(media_query, default=True)
        use_outside_click(DomNodeRef(), lambda _ev: None)
        use_focus_trap(DomNodeRef())
        return html.DIV({"data-testid": "mq"}, str(match.value))

    app = create_test_app(root_component=SsrPage, base_url="/")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        rendered = render_app_html(
            app,
            "/",
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        )
    assert not [w for w in caught if issubclass(w.category, UserWarning)]
    assert ">True<" in rendered


@pytest.mark.spec("TEST-UIFORM-009")
def test_input_numeric_attributes_and_zero_preservation() -> None:
    @define_component(custom_element_name="acc-uiform009-int")
    def IntPage(_context: ComponentContext[None]) -> Any:
        return ui.Input({"input_type": "number", "value": 0, "min": 0, "max": 10, "step": 0.5})

    with TestRenderer.render(IntPage) as result:
        body = result.body_node
        assert body is not None
        node = _by_tag(body, "input")[0]
        assert node.getAttribute("type") == "number"
        assert node.getAttribute("value") == "0"
        assert node.getAttribute("min") == "0"
        assert node.getAttribute("max") == "10"
        assert node.getAttribute("step") == "0.5"

    @define_component(custom_element_name="acc-uiform009-float")
    def FloatPage(_context: ComponentContext[None]) -> Any:
        return ui.Input({"input_type": "number", "value": 0.0, "min": None, "max": 10, "step": 0.5})

    with TestRenderer.render(FloatPage) as result:
        body = result.body_node
        assert body is not None
        node = _by_tag(body, "input")[0]
        assert node.getAttribute("value") == "0.0"
        assert node.getAttribute("min") is None
        assert node.getAttribute("max") == "10"
        assert node.getAttribute("step") == "0.5"

    @define_component(custom_element_name="acc-uiform009-signal")
    def SignalPage(_context: ComponentContext[None]) -> Any:
        return ui.Input(
            {
                "input_type": "number",
                "value": Signal(0),
                "min": Signal(0),
                "max": "10",
                "step": Signal(0.5),
            }
        )

    with TestRenderer.render(SignalPage) as result:
        body = result.body_node
        assert body is not None
        node = _by_tag(body, "input")[0]
        assert node.getAttribute("value") == "0"
        assert node.getAttribute("min") == "0"
        assert node.getAttribute("max") == "10"
        assert node.getAttribute("step") == "0.5"

    @define_component(custom_element_name="acc-uiform009-none")
    def NonePage(_context: ComponentContext[None]) -> Any:
        return ui.Input({"input_type": "number", "value": Signal(0.0), "min": 0, "max": None, "step": None})

    with TestRenderer.render(NonePage) as result:
        body = result.body_node
        assert body is not None
        node = _by_tag(body, "input")[0]
        assert node.getAttribute("value") == "0.0"
        assert node.getAttribute("min") == "0"
        assert node.getAttribute("max") is None
        assert node.getAttribute("step") is None


@pytest.mark.spec("TEST-UIPARAM-001")
def test_slider_binding_marks_readout_and_field_gating() -> None:
    int_signal: Signal[int] = Signal(0)

    @define_component(custom_element_name="acc-uiparam001-int")
    def IntPage(_context: ComponentContext[None]) -> Any:
        return ui.Slider(
            {
                "value": int_signal,
                "min": 0,
                "max": 10,
                "step": 2,
                "marks": {0: "Low", 5: "Mid", 10: "High"},
            }
        )

    with TestRenderer.render(IntPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "range")
        assert node.getAttribute("value") == "0"
        assert node.getAttribute("min") == "0"
        assert node.getAttribute("max") == "10"
        assert node.getAttribute("step") == "2"
        marks = _by_class_token(body, "webcompy-slider-mark")
        assert [m.textContent.strip() for m in marks] == ["Low", "Mid", "High"]
        assert [m.getAttribute("data-value") for m in marks] == ["0", "5", "10"]
        _set_and_dispatch(node, "8")
        assert int_signal.value == 8

    float_signal: Signal[float] = Signal(0.0)

    @define_component(custom_element_name="acc-uiparam001-float")
    def FloatPage(_context: ComponentContext[None]) -> Any:
        return ui.Slider(
            {
                "value": float_signal,
                "min": 0,
                "max": 1,
                "step": 0.1,
                "format_value": lambda v: f"{float(v):.1f}",
            }
        )

    with TestRenderer.render(FloatPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "range")
        assert node.getAttribute("value") == "0.0"
        readout = _by_class_token(body, "webcompy-slider-readout")
        assert readout
        assert readout[0].textContent.strip() == "0.0"
        _set_and_dispatch(node, "0.8")
        assert float_signal.value == 0.8
        assert readout[0].textContent.strip() == "0.8"

    def check(v: Any) -> str | None:
        return "too low" if isinstance(v, (int, float)) and v < 0.5 else None

    field = use_field(Signal(0.0), validators=[check])

    @define_component(custom_element_name="acc-uiparam001-field")
    def FieldPage(_context: ComponentContext[None]) -> Any:
        return ui.FormField(
            {"field": field, "label": "Value"},
            slots={"default": lambda: ui.Slider({"field": field, "min": 0, "max": 1, "step": 0.1})},
        )

    with TestRenderer.render(FieldPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "range")
        assert node.getAttribute("value") == "0.0"
        assert node.getAttribute("data-state") == "valid"
        assert node.getAttribute("aria-invalid") is None
        assert node.getAttribute("aria-describedby") is None
        _dispatch(node, "blur")
        assert field.touched.value is True
        assert node.getAttribute("data-state") == "invalid"
        assert node.getAttribute("aria-invalid") == "true"
        assert node.getAttribute("aria-describedby") == _error_region_id(body)
        _set_and_dispatch(node, "0.8")
        assert field.value.value == 0.8
        assert node.getAttribute("data-state") == "valid"
        assert node.getAttribute("aria-invalid") is None
        assert node.getAttribute("aria-describedby") is None


@pytest.mark.spec("TEST-UIPARAM-002")
def test_select_slider_index_mapping_and_fallback() -> None:
    options = ("low", "medium", "high")
    signal: Signal[str] = Signal("low")

    @define_component(custom_element_name="acc-uiparam002-main")
    def MainPage(_context: ComponentContext[None]) -> Any:
        return ui.SelectSlider({"value": signal, "options": options})

    with TestRenderer.render(MainPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "range")
        assert node.getAttribute("aria-valuetext") == "low"
        assert node.getAttribute("aria-valuenow") == "0"
        _set_and_dispatch(node, "2")
        assert signal.value == "high"
        assert node.getAttribute("aria-valuetext") == "high"
        assert node.getAttribute("aria-valuenow") == "2"
        _set_and_dispatch(node, "1")
        assert signal.value == "medium"
        assert node.getAttribute("aria-valuetext") == "medium"
        assert node.getAttribute("aria-valuenow") == "1"

    duplicate: Signal[str] = Signal("same")

    @define_component(custom_element_name="acc-uiparam002-duplicate")
    def DuplicatePage(_context: ComponentContext[None]) -> Any:
        return ui.SelectSlider({"value": duplicate, "options": ["same", "same", "other"]})

    with TestRenderer.render(DuplicatePage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "range")
        assert node.getAttribute("aria-valuenow") == "0"
        _set_and_dispatch(node, "1")
        assert duplicate.value == "same"
        assert node.getAttribute("aria-valuenow") == "1"
        assert node.getAttribute("aria-valuetext") == "same"

    single: Signal[str] = Signal("only")

    @define_component(custom_element_name="acc-uiparam002-single")
    def SinglePage(_context: ComponentContext[None]) -> Any:
        return ui.SelectSlider({"value": single, "options": ["only"]})

    with TestRenderer.render(SinglePage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "range")
        assert node.getAttribute("aria-valuetext") == "only"
        assert node.getAttribute("aria-valuenow") == "0"
        _set_and_dispatch(node, "1")
        assert single.value == "only"
        assert node.getAttribute("aria-valuetext") == "only"
        assert node.getAttribute("aria-valuenow") == "0"

    missing: Signal[str] = Signal("missing")

    @define_component(custom_element_name="acc-uiparam002-missing")
    def MissingPage(_context: ComponentContext[None]) -> Any:
        return ui.SelectSlider({"value": missing, "options": options})

    with TestRenderer.render(MissingPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "range")
        assert node.getAttribute("aria-valuenow") == "0"
        assert node.getAttribute("aria-valuetext") == "low"
        assert missing.value == "low"


@pytest.mark.spec("TEST-UIPARAM-003")
def test_number_input_decimal_stepping_clamping_and_gating() -> None:
    float_signal: Signal[float] = Signal(0.1)

    @define_component(custom_element_name="acc-uiparam003-decimal")
    def DecimalPage(_context: ComponentContext[None]) -> Any:
        return ui.NumberInput({"value": float_signal, "min": 0, "max": 1, "step": 0.2})

    with TestRenderer.render(DecimalPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "number")
        assert node.getAttribute("value") == "0.1"
        assert node.getAttribute("min") == "0"
        assert node.getAttribute("max") == "1"
        assert node.getAttribute("step") == "0.2"
        _click(_stepper(body, "up"))
        assert float_signal.value == 0.3
        _click(_stepper(body, "down"))
        assert float_signal.value == 0.1

    unbounded: Signal[int] = Signal(0)

    @define_component(custom_element_name="acc-uiparam003-unbounded")
    def UnboundedPage(_context: ComponentContext[None]) -> Any:
        return ui.NumberInput({"value": unbounded, "min": None, "max": None, "step": 1})

    with TestRenderer.render(UnboundedPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "number")
        assert node.getAttribute("min") is None
        assert node.getAttribute("max") is None
        assert not _is_disabled(_stepper(body, "down"))
        assert not _is_disabled(_stepper(body, "up"))
        for _ in range(3):
            _click(_stepper(body, "down"))
        assert unbounded.value == -3
        for _ in range(6):
            _click(_stepper(body, "up"))
        assert unbounded.value == 3

    bounded: Signal[int] = Signal(0)

    @define_component(custom_element_name="acc-uiparam003-bounds")
    def BoundsPage(_context: ComponentContext[None]) -> Any:
        return ui.NumberInput({"value": bounded, "min": 0, "max": 2, "step": 1})

    with TestRenderer.render(BoundsPage) as result:
        body = result.body_node
        assert body is not None
        assert _is_disabled(_stepper(body, "down"))
        assert not _is_disabled(_stepper(body, "up"))
        _click(_stepper(body, "up"))
        _click(_stepper(body, "up"))
        assert bounded.value == 2
        assert not _is_disabled(_stepper(body, "down"))
        assert _is_disabled(_stepper(body, "up"))

    clamp_signal: Signal[int] = Signal(5)

    @define_component(custom_element_name="acc-uiparam003-clamp")
    def ClampPage(_context: ComponentContext[None]) -> Any:
        return ui.NumberInput({"value": clamp_signal, "min": 0, "max": 10, "step": 1})

    with TestRenderer.render(ClampPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "number")
        _set_and_dispatch(node, "99")
        _dispatch(node, "blur")
        assert clamp_signal.value == 10
        assert node.value == "10"
        _set_and_dispatch(node, "-5")
        _dispatch(node, "blur")
        assert clamp_signal.value == 0
        assert node.value == "0"

    text_signal: Signal[int] = Signal(5)

    @define_component(custom_element_name="acc-uiparam003-text")
    def TextPage(_context: ComponentContext[None]) -> Any:
        return ui.NumberInput({"value": text_signal, "min": 0, "max": 10, "step": 1})

    with TestRenderer.render(TextPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "number")
        for text in ("NaN", "Inf", "-inf", "-"):
            _set_and_dispatch(node, text)
            assert text_signal.value == 5
            assert node.value == text
            _dispatch(node, "blur")
            assert text_signal.value == 5

    disabled_signal: Signal[bool] = Signal(True)
    controlled: Signal[int] = Signal(5)
    disabled_props: Any = {"value": controlled, "min": 0, "max": 10, "step": 1, "disabled": disabled_signal}

    @define_component(custom_element_name="acc-uiparam003-disabled")
    def DisabledPage(_context: ComponentContext[None]) -> Any:
        return ui.NumberInput(disabled_props)

    with TestRenderer.render(DisabledPage) as result:
        body = result.body_node
        assert body is not None
        assert _is_disabled(_stepper(body, "down"))
        assert _is_disabled(_stepper(body, "up"))
        disabled_signal.value = False
        assert not _is_disabled(_stepper(body, "down"))
        assert not _is_disabled(_stepper(body, "up"))
        _click(_stepper(body, "down"))
        assert controlled.value == 4

    def check(v: Any) -> str | None:
        return "too small" if isinstance(v, (int, float)) and v < 1 else None

    field = use_field(Signal(0), validators=[check])

    @define_component(custom_element_name="acc-uiparam003-field")
    def FieldPage(_context: ComponentContext[None]) -> Any:
        return ui.FormField(
            {"field": field, "label": "Value"},
            slots={"default": lambda: ui.NumberInput({"field": field, "min": 0, "max": 10, "step": 1})},
        )

    with TestRenderer.render(FieldPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "number")
        assert node.getAttribute("data-state") == "valid"
        assert node.getAttribute("aria-invalid") is None
        assert node.getAttribute("aria-describedby") is None
        _dispatch(node, "blur")
        assert field.touched.value is True
        assert node.getAttribute("data-state") == "invalid"
        assert node.getAttribute("aria-invalid") == "true"
        assert node.getAttribute("aria-describedby") == _error_region_id(body)
        _set_and_dispatch(node, "5")
        assert field.value.value == 5
        assert node.getAttribute("data-state") == "valid"
        assert node.getAttribute("aria-invalid") is None
        assert node.getAttribute("aria-describedby") is None


@pytest.mark.spec("TEST-UIPARAM-004")
def test_segmented_control_radiogroup_keyboard_and_all_disabled() -> None:
    signal: Signal[str] = Signal("a")

    @define_component(custom_element_name="acc-uiparam004-main")
    def MainPage(_context: ComponentContext[None]) -> Any:
        return ui.SegmentedControl({"value": signal, "options": _segmented_options()})

    with TestRenderer.render(MainPage) as result:
        body = result.body_node
        assert body is not None
        assert len(_by_role(body, "radiogroup")) == 1
        radios = _radios(body)
        assert len(radios) == 4
        assert [r.textContent.strip() for r in radios] == ["A", "B", "C", "D"]
        assert _checked_indices(body) == [0]
        assert radios[0].getAttribute("aria-checked") == "true"
        assert radios[1].getAttribute("aria-checked") == "false"
        assert _is_disabled(radios[1]) or radios[1].getAttribute("aria-disabled") == "true"
        assert _is_disabled(radios[3]) or radios[3].getAttribute("aria-disabled") == "true"

        _press_key_on_checked(body, "ArrowRight")
        assert signal.value == "c"
        assert _checked_indices(body) == [2]
        _press_key_on_checked(body, "ArrowRight")
        assert signal.value == "a"
        assert _checked_indices(body) == [0]
        _press_key_on_checked(body, "ArrowLeft")
        assert signal.value == "c"
        assert _checked_indices(body) == [2]
        _press_key_on_checked(body, "ArrowLeft")
        assert signal.value == "a"
        assert _checked_indices(body) == [0]
        _press_key_on_checked(body, "End")
        assert signal.value == "c"
        assert _checked_indices(body) == [2]
        _press_key_on_checked(body, "Home")
        assert signal.value == "a"
        assert _checked_indices(body) == [0]

    disabled_signal: Signal[str] = Signal("a")

    @define_component(custom_element_name="acc-uiparam004-all-disabled")
    def AllDisabledPage(_context: ComponentContext[None]) -> Any:
        return ui.SegmentedControl(
            {
                "value": disabled_signal,
                "options": [
                    {"value": "a", "label": "A", "disabled": True},
                    {"value": "b", "label": "B", "disabled": True},
                ],
            }
        )

    with TestRenderer.render(AllDisabledPage) as result:
        body = result.body_node
        assert body is not None
        assert _checked_indices(body) == [0]
        for key in ("ArrowRight", "ArrowLeft", "Home", "End"):
            _press_key_on_checked(body, key)
            assert disabled_signal.value == "a"
            assert _checked_indices(body) == [0]


@pytest.mark.spec("TEST-UIPARAM-005")
def test_date_and_date_range_validation_and_gating() -> None:
    signal: Signal[Any] = Signal("2026-01-15")

    @define_component(custom_element_name="acc-uiparam005-valid")
    def ValidPage(_context: ComponentContext[None]) -> Any:
        return ui.DateInput({"value": signal, "min": "2026-01-01", "max": "2026-12-31"})

    with TestRenderer.render(ValidPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "date")
        assert _dom_value(node) == "2026-01-15"
        assert node.getAttribute("min") == "2026-01-01"
        assert node.getAttribute("max") == "2026-12-31"
        assert node.getAttribute("data-state") == "valid"
        _type_into(node, "2026-03-04")
        assert signal.value == "2026-03-04"
        assert node.getAttribute("data-state") == "valid"
        _type_into(node, "2026-02-30")
        assert signal.value == "2026-03-04"
        assert _dom_value(node) == "2026-02-30"
        assert node.getAttribute("data-state") == "invalid"
        _type_into(node, "2026-03-01")
        assert signal.value == "2026-03-01"
        assert node.getAttribute("data-state") == "valid"

    bad_input_signal: Signal[Any] = Signal("2026-01-15")
    changes: list[Any] = []

    @define_component(custom_element_name="acc-uiparam005-bad-input")
    def BadInputPage(_context: ComponentContext[None]) -> Any:
        return ui.DateInput({"value": bad_input_signal, "on_change": changes.append})

    with TestRenderer.render(BadInputPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "date")
        _type_empty_with_validity(node, True)
        assert bad_input_signal.value == "2026-01-15"
        assert changes == []
        assert node.getAttribute("data-state") == "invalid"
        _type_empty_with_validity(node, False)
        assert bad_input_signal.value is None
        assert changes == [None]
        assert node.getAttribute("data-state") == "valid"

    field = use_field(Signal("2026-01-15"))

    @define_component(custom_element_name="acc-uiparam005-field")
    def FieldPage(_context: ComponentContext[None]) -> Any:
        return ui.FormField(
            {"field": field, "label": "Value"},
            slots={"default": lambda: ui.DateInput({"field": field})},
        )

    with TestRenderer.render(FieldPage) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "date")
        assert node.getAttribute("data-state") == "valid"
        assert node.getAttribute("aria-invalid") is None
        assert node.getAttribute("aria-describedby") is None
        _type_into(node, "2026-02-30")
        assert field.value.value == "2026-01-15"
        assert node.getAttribute("data-state") == "valid"
        assert node.getAttribute("aria-invalid") is None
        _dispatch(node, "blur")
        assert field.touched.value is True
        assert node.getAttribute("data-state") == "invalid"
        assert node.getAttribute("aria-invalid") == "true"
        assert node.getAttribute("aria-describedby") == _error_region_id(body)
        _type_into(node, "2026-03-01")
        assert field.value.value == "2026-03-01"
        assert node.getAttribute("data-state") == "valid"
        assert node.getAttribute("aria-invalid") is None
        assert node.getAttribute("aria-describedby") is None

    range_signal: Signal[Any] = Signal(("2026-01-01", "2026-01-31"))

    @define_component(custom_element_name="acc-uiparam005-range")
    def RangePage(_context: ComponentContext[None]) -> Any:
        return ui.DateRangeInput({"value": range_signal, "min": "2026-01-01", "max": "2026-12-31"})

    with TestRenderer.render(RangePage) as result:
        body = result.body_node
        assert body is not None
        start = _input_by_type(body, "date", 0)
        end = _input_by_type(body, "date", 1)
        assert _dom_value(start) == "2026-01-01"
        assert _dom_value(end) == "2026-01-31"
        assert start.getAttribute("aria-label") == "Start date"
        assert end.getAttribute("aria-label") == "End date"
        _type_into(start, "2026-01-15")
        assert range_signal.value == ("2026-01-15", "2026-01-31")
        _type_into(end, "2026-01-15")
        assert range_signal.value == ("2026-01-15", "2026-01-15")
        assert start.getAttribute("data-state") == "valid"
        assert end.getAttribute("data-state") == "valid"
        _type_into(start, "2026-02-01")
        assert range_signal.value == ("2026-01-15", "2026-01-15")
        assert start.getAttribute("data-state") == "invalid"
        _type_into(start, "2026-01-10")
        assert range_signal.value == ("2026-01-10", "2026-01-15")
        assert start.getAttribute("data-state") == "valid"
        _type_empty_with_validity(start, True)
        assert range_signal.value == ("2026-01-10", "2026-01-15")
        assert start.getAttribute("data-state") == "invalid"
        _type_empty_with_validity(start, False)
        assert range_signal.value == (None, "2026-01-15")
        assert start.getAttribute("data-state") == "valid"

    range_field = use_field(Signal(("2026-01-01", "2026-01-31")))

    @define_component(custom_element_name="acc-uiparam005-range-field")
    def RangeFieldPage(_context: ComponentContext[None]) -> Any:
        return ui.FormField(
            {"field": range_field, "label": "Value"},
            slots={"default": lambda: ui.DateRangeInput({"field": range_field})},
        )

    with TestRenderer.render(RangeFieldPage) as result:
        body = result.body_node
        assert body is not None
        start = _input_by_type(body, "date", 0)
        assert start.getAttribute("data-state") == "valid"
        assert start.getAttribute("aria-invalid") is None
        assert start.getAttribute("aria-describedby") is None
        _type_into(start, "2026-02-01")
        assert range_field.value.value == ("2026-01-01", "2026-01-31")
        assert start.getAttribute("data-state") == "valid"
        assert start.getAttribute("aria-invalid") is None
        _dispatch(start, "blur")
        assert range_field.touched.value is True
        assert start.getAttribute("data-state") == "invalid"
        assert start.getAttribute("aria-invalid") == "true"
        assert start.getAttribute("aria-describedby") == _error_region_id(body)
        _type_into(start, "2026-01-10")
        assert range_field.value.value == ("2026-01-10", "2026-01-31")
        assert start.getAttribute("data-state") == "valid"
        assert start.getAttribute("aria-invalid") is None
        assert start.getAttribute("aria-describedby") is None


@pytest.mark.spec("TEST-UIPARAM-006")
def test_color_input_hex_synchronization_and_gating() -> None:
    signal: Signal[Any] = Signal("#112233")

    @define_component(custom_element_name="acc-uiparam006-main")
    def MainPage(_context: ComponentContext[None]) -> Any:
        return ui.ColorInput({"value": signal})

    with TestRenderer.render(MainPage) as result:
        body = result.body_node
        assert body is not None
        color_node = _input_by_type(body, "color")
        text_node = _input_by_type(body, "text")
        assert _dom_value(color_node) == "#112233"
        assert _dom_value(text_node) == "#112233"
        _type_into(text_node, "#1A2B3C")
        assert signal.value == "#1a2b3c"
        assert _dom_value(text_node) == "#1a2b3c"
        assert _dom_value(color_node) == "#1a2b3c"
        assert text_node.getAttribute("data-state") == "valid"
        _type_into(text_node, "#fff")
        assert signal.value == "#1a2b3c"
        assert _dom_value(color_node) == "#1a2b3c"
        assert _dom_value(text_node) == "#fff"
        assert text_node.getAttribute("data-state") == "invalid"
        _type_into(text_node, "#1A2B3C")
        assert signal.value == "#1a2b3c"
        assert text_node.getAttribute("data-state") == "valid"
        _type_into(text_node, "#zzz")
        assert signal.value == "#1a2b3c"
        assert _dom_value(color_node) == "#1a2b3c"
        assert _dom_value(text_node) == "#zzz"
        assert text_node.getAttribute("data-state") == "invalid"

    picker_signal: Signal[Any] = Signal("#112233")

    @define_component(custom_element_name="acc-uiparam006-picker")
    def PickerPage(_context: ComponentContext[None]) -> Any:
        return ui.ColorInput({"value": picker_signal})

    with TestRenderer.render(PickerPage) as result:
        body = result.body_node
        assert body is not None
        color_node = _input_by_type(body, "color")
        text_node = _input_by_type(body, "text")
        _type_into(color_node, "#00ff00")
        assert picker_signal.value == "#00ff00"
        assert _dom_value(text_node) == "#00ff00"
        assert _dom_value(color_node) == "#00ff00"

    field = use_field(Signal("#112233"))

    @define_component(custom_element_name="acc-uiparam006-field")
    def FieldPage(_context: ComponentContext[None]) -> Any:
        return ui.FormField(
            {"field": field, "label": "Value"},
            slots={"default": lambda: ui.ColorInput({"field": field})},
        )

    with TestRenderer.render(FieldPage) as result:
        body = result.body_node
        assert body is not None
        text_node = _input_by_type(body, "text")
        color_node = _input_by_type(body, "color")
        assert text_node.getAttribute("data-state") == "valid"
        assert text_node.getAttribute("aria-invalid") is None
        assert text_node.getAttribute("aria-describedby") is None
        _type_into(text_node, "#zzz")
        assert field.value.value == "#112233"
        assert text_node.getAttribute("data-state") == "valid"
        assert text_node.getAttribute("aria-invalid") is None
        _dispatch(text_node, "blur")
        assert field.touched.value is True
        assert text_node.getAttribute("data-state") == "invalid"
        assert text_node.getAttribute("aria-invalid") == "true"
        assert text_node.getAttribute("aria-describedby") == _error_region_id(body)
        _type_into(text_node, "#1A2B3C")
        assert field.value.value == "#1a2b3c"
        assert _dom_value(color_node) == "#1a2b3c"
        assert text_node.getAttribute("data-state") == "valid"
        assert text_node.getAttribute("aria-invalid") is None
        assert text_node.getAttribute("aria-describedby") is None


@pytest.mark.spec("TEST-UIPARAM-007")
def test_parameter_form_apply_reset_and_touch_gating() -> None:
    def check(v: Any) -> str | None:
        return "too small" if isinstance(v, (int, float)) and v < 1 else None

    committed_field = use_field(Signal(5), validators=[check])
    committed_name: Signal[str] = Signal("alpha")
    calls: list[dict[str, Any]] = []
    captured: dict[str, Any] = {}

    def builder(controller: Any) -> Any:
        captured["controller"] = controller
        return ui.NumberInput({"field": controller.drafts["count"]})

    @define_component(custom_element_name="acc-uiparam007")
    def Page(_context: ComponentContext[None]) -> Any:
        return ui.ParameterForm(
            {
                "fields": {"count": committed_field, "name": committed_name},
                "builder": builder,
                "on_apply": lambda values: calls.append(dict(values)),
            }
        )

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        controller = captured["controller"]
        drafts = controller.drafts
        assert set(drafts.keys()) == {"count", "name"}
        assert drafts["count"] is not committed_field
        assert drafts["name"] is not committed_name
        assert drafts["count"].value.value == 5
        assert drafts["name"].value == "alpha"
        assert controller.dirty.value is False

        _click(_button_by_label(body, "Apply"))
        assert calls == []
        assert committed_field.value.value == 5
        assert committed_name.value == "alpha"

        draft_field = drafts["count"]
        draft_field.value.value = 0
        assert draft_field.touched.value is False
        assert controller.dirty.value is True
        _click(_button_by_label(body, "Apply"))
        assert calls == []
        assert draft_field.touched.value is True
        assert draft_field.value.value == 0
        assert committed_field.value.value == 5

        _click(_button_by_label(body, "Reset"))
        assert calls == []
        assert drafts["count"].value.value == 5
        assert drafts["name"].value == "alpha"
        assert controller.dirty.value is False
        assert committed_field.value.value == 5
        assert committed_name.value == "alpha"

        drafts["count"].value.value = 9
        drafts["name"].value = "beta"
        assert controller.dirty.value is True
        _click(_button_by_label(body, "Apply"))
        assert calls == [{"count": 9, "name": "beta"}]
        assert committed_field.value.value == 9
        assert committed_name.value == "beta"
        assert controller.dirty.value is False

        _click(_button_by_label(body, "Apply"))
        assert calls == [{"count": 9, "name": "beta"}]


@pytest.mark.spec("TEST-UIPARAM-008")
def test_copy_button_clipboard_state_transitions() -> None:
    holder: dict[str, Any] = {}

    def drain() -> None:
        run_sync(holder["scheduler"].drain())

    def parent_with(port: Any) -> DIScope:
        parent = DIScope()
        parent.provide(CLIPBOARD_PORT_KEY, port)
        return parent

    fake = FakeClipboardPort()
    text_signal: Signal[str] = Signal("hello")

    @define_component(custom_element_name="acc-uiparam008-main")
    def MainPage(_context: ComponentContext[None], _text: Any = text_signal) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return ui.CopyButton({"text": _text}, slots={"default": lambda: "Copy"})

    with TestRenderer.render(MainPage, parent_scope=parent_with(fake)) as result:
        body = result.body_node
        assert body is not None
        assert _clipboard_state(body) == "idle"
        _click(_by_tag(body, "button")[0])
        drain()
        assert _clipboard_state(body) == "copied"
        assert fake.written == ["hello"]
        text_signal.value = "world"
        assert _clipboard_state(body) == "idle"
        _click(_by_tag(body, "button")[0])
        drain()
        assert _clipboard_state(body) == "copied"
        assert fake.written == ["hello", "world"]

    empty_fake = FakeClipboardPort()

    @define_component(custom_element_name="acc-uiparam008-empty")
    def EmptyPage(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return ui.CopyButton({"text": ""}, slots={"default": lambda: "Copy"})

    with TestRenderer.render(EmptyPage, parent_scope=parent_with(empty_fake)) as result:
        body = result.body_node
        assert body is not None
        _click(_by_tag(body, "button")[0])
        drain()
        assert _clipboard_state(body) == "copied"
        assert empty_fake.written == [""]

    failing = FakeClipboardPort(fail_with=PermissionError("denied"))

    @define_component(custom_element_name="acc-uiparam008-fail")
    def FailPage(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return ui.CopyButton({"text": "hello"}, slots={"default": lambda: "Copy"})

    with TestRenderer.render(FailPage, parent_scope=parent_with(failing)) as result:
        body = result.body_node
        assert body is not None
        assert _clipboard_state(body) == "idle"
        _click(_by_tag(body, "button")[0])
        drain()
        assert _clipboard_state(body) == "error"
        assert failing.written == []

    def boom() -> Any:
        raise RuntimeError("clipboard unavailable")

    @define_component(custom_element_name="acc-uiparam008-boom")
    def BoomPage(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return ui.CopyButton({"text": "hello"}, slots={"default": lambda: "Copy"})

    with TestRenderer.render(BoomPage, parent_scope=parent_with(boom)) as result:
        body = result.body_node
        assert body is not None
        assert _clipboard_state(body) == "idle"
        _click(_by_tag(body, "button")[0])
        assert _clipboard_state(body) == "error"

    @define_component(custom_element_name="acc-uiparam008-noop")
    def NoopPage(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return ui.CopyButton({"text": "hello"}, slots={"default": lambda: "Copy"})

    with TestRenderer.render(NoopPage, parent_scope=parent_with(ServerClipboardPort())) as result:
        body = result.body_node
        assert body is not None
        _click(_by_tag(body, "button")[0])
        drain()
        assert _clipboard_state(body) == "idle"


@pytest.mark.spec("TEST-UIPARAM-009")
def test_download_button_payload_dispatch_and_mime_defaults() -> None:
    @define_component(custom_element_name="acc-uiparam009-str")
    def StrPage(_context: ComponentContext[None]) -> Any:
        return ui.DownloadButton({"data": "hello", "filename": "hello.txt"}, slots={"default": lambda: "DL"})

    with TestRenderer.render(StrPage) as result:
        assert result.download_port is not None
        assert result.download_port.downloads == []
        body = result.body_node
        assert body is not None
        _click(_by_tag(body, "button")[0])
        assert result.download_port.downloads == [
            DownloadRecord(filename="hello.txt", data=b"hello", mime_type="text/plain;charset=utf-8")
        ]

    @define_component(custom_element_name="acc-uiparam009-bytes")
    def BytesPage(_context: ComponentContext[None]) -> Any:
        return ui.DownloadButton({"data": b"\x00\x01", "filename": "blob.bin"}, slots={"default": lambda: "DL"})

    with TestRenderer.render(BytesPage) as result:
        assert result.download_port is not None
        body = result.body_node
        assert body is not None
        _click(_by_tag(body, "button")[0])
        assert result.download_port.downloads == [
            DownloadRecord(filename="blob.bin", data=b"\x00\x01", mime_type="application/octet-stream")
        ]

    str_calls: list[str] = []

    def produce_str() -> str:
        str_calls.append("called")
        return "lazy"

    @define_component(custom_element_name="acc-uiparam009-callable-str")
    def CallableStrPage(_context: ComponentContext[None]) -> Any:
        return ui.DownloadButton({"data": produce_str, "filename": "lazy.txt"}, slots={"default": lambda: "DL"})

    with TestRenderer.render(CallableStrPage) as result:
        assert result.download_port is not None
        assert str_calls == []
        body = result.body_node
        assert body is not None
        _click(_by_tag(body, "button")[0])
        assert str_calls == ["called"]
        assert result.download_port.downloads == [
            DownloadRecord(filename="lazy.txt", data=b"lazy", mime_type="text/plain;charset=utf-8")
        ]

    bytes_calls: list[str] = []

    def produce_bytes() -> bytes:
        bytes_calls.append("called")
        return b"\xff"

    @define_component(custom_element_name="acc-uiparam009-callable-bytes")
    def CallableBytesPage(_context: ComponentContext[None]) -> Any:
        return ui.DownloadButton({"data": produce_bytes, "filename": "lazy.bin"}, slots={"default": lambda: "DL"})

    with TestRenderer.render(CallableBytesPage) as result:
        assert result.download_port is not None
        assert bytes_calls == []
        body = result.body_node
        assert body is not None
        _click(_by_tag(body, "button")[0])
        assert bytes_calls == ["called"]
        assert result.download_port.downloads == [
            DownloadRecord(filename="lazy.bin", data=b"\xff", mime_type="application/octet-stream")
        ]

    @define_component(custom_element_name="acc-uiparam009-empty-str")
    def EmptyStrPage(_context: ComponentContext[None]) -> Any:
        return ui.DownloadButton({"data": "", "filename": "empty.txt"}, slots={"default": lambda: "DL"})

    with TestRenderer.render(EmptyStrPage) as result:
        assert result.download_port is not None
        body = result.body_node
        assert body is not None
        _click(_by_tag(body, "button")[0])
        assert result.download_port.downloads == [
            DownloadRecord(filename="empty.txt", data=b"", mime_type="text/plain;charset=utf-8")
        ]

    @define_component(custom_element_name="acc-uiparam009-empty-bytes")
    def EmptyBytesPage(_context: ComponentContext[None]) -> Any:
        return ui.DownloadButton({"data": b"", "filename": "empty.bin"}, slots={"default": lambda: "DL"})

    with TestRenderer.render(EmptyBytesPage) as result:
        assert result.download_port is not None
        body = result.body_node
        assert body is not None
        _click(_by_tag(body, "button")[0])
        assert result.download_port.downloads == [
            DownloadRecord(filename="empty.bin", data=b"", mime_type="application/octet-stream")
        ]


@pytest.mark.spec("TEST-UIPARAM-010")
def test_parameter_controls_api_validation_cls_and_namespace_parity() -> None:
    for name, kebab_name in _ALL_PARAMETER_CONTROLS.items():
        assert getattr(ui, name) is getattr(ui_components, name), name
        assert getattr(ui, name) is not getattr(ui_headless, name), name
        assert name in ui.__all__, name
        assert name in ui_components.__all__, name
        assert name in ui_headless.__all__, name
        assert f"{name}Props" in ui.__all__, name
        assert f"{name}Props" in ui_components.__all__, name
        assert f"{name}Props" in ui_headless.__all__, name
        assert getattr(ui_headless, name).custom_element_name == f"headless-{kebab_name}", name
        assert getattr(ui_components, name).custom_element_name == f"webcompy-{kebab_name}", name

    slider_field = use_field(Signal(0))
    select_field = use_field(Signal("low"))
    number_field = use_field(Signal(0))
    segmented_field = use_field(Signal("a"))
    date_field = use_field(Signal("2026-01-15"))
    range_field = use_field(Signal(("2026-01-01", "2026-01-31")))
    color_field = use_field(Signal("#112233"))

    bad_calls: tuple[tuple[type[Exception], Any], ...] = (
        (ValueError, lambda: ui.Slider({"value": Signal(0), "min": 10, "max": 10})),
        (ValueError, lambda: ui.Slider({"value": Signal(0), "min": 0, "max": 10, "step": 0})),
        (ValueError, lambda: ui.Slider({"value": Signal(0), "min": 0, "max": 10, "step": -1})),
        (ValueError, lambda: ui.SelectSlider({"value": Signal("low"), "options": []})),
        (ValueError, lambda: ui.SegmentedControl({"value": Signal("a"), "options": []})),
        (ValueError, lambda: ui.NumberInput({"value": Signal(0.0), "min": 0, "max": 10, "step": 0})),
        (ValueError, lambda: ui.NumberInput({"value": Signal(5), "min": 10, "max": 0, "step": 1})),
        (ValueError, lambda: ui.NumberInput({"value": Signal(0), "min": 0, "max": 10, "step": 0.5})),
        (
            ValueError,
            lambda: ui.DownloadButton({"data": "x", "filename": "   "}, slots={"default": lambda: "x"}),
        ),
        (
            ValueError,
            lambda: ui.DownloadButton({"data": "x", "filename": ""}, slots={"default": lambda: "x"}),
        ),
        (
            WebComPyException,
            lambda: ui.Slider({"field": slider_field, "value": Signal(0), "min": 0, "max": 10}),
        ),
        (
            WebComPyException,
            lambda: ui.SelectSlider({"field": select_field, "value": Signal("low"), "options": ["low", "high"]}),
        ),
        (
            WebComPyException,
            lambda: ui.NumberInput({"field": number_field, "value": Signal(0), "min": 0, "max": 10}),
        ),
        (
            WebComPyException,
            lambda: ui.SegmentedControl(
                {"field": segmented_field, "value": Signal("a"), "options": _segmented_options()}
            ),
        ),
        (
            WebComPyException,
            lambda: ui.DateInput({"field": date_field, "value": Signal("2026-01-15")}),
        ),
        (
            WebComPyException,
            lambda: ui.DateRangeInput({"field": range_field, "value": Signal(("2026-01-01", "2026-01-31"))}),
        ),
        (
            WebComPyException,
            lambda: ui.ColorInput({"field": color_field, "value": Signal("#112233")}),
        ),
    )
    for index, (exc_type, bad_call) in enumerate(bad_calls):

        @define_component(custom_element_name=f"acc-uiparam010-err-{index}")
        def ErrPage(_context: ComponentContext[None], fn: Any = bad_call) -> Any:
            return fn()

        with pytest.raises(exc_type), TestRenderer.render(ErrPage):
            pass

    for index, (name, kebab_name) in enumerate(_ALL_PARAMETER_CONTROLS.items()):
        component = getattr(ui, name)
        props = _minimal_parameter_props(name)
        props["cls"] = f"user-{kebab_name}-root"
        sub_key, sub_framework = _CLS_SUBPARTS[name]
        props[sub_key] = f"user-{kebab_name}-sub"

        @define_component(custom_element_name=f"acc-uiparam010-cls-{index}")
        def ClsPage(_context: ComponentContext[None], c: Any = component, p: Any = props) -> Any:
            if c is ui.CopyButton or c is ui.DownloadButton:
                return c(p, slots={"default": lambda: "ACT"})
            return c(p)

        with TestRenderer.render(ClsPage) as result:
            html_text = result.to_html()
            assert html_text.index(f"webcompy-{kebab_name}") < html_text.index(f"user-{kebab_name}-root"), name
            body = result.body_node
            assert body is not None
            sub_nodes = _by_class_token(body, f"user-{kebab_name}-sub")
            assert sub_nodes, name
            sub_class = sub_nodes[0].getAttribute("class") or ""
            assert sub_class.index(sub_framework) < sub_class.index(f"user-{kebab_name}-sub"), name

    legacy_cases = [(name, key) for name in _ALL_PARAMETER_CONTROLS for key in ("class_name", "class_legacy")]
    for index, (name, key) in enumerate(legacy_cases):
        component = getattr(ui, name)
        props = _minimal_parameter_props(name)
        props[key] = "legacy"

        @define_component(custom_element_name=f"acc-uiparam010-legacy-{index}")
        def LegacyPage(_context: ComponentContext[None], c: Any = component, p: Any = props) -> Any:
            return c(p)

        with pytest.raises(TypeError), TestRenderer.render(LegacyPage):
            pass


@pytest.mark.spec("TEST-UIPARAM-011")
def test_external_parameter_form_controller_injection_and_conflicts() -> None:
    from webcompy.ui.headless import ParameterFormController

    layers: list[tuple[Any, str]] = [(ui_headless.ParameterForm, "headless"), (ui.ParameterForm, "themed")]
    for parameter_form, layer in layers:
        controller = ParameterFormController(fields=None, on_apply=None)
        committed: Signal[int] = Signal(5)
        draft: Signal[int] = Signal(5)
        controller.register("count", committed, draft)
        captured: dict[str, Any] = {}

        def builder(received: Any, _captured: dict[str, Any] = captured, _draft: Any = draft) -> Any:
            _captured["controller"] = received
            return ui.NumberInput({"value": _draft})

        accepted_props: dict[str, Any] = {
            "controller": controller,
            "fields": None,
            "on_apply": None,
            "builder": builder,
        }

        @define_component(custom_element_name=f"acc-uiparam011-{layer}-ok")
        def AcceptedPage(_context: ComponentContext[None], c: Any = parameter_form, p: Any = accepted_props) -> Any:
            return c(p)

        with TestRenderer.render(AcceptedPage) as result:
            assert captured["controller"] is controller
            assert _button_by_label(result.body_node, "Apply") is not None
            assert _button_by_label(result.body_node, "Reset") is not None
            assert controller.dirty.value is False
        controller.dispose()

        conflict_props_list: list[dict[str, Any]] = [
            {"controller": ParameterFormController(), "fields": {}, "on_apply": None},
            {"controller": ParameterFormController(), "fields": None, "on_apply": lambda values: None},
        ]
        for index, conflict_props in enumerate(conflict_props_list):

            @define_component(custom_element_name=f"acc-uiparam011-{layer}-conflict-{index}")
            def ConflictPage(_context: ComponentContext[None], c: Any = parameter_form, p: Any = conflict_props) -> Any:
                return c(p)

            with pytest.raises(WebComPyException), TestRenderer.render(ConflictPage):
                pass


@pytest.mark.spec("TEST-UIPARAM-011")
def test_external_controller_register_dirty_apply_reset_and_dispose() -> None:
    from webcompy.forms import Field
    from webcompy.signal import Computed
    from webcompy.ui.headless import ParameterFormController

    dup_controller = ParameterFormController()
    dup_controller.register("count", Signal(5), Signal(5))
    with pytest.raises(WebComPyException):
        dup_controller.register("count", Signal(6), Signal(6))
    dup_controller.dispose()

    mismatch_controller = ParameterFormController()
    with pytest.raises(WebComPyException):
        mismatch_controller.register("count", use_field(Signal(5)), Signal(5))
    mismatch_controller.dispose()

    bad_field_controller = ParameterFormController()
    with pytest.raises(WebComPyException):
        bad_field_controller.register(
            "count",
            Field(cast("Any", Computed(lambda: 5))),
            use_field(Signal(5)),
        )
    bad_field_controller.dispose()

    calls: list[dict[str, Any]] = []
    captured: dict[str, Any] = {}
    controller = ParameterFormController(
        fields=None,
        on_apply=lambda values: calls.append(dict(values)),
    )
    assert controller.dirty.value is False
    committed_name: Signal[str] = Signal("alpha")
    draft_name: Signal[str] = Signal("alpha")
    controller.register("name", committed_name, draft_name)
    assert controller.dirty.value is False

    def builder(received: Any) -> Any:
        captured["controller"] = received
        return ui.Input(cast("Any", {"value": draft_name}))

    @define_component(custom_element_name="acc-uiparam011-apply-reset")
    def ApplyResetPage(_context: ComponentContext[None]) -> Any:
        return ui.ParameterForm(
            {
                "controller": controller,
                "fields": None,
                "on_apply": None,
                "builder": builder,
            }
        )

    with TestRenderer.render(ApplyResetPage) as result:
        body = result.body_node
        assert body is not None
        assert captured["controller"] is controller
        assert controller.dirty.value is False
        draft_name.value = "beta"
        assert controller.dirty.value is True
        _click(_button_by_label(body, "Reset"))
        assert calls == []
        assert draft_name.value == "alpha"
        assert committed_name.value == "alpha"
        assert controller.dirty.value is False
        draft_name.value = "beta"
        _click(_button_by_label(body, "Apply"))
        assert calls == [{"name": "beta"}]
        assert committed_name.value == "beta"
        assert controller.dirty.value is False
        _click(_button_by_label(body, "Apply"))
        assert calls == [{"name": "beta"}]

    controller.dispose()
    controller.dispose()
