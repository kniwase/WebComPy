"""Unit tests for Pills/TimeInput/DateTimeInput stubs, parse-error clearing, and unmount teardown."""

from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any, cast

from webcompy.components import ComponentContext, define_component
from webcompy.components._component import _active_app_context
from webcompy.forms import use_field
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import Signal
from webcompy_testing import TestRenderer, VirtualDOMEvent, run_sync

_page_counter = [0]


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
        if current is None:
            continue
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for i in range(children.length - 1, -1, -1):
                stack.append(children[i])
    return found


def _by_tag(root: Any, tag: str) -> list[Any]:
    lowered = tag.lower()
    return _find_all(root, lambda n: getattr(n, "nodeName", "").lower() == lowered)


def _element(component: Any, props: dict[str, Any]) -> Any:
    return lambda: component(cast("Any", dict(props)))


def _page(factory: Any) -> Any:
    @define_component(custom_element_name=_next_name("test-pills-temporal-page"))
    def Page(_ctx: ComponentContext[Any], _factory: Any = factory) -> Any:
        return _factory()

    return Page


def _render(factory: Any) -> Any:
    return TestRenderer.render(_page(factory))


def _dispatch(node: Any, event_type: str) -> None:
    node.dispatchEvent(VirtualDOMEvent(event_type, bubbles=True, cancelable=True))


def _click(node: Any) -> None:
    _dispatch(node, "click")


def _flush(result: Any) -> None:
    run_sync(result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain())


def _input_by_type(body: Any, input_type: str) -> Any:
    inputs = _find_all(
        body,
        lambda n: getattr(n, "nodeName", "").upper() == "INPUT" and n.getAttribute("type") == input_type,
    )
    assert inputs, f"expected an input of type {input_type}"
    return inputs[0]


def _dom_value(node: Any) -> Any:
    value = getattr(node, "value", None)
    if value not in (None, ""):
        return value
    return node.getAttribute("value")


def _type_into(node: Any, value: Any) -> None:
    node.value = value
    _dispatch(node, "input")
    _dispatch(node, "change")


def _pill_options() -> list[dict[str, Any]]:
    return [
        {"value": "a", "label": "A"},
        {"value": "b", "label": "B"},
    ]


def test_pills_temporal_namespace_tags_and_pill_option_shape() -> None:
    import webcompy.ui as ui_ns
    import webcompy.ui.components as components_ns
    import webcompy.ui.headless as headless_ns

    assert ui_ns.PillOption is components_ns.PillOption
    assert ui_ns.PillOption is headless_ns.PillOption
    assert headless_ns.PillOption.__total__ is True
    annotations = getattr(headless_ns.PillOption, "__annotations__", {})
    assert set(annotations) == {"value", "label", "disabled"}
    required_keys = getattr(headless_ns.PillOption, "__required_keys__", set())
    assert "value" in required_keys
    assert "label" in required_keys
    assert "NotRequired" in str(annotations.get("disabled"))

    for namespace in (ui_ns, components_ns, headless_ns):
        for name in (
            "Pills",
            "PillsProps",
            "PillOption",
            "TimeInput",
            "TimeInputProps",
            "DateTimeInput",
            "DateTimeInputProps",
        ):
            assert name in namespace.__all__

    assert ui_ns.Pills is components_ns.Pills
    assert ui_ns.Pills is not headless_ns.Pills
    assert ui_ns.PillsProps is components_ns.PillsProps
    assert ui_ns.TimeInput is components_ns.TimeInput
    assert ui_ns.TimeInput is not headless_ns.TimeInput
    assert ui_ns.TimeInputProps is components_ns.TimeInputProps
    assert ui_ns.DateTimeInput is components_ns.DateTimeInput
    assert ui_ns.DateTimeInput is not headless_ns.DateTimeInput
    assert ui_ns.DateTimeInputProps is components_ns.DateTimeInputProps

    assert headless_ns.Pills.custom_element_name == "headless-pills"
    assert components_ns.Pills.custom_element_name == "webcompy-pills"
    assert ui_ns.Pills.custom_element_name == "webcompy-pills"
    assert headless_ns.TimeInput.custom_element_name == "headless-time-input"
    assert components_ns.TimeInput.custom_element_name == "webcompy-time-input"
    assert ui_ns.TimeInput.custom_element_name == "webcompy-time-input"
    assert headless_ns.DateTimeInput.custom_element_name == "headless-date-time-input"
    assert components_ns.DateTimeInput.custom_element_name == "webcompy-date-time-input"
    assert ui_ns.DateTimeInput.custom_element_name == "webcompy-date-time-input"


def test_pills_multi_live_non_sequence_clears_parse_error_and_reports_type_error() -> None:
    from webcompy.ui.headless import Pills

    backing: Signal[Any] = Signal(["a"])
    field = use_field(backing)
    props: dict[str, Any] = {
        "field": field,
        "options": _pill_options(),
        "selection_mode": "multi",
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(Pills, props)) as result:
            body = result.body_node
            assert body is not None
            buttons = _by_tag(body, "button")
            assert [b.getAttribute("aria-pressed") for b in buttons] == ["true", "false"]

            field._set_parse_error("stale parse error")
            assert field._parse_error.value is not None
            app_ctx.errors.clear()

            backing.value = cast("Any", "abc")
            _flush(result)

            type_errors = [e for e in app_ctx.errors if isinstance(e, TypeError)]
            assert len(type_errors) == 1
            assert field._parse_error.value is None
            assert backing.value == "abc"
            buttons = _by_tag(body, "button")
            assert [b.getAttribute("aria-pressed") for b in buttons] == ["false", "false"]

            _click(buttons[0])
            assert backing.value == ["a"]
    finally:
        _active_app_context.reset(token)


def test_time_input_live_non_str_field_value_clears_parse_error_and_reports_type_error() -> None:
    from webcompy.ui.headless import TimeInput

    backing: Signal[Any] = Signal("09:30")
    field = use_field(backing)
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(TimeInput, {"field": field})) as result:
            body = result.body_node
            assert body is not None
            node = _input_by_type(body, "time")
            assert _dom_value(node) == "09:30"

            _type_into(node, "99:99")
            assert field._parse_error.value is not None
            assert _dom_value(node) == "99:99"
            app_ctx.errors.clear()

            bad_value = datetime.time(9, 30)
            backing.value = bad_value
            _flush(result)

            type_errors = [e for e in app_ctx.errors if isinstance(e, TypeError)]
            assert len(type_errors) == 1
            assert field._parse_error.value is None
            assert _dom_value(node) in (None, "")
            assert backing.value is bad_value
    finally:
        _active_app_context.reset(token)


def test_date_time_input_live_non_str_field_value_clears_parse_error_and_reports_type_error() -> None:
    from webcompy.ui.headless import DateTimeInput

    backing: Signal[Any] = Signal("2026-01-01T09:30")
    field = use_field(backing)
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DateTimeInput, {"field": field})) as result:
            body = result.body_node
            assert body is not None
            node = _input_by_type(body, "datetime-local")
            assert _dom_value(node) == "2026-01-01T09:30"

            _type_into(node, "99:99")
            assert field._parse_error.value is not None
            app_ctx.errors.clear()

            bad_value = datetime.datetime(2026, 1, 1, 9, 30)
            backing.value = bad_value
            _flush(result)

            type_errors = [e for e in app_ctx.errors if isinstance(e, TypeError)]
            assert len(type_errors) == 1
            assert field._parse_error.value is None
            assert _dom_value(node) in (None, "")
            assert backing.value is bad_value
    finally:
        _active_app_context.reset(token)


def test_pills_multi_unmount_via_remove_element_detaches_observers() -> None:
    from webcompy.ui.headless import Pills

    backing: Signal[Any] = Signal(["a"])
    field = use_field(backing)
    props: dict[str, Any] = {
        "field": field,
        "options": _pill_options(),
        "selection_mode": "multi",
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(Pills, props)) as result:
            assert result.body_node is not None
            result._instance._remove_element()
            app_ctx.errors.clear()

            backing.value = cast("Any", "abc")
            field._parse_error.value = "after unmount"
            _flush(result)

            assert [e for e in app_ctx.errors if isinstance(e, TypeError)] == []
            assert backing.value == "abc"
            assert field._parse_error.value == "after unmount"
    finally:
        _active_app_context.reset(token)


def test_time_input_unmount_via_remove_element_detaches_observers() -> None:
    from webcompy.ui.headless import TimeInput

    backing: Signal[Any] = Signal("09:30")
    field = use_field(backing)
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(TimeInput, {"field": field})) as result:
            assert result.body_node is not None
            result._instance._remove_element()
            app_ctx.errors.clear()

            backing.value = cast("Any", 123)
            field._parse_error.value = "after unmount"
            _flush(result)

            assert [e for e in app_ctx.errors if isinstance(e, TypeError)] == []
            assert backing.value == 123
            assert field._parse_error.value == "after unmount"
    finally:
        _active_app_context.reset(token)


def test_date_time_input_unmount_via_remove_element_detaches_observers() -> None:
    from webcompy.ui.headless import DateTimeInput

    backing: Signal[Any] = Signal("2026-01-01T09:30")
    field = use_field(backing)
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DateTimeInput, {"field": field})) as result:
            assert result.body_node is not None
            result._instance._remove_element()
            app_ctx.errors.clear()

            backing.value = cast("Any", 123)
            field._parse_error.value = "after unmount"
            _flush(result)

            assert [e for e in app_ctx.errors if isinstance(e, TypeError)] == []
            assert backing.value == 123
            assert field._parse_error.value == "after unmount"
    finally:
        _active_app_context.reset(token)


def test_temporal_apply_valid_does_not_overwrite_sync_subscriber_rewrite() -> None:
    from webcompy.ui.headless import DateTimeInput, TimeInput

    time_sig: Signal[Any] = Signal("09:00")
    time_rewrote = [False]

    def _rewrite_time(val: Any) -> None:
        if val == "10:15" and not time_rewrote[0]:
            time_rewrote[0] = True
            time_sig.value = "11:00"

    time_sig.on_after_updating(_rewrite_time)
    with _render(_element(TimeInput, {"value": time_sig})) as result:
        body = result.body_node
        assert body is not None
        node = _by_tag(body, "input")[0]
        node.value = "10:15"
        node.dispatchEvent(VirtualDOMEvent("input", bubbles=True, cancelable=True))
        _flush(result)
        assert time_rewrote[0] is True
        assert time_sig.value == "11:00"
        assert node.getAttribute("value") == "11:00"

    dt_sig: Signal[Any] = Signal("2026-01-01T09:00")
    dt_rewrote = [False]

    def _rewrite_dt(val: Any) -> None:
        if val == "2026-01-02T10:15" and not dt_rewrote[0]:
            dt_rewrote[0] = True
            dt_sig.value = "2026-01-03T11:00"

    dt_sig.on_after_updating(_rewrite_dt)
    with _render(_element(DateTimeInput, {"value": dt_sig})) as result:
        body = result.body_node
        assert body is not None
        node = _by_tag(body, "input")[0]
        node.value = "2026-01-02T10:15"
        node.dispatchEvent(VirtualDOMEvent("input", bubbles=True, cancelable=True))
        _flush(result)
        assert dt_rewrote[0] is True
        assert dt_sig.value == "2026-01-03T11:00"
        assert node.getAttribute("value") == "2026-01-03T11:00"


def test_pills_single_does_not_conflate_false_with_zero() -> None:
    from webcompy.ui.headless import Pills

    value_sig: Signal[Any] = Signal(False)
    props: dict[str, Any] = {
        "value": value_sig,
        "options": [{"value": 0, "label": "Zero"}, {"value": 1, "label": "One"}],
    }
    with _render(_element(Pills, props)) as result:
        body = result.body_node
        assert body is not None
        buttons = _by_tag(body, "button")
        assert buttons[0].getAttribute("aria-checked") == "false"
        assert buttons[1].getAttribute("aria-checked") == "false"
        buttons[1].dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
        _flush(result)
        assert value_sig.value == 1
        assert type(value_sig.value) is int
        assert buttons[1].getAttribute("aria-checked") == "true"
        buttons[0].dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
        _flush(result)
        assert value_sig.value == 0
        assert type(value_sig.value) is int
        assert buttons[0].getAttribute("aria-checked") == "true"
        buttons[0].dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
        _flush(result)
        assert value_sig.value is None
