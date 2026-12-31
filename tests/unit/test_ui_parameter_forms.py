"""Unit tests for DateInput, DateRangeInput, ColorInput, and ParameterForm."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.exception import WebComPyException
from webcompy.forms import use_field
from webcompy.signal import Signal
from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing import TestRenderer

_page_counter = 0


def _next_page_name(prefix: str) -> str:
    global _page_counter
    _page_counter += 1
    return f"{prefix}-{_page_counter}"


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


def _dispatch(node: Any, event_type: str, key: str | None = None) -> None:
    event = VirtualDOMEvent(event_type, bubbles=True, cancelable=True)
    if key is not None:
        cast("Any", event).key = key
    node.dispatchEvent(event)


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


def _page(factory: Any) -> Any:
    @define_component(custom_element_name=_next_page_name("test-param-form-page"))
    def Page(ctx: ComponentContext[Any], _factory: Any = factory) -> Any:
        return _factory()

    return Page


def _render(factory: Any) -> Any:
    return TestRenderer.render(_page(factory))


def _render_raises(factory: Any, exc_type: Any, match: str) -> None:
    with pytest.raises(exc_type, match=match), _render(factory):
        pass


def _element(component: Any, props: dict[str, Any]) -> Any:
    return lambda: component(cast("Any", dict(props)))


def _form_field_element(field: Any, control_factory: Any, form_field: Any) -> Any:
    def factory() -> Any:
        return form_field(
            cast("Any", {"field": field, "label": "Value"}),
            slots={"default": lambda: control_factory()},
        )

    return factory


def _error_region_id(body: Any) -> Any:
    region = next(n for n in _find_all(body, lambda n: n.getAttribute("role") == "alert"))
    return region.getAttribute("id")


def _date_inputs(body: Any) -> list[Any]:
    return _find_all(body, lambda n: n.nodeName == "INPUT" and n.getAttribute("type") == "date")


def _date_input(body: Any, index: int = 0) -> Any:
    inputs = _date_inputs(body)
    if len(inputs) <= index:
        raise AssertionError("expected a date input")
    return inputs[index]


def _typed_input(body: Any, input_type: str) -> Any:
    for node in _find_all(body, lambda n: n.nodeName == "INPUT" and n.getAttribute("type") == input_type):
        return node
    raise AssertionError(f"expected an input of type {input_type}")


def _button_by_label(body: Any, label: str) -> Any:
    buttons = _find_all(body, lambda n: n.nodeName == "BUTTON")
    for node in buttons:
        if (node.textContent or "").strip().lower() == label.lower():
            return node
    for node in buttons:
        if label.lower() in (node.getAttribute("aria-label") or "").lower():
            return node
    raise AssertionError(f"expected a button labelled {label!r}")


def _layer_component(headless_name: str, layer: str) -> Any:
    if layer == "headless":
        import webcompy.ui.headless as headless_ns

        return getattr(headless_ns, headless_name)
    import webcompy.ui.components as components_ns

    return getattr(components_ns, headless_name)


def _layer_form_field(layer: str) -> Any:
    if layer == "headless":
        from webcompy.ui.headless import FormField

        return FormField
    from webcompy.ui.components import FormField

    return FormField


@pytest.mark.spec("TEST-UIPARAM-005")
class TestDateInput:
    """DateInput calendar validation, bounds, gating, and validation errors."""

    def test_valid_date_commits_and_renders_bounds(self) -> None:
        from webcompy.ui import DateInput

        signal: Signal[Any] = Signal("2026-01-15")
        props = {"value": signal, "min": "2026-01-01", "max": "2026-12-31"}
        with _render(_element(DateInput, props)) as result:
            node = _date_input(result.body_node)
            assert node.getAttribute("type") == "date"
            assert _dom_value(node) == "2026-01-15"
            assert node.getAttribute("min") == "2026-01-01"
            assert node.getAttribute("max") == "2026-12-31"
            assert node.getAttribute("data-state") == "valid"
            _type_into(node, "2026-03-04")
            assert signal.value == "2026-03-04"
            assert node.getAttribute("data-state") == "valid"

    def test_impossible_calendar_date_rejected_without_committing(self) -> None:
        from webcompy.ui.headless import DateInput

        signal: Signal[Any] = Signal("2026-01-15")
        with _render(_element(DateInput, {"value": signal})) as result:
            node = _date_input(result.body_node)
            _type_into(node, "2026-02-30")
            assert signal.value == "2026-01-15"
            assert _dom_value(node) == "2026-02-30"
            assert node.getAttribute("data-state") == "invalid"
            _type_into(node, "2026-03-01")
            assert signal.value == "2026-03-01"
            assert node.getAttribute("data-state") == "valid"

    def test_optional_empty_clear_commits_none(self) -> None:
        from webcompy.ui import DateInput

        signal: Signal[Any] = Signal("2026-01-15")
        with _render(_element(DateInput, {"value": signal})) as result:
            node = _date_input(result.body_node)
            _type_into(node, "")
            assert signal.value is None
            assert node.getAttribute("data-state") == "valid"

    def test_bad_input_empty_retains_invalid_draft_without_committing(self) -> None:
        from webcompy.ui.headless import DateInput

        signal: Signal[Any] = Signal("2026-01-15")
        changes: list[Any] = []
        props: dict[str, Any] = {"value": signal, "on_change": changes.append}
        with _render(_element(DateInput, props)) as result:
            node = _date_input(result.body_node)
            _type_empty_with_validity(node, True)
            assert signal.value == "2026-01-15"
            assert changes == []
            assert node.getAttribute("data-state") == "invalid"
            _type_empty_with_validity(node, False)
            assert signal.value is None
            assert changes == [None]
            assert node.getAttribute("data-state") == "valid"

        field = use_field(Signal("2026-01-15"))
        with _render(_element(DateInput, {"field": field})) as result:
            node = _date_input(result.body_node)
            _type_empty_with_validity(node, True)
            assert field.value.value == "2026-01-15"
            assert field.invalid.value is True
            assert "Invalid date" in field.errors.value

    @pytest.mark.parametrize("typed", ["2025-12-31", "2027-01-01"])
    def test_min_max_bounds_flag_invalid_without_committing(self, typed: str) -> None:
        from webcompy.ui.headless import DateInput

        signal: Signal[Any] = Signal("2026-06-15")
        props = {"value": signal, "min": "2026-01-01", "max": "2026-12-31"}
        with _render(_element(DateInput, props)) as result:
            node = _date_input(result.body_node)
            _type_into(node, typed)
            assert signal.value == "2026-06-15"
            assert node.getAttribute("data-state") == "invalid"

    @pytest.mark.parametrize("layer", ["headless", "themed"])
    def test_formfield_touched_and_invalid_gating(self, layer: str) -> None:
        date_input = _layer_component("DateInput", layer)
        form_field = _layer_form_field(layer)

        field = use_field(Signal("2026-01-15"))
        control = _element(date_input, {"field": field})
        factory = _form_field_element(field, control, form_field)
        with _render(factory) as result:
            body = result.body_node
            node = _date_input(body)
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

    def test_dual_field_and_value_raises(self) -> None:
        from webcompy.ui import DateInput

        field = use_field(Signal("2026-01-15"))
        factory = _element(DateInput, {"field": field, "value": Signal("2026-01-15")})
        _render_raises(factory, WebComPyException, "not both")

    @pytest.mark.parametrize(
        ("layer", "framework", "input_framework"),
        [
            ("headless", "webcompy-headless-date-input", "webcompy-headless-date-input-input"),
            ("themed", "webcompy-date-input", "webcompy-date-input-input"),
        ],
    )
    def test_cls_hooks_append_after_defaults(self, layer: str, framework: str, input_framework: str) -> None:
        date_input = _layer_component("DateInput", layer)

        props = {
            "value": Signal("2026-01-15"),
            "cls": "user-date-root",
            "cls_input": "user-date-input",
        }
        with _render(_element(date_input, props)) as result:
            html_text = result.to_html()
            assert html_text.index(framework) < html_text.index("user-date-root")
            node_class = _date_input(result.body_node).getAttribute("class") or ""
            assert node_class.index(input_framework) < node_class.index("user-date-input")

    @pytest.mark.parametrize("key", ["class_name", "class_input"])
    def test_legacy_class_props_rejected(self, key: str) -> None:
        from webcompy.ui.headless import DateInput

        factory = _element(DateInput, {"value": Signal("2026-01-15"), key: "legacy"})
        _render_raises(factory, TypeError, key)


@pytest.mark.spec("TEST-UIPARAM-005")
class TestDateRangeInput:
    """DateRangeInput ordering, calendar validation, gating, and errors."""

    def test_start_equal_end_is_valid_and_commits(self) -> None:
        from webcompy.ui import DateRangeInput

        signal: Signal[Any] = Signal(("2026-01-01", "2026-01-31"))
        props = {"value": signal, "min": "2026-01-01", "max": "2026-12-31"}
        with _render(_element(DateRangeInput, props)) as result:
            body = result.body_node
            inputs = _date_inputs(body)
            assert len(inputs) == 2
            assert _dom_value(inputs[0]) == "2026-01-01"
            assert _dom_value(inputs[1]) == "2026-01-31"
            assert inputs[0].getAttribute("min") == "2026-01-01"
            assert inputs[1].getAttribute("max") == "2026-12-31"
            _type_into(inputs[0], "2026-01-15")
            assert signal.value == ("2026-01-15", "2026-01-31")
            _type_into(inputs[1], "2026-01-15")
            assert signal.value == ("2026-01-15", "2026-01-15")
            assert inputs[0].getAttribute("data-state") == "valid"
            assert inputs[1].getAttribute("data-state") == "valid"

    def test_start_after_end_flags_invalid_without_committing(self) -> None:
        from webcompy.ui.headless import DateRangeInput

        signal: Signal[Any] = Signal(("2026-01-01", "2026-01-31"))
        with _render(_element(DateRangeInput, {"value": signal})) as result:
            start = _date_input(result.body_node, 0)
            _type_into(start, "2026-02-01")
            assert signal.value == ("2026-01-01", "2026-01-31")
            assert start.getAttribute("data-state") == "invalid"
            _type_into(start, "2026-01-20")
            assert signal.value == ("2026-01-20", "2026-01-31")
            assert start.getAttribute("data-state") == "valid"

    @pytest.mark.parametrize("index", [0, 1])
    def test_impossible_calendar_dates_rejected(self, index: int) -> None:
        from webcompy.ui import DateRangeInput

        signal: Signal[Any] = Signal(("2026-01-01", "2026-01-31"))
        with _render(_element(DateRangeInput, {"value": signal})) as result:
            node = _date_input(result.body_node, index)
            _type_into(node, "2026-02-30")
            assert signal.value == ("2026-01-01", "2026-01-31")
            assert node.getAttribute("data-state") == "invalid"

    @pytest.mark.parametrize(("index", "typed"), [(0, "2025-12-31"), (1, "2027-01-01")])
    def test_min_max_violation_flags_invalid_without_committing(self, index: int, typed: str) -> None:
        from webcompy.ui.headless import DateRangeInput

        signal: Signal[Any] = Signal(("2026-01-01", "2026-01-31"))
        props = {"value": signal, "min": "2026-01-01", "max": "2026-12-31"}
        with _render(_element(DateRangeInput, props)) as result:
            node = _date_input(result.body_node, index)
            _type_into(node, typed)
            assert signal.value == ("2026-01-01", "2026-01-31")
            assert node.getAttribute("data-state") == "invalid"

    def test_optional_empty_clear(self) -> None:
        from webcompy.ui import DateRangeInput

        signal: Signal[Any] = Signal(("2026-01-01", "2026-01-31"))
        with _render(_element(DateRangeInput, {"value": signal})) as result:
            body = result.body_node
            _type_into(_date_input(body, 0), "")
            assert signal.value == (None, "2026-01-31")
            _type_into(_date_input(body, 1), "")
            assert signal.value == (None, None)
            assert _date_input(body, 0).getAttribute("data-state") == "valid"

    def test_bad_input_empty_retains_invalid_draft_without_committing(self) -> None:
        from webcompy.ui.headless import DateRangeInput

        signal: Signal[Any] = Signal(("2026-01-01", "2026-01-31"))
        changes: list[Any] = []
        props: dict[str, Any] = {"value": signal, "on_change": changes.append}
        with _render(_element(DateRangeInput, props)) as result:
            body = result.body_node
            start = _date_input(body, 0)
            end = _date_input(body, 1)
            _type_empty_with_validity(start, True)
            assert signal.value == ("2026-01-01", "2026-01-31")
            assert changes == []
            assert start.getAttribute("data-state") == "invalid"
            _type_empty_with_validity(start, False)
            assert signal.value == (None, "2026-01-31")
            assert changes == [(None, "2026-01-31")]
            assert start.getAttribute("data-state") == "valid"
            _type_empty_with_validity(end, True)
            assert signal.value == (None, "2026-01-31")
            assert changes == [(None, "2026-01-31")]
            assert end.getAttribute("data-state") == "invalid"
            _type_empty_with_validity(end, False)
            assert signal.value == (None, None)
            assert changes == [(None, "2026-01-31"), (None, None)]

    def test_accessible_names_default_to_start_and_end_date(self) -> None:
        from webcompy.ui.headless import DateRangeInput

        signal: Signal[Any] = Signal(("2026-01-01", "2026-01-31"))
        with _render(_element(DateRangeInput, {"value": signal})) as result:
            body = result.body_node
            assert _date_input(body, 0).getAttribute("aria-label") == "Start date"
            assert _date_input(body, 1).getAttribute("aria-label") == "End date"

    def test_accessible_names_derived_from_aria_label(self) -> None:
        from webcompy.ui.headless import DateRangeInput

        signal: Signal[Any] = Signal(("2026-01-01", "2026-01-31"))
        props = {"value": signal, "aria_label": "Travel"}
        with _render(_element(DateRangeInput, props)) as result:
            body = result.body_node
            assert _date_input(body, 0).getAttribute("aria-label") == "Travel (start)"
            assert _date_input(body, 1).getAttribute("aria-label") == "Travel (end)"

    @pytest.mark.parametrize("layer", ["headless", "themed"])
    def test_formfield_touched_and_invalid_gating(self, layer: str) -> None:
        date_range = _layer_component("DateRangeInput", layer)
        form_field = _layer_form_field(layer)

        field = use_field(Signal(("2026-01-01", "2026-01-31")))
        control = _element(date_range, {"field": field})
        factory = _form_field_element(field, control, form_field)
        with _render(factory) as result:
            body = result.body_node
            start = _date_input(body, 0)
            assert start.getAttribute("data-state") == "valid"
            assert start.getAttribute("aria-invalid") is None
            assert start.getAttribute("aria-describedby") is None
            _type_into(start, "2026-02-01")
            assert field.value.value == ("2026-01-01", "2026-01-31")
            assert start.getAttribute("data-state") == "valid"
            assert start.getAttribute("aria-invalid") is None
            _dispatch(start, "blur")
            assert field.touched.value is True
            assert start.getAttribute("data-state") == "invalid"
            assert start.getAttribute("aria-invalid") == "true"
            assert start.getAttribute("aria-describedby") == _error_region_id(body)
            _type_into(start, "2026-01-10")
            assert field.value.value == ("2026-01-10", "2026-01-31")
            assert start.getAttribute("data-state") == "valid"
            assert start.getAttribute("aria-invalid") is None
            assert start.getAttribute("aria-describedby") is None

    def test_dual_field_and_value_raises(self) -> None:
        from webcompy.ui import DateRangeInput

        field = use_field(Signal(("2026-01-01", "2026-01-31")))
        factory = _element(
            DateRangeInput,
            {"field": field, "value": Signal(("2026-01-01", "2026-01-31"))},
        )
        _render_raises(factory, WebComPyException, "not both")

    @pytest.mark.parametrize(
        ("layer", "framework", "start_framework", "end_framework"),
        [
            (
                "headless",
                "webcompy-headless-date-range-input",
                "webcompy-headless-date-range-input-start",
                "webcompy-headless-date-range-input-end",
            ),
            (
                "themed",
                "webcompy-date-range-input",
                "webcompy-date-range-input-start",
                "webcompy-date-range-input-end",
            ),
        ],
    )
    def test_cls_hooks_append_after_defaults(
        self, layer: str, framework: str, start_framework: str, end_framework: str
    ) -> None:
        date_range = _layer_component("DateRangeInput", layer)

        props = {
            "value": Signal(("2026-01-01", "2026-01-31")),
            "cls": "user-range-root",
            "cls_start": "user-range-start",
            "cls_end": "user-range-end",
        }
        with _render(_element(date_range, props)) as result:
            html_text = result.to_html()
            assert html_text.index(framework) < html_text.index("user-range-root")
            body = result.body_node
            start_class = _date_input(body, 0).getAttribute("class") or ""
            assert start_class.index(start_framework) < start_class.index("user-range-start")
            end_class = _date_input(body, 1).getAttribute("class") or ""
            assert end_class.index(end_framework) < end_class.index("user-range-end")

    @pytest.mark.parametrize("key", ["class_name", "class_start", "class_end"])
    def test_legacy_class_props_rejected(self, key: str) -> None:
        from webcompy.ui.headless import DateRangeInput

        factory = _element(
            DateRangeInput,
            {"value": Signal(("2026-01-01", "2026-01-31")), key: "legacy"},
        )
        _render_raises(factory, TypeError, key)


@pytest.mark.spec("TEST-UIPARAM-006")
class TestColorInput:
    """ColorInput hex synchronization, normalization, gating, and errors."""

    def test_valid_hex_text_normalizes_and_syncs_both_inputs(self) -> None:
        from webcompy.ui import ColorInput

        signal: Signal[Any] = Signal("#112233")
        with _render(_element(ColorInput, {"value": signal})) as result:
            body = result.body_node
            color_node = _typed_input(body, "color")
            text_node = _typed_input(body, "text")
            assert _dom_value(color_node) == "#112233"
            assert _dom_value(text_node) == "#112233"
            _type_into(text_node, "#1A2B3C")
            assert signal.value == "#1a2b3c"
            assert _dom_value(text_node) == "#1a2b3c"
            assert _dom_value(color_node) == "#1a2b3c"
            assert text_node.getAttribute("data-state") == "valid"

    def test_color_picker_input_syncs_text_and_signal(self) -> None:
        from webcompy.ui.headless import ColorInput

        signal: Signal[Any] = Signal("#112233")
        with _render(_element(ColorInput, {"value": signal})) as result:
            body = result.body_node
            color_node = _typed_input(body, "color")
            text_node = _typed_input(body, "text")
            _type_into(color_node, "#00ff00")
            assert signal.value == "#00ff00"
            assert _dom_value(text_node) == "#00ff00"
            assert _dom_value(color_node) == "#00ff00"

    @pytest.mark.parametrize("bad", ["#fff", "#zzz", "#12345"])
    def test_invalid_hex_rejected_without_overwriting_signal(self, bad: str) -> None:
        from webcompy.ui import ColorInput

        signal: Signal[Any] = Signal("#112233")
        with _render(_element(ColorInput, {"value": signal})) as result:
            body = result.body_node
            color_node = _typed_input(body, "color")
            text_node = _typed_input(body, "text")
            _type_into(text_node, bad)
            assert signal.value == "#112233"
            assert _dom_value(color_node) == "#112233"
            assert _dom_value(text_node) == bad
            assert text_node.getAttribute("data-state") == "invalid"
            _type_into(text_node, "#445566")
            assert signal.value == "#445566"
            assert text_node.getAttribute("data-state") == "valid"

    @pytest.mark.parametrize("layer", ["headless", "themed"])
    def test_formfield_touched_and_invalid_gating(self, layer: str) -> None:
        color_input = _layer_component("ColorInput", layer)
        form_field = _layer_form_field(layer)

        field = use_field(Signal("#112233"))
        control = _element(color_input, {"field": field})
        factory = _form_field_element(field, control, form_field)
        with _render(factory) as result:
            body = result.body_node
            text_node = _typed_input(body, "text")
            color_node = _typed_input(body, "color")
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

    def test_color_picker_accessible_name_defaults(self) -> None:
        from webcompy.ui.headless import ColorInput

        signal: Signal[Any] = Signal("#112233")
        with _render(_element(ColorInput, {"value": signal})) as result:
            body = result.body_node
            assert _typed_input(body, "color").getAttribute("aria-label") == "Color picker"

    def test_color_picker_accessible_name_derived_from_aria_label(self) -> None:
        from webcompy.ui.headless import ColorInput

        signal: Signal[Any] = Signal("#112233")
        props = {"value": signal, "aria_label": "Theme"}
        with _render(_element(ColorInput, props)) as result:
            body = result.body_node
            assert _typed_input(body, "color").getAttribute("aria-label") == "Theme (color picker)"

    def test_dual_field_and_value_raises(self) -> None:
        from webcompy.ui import ColorInput

        field = use_field(Signal("#112233"))
        factory = _element(ColorInput, {"field": field, "value": Signal("#112233")})
        _render_raises(factory, WebComPyException, "not both")

    @pytest.mark.parametrize(
        ("layer", "framework", "color_framework", "text_framework"),
        [
            (
                "headless",
                "webcompy-headless-color-input",
                "webcompy-headless-color-input-color",
                "webcompy-headless-color-input-text",
            ),
            (
                "themed",
                "webcompy-color-input",
                "webcompy-color-input-color",
                "webcompy-color-input-text",
            ),
        ],
    )
    def test_cls_hooks_append_after_defaults(
        self, layer: str, framework: str, color_framework: str, text_framework: str
    ) -> None:
        color_input = _layer_component("ColorInput", layer)

        props = {
            "value": Signal("#112233"),
            "cls": "user-color-root",
            "cls_color": "user-color-picker",
            "cls_text": "user-color-text",
        }
        with _render(_element(color_input, props)) as result:
            html_text = result.to_html()
            assert html_text.index(framework) < html_text.index("user-color-root")
            body = result.body_node
            color_class = _typed_input(body, "color").getAttribute("class") or ""
            assert color_class.index(color_framework) < color_class.index("user-color-picker")
            text_class = _typed_input(body, "text").getAttribute("class") or ""
            assert text_class.index(text_framework) < text_class.index("user-color-text")

    @pytest.mark.parametrize("key", ["class_name", "class_color", "class_text"])
    def test_legacy_class_props_rejected(self, key: str) -> None:
        from webcompy.ui.headless import ColorInput

        factory = _element(ColorInput, {"value": Signal("#112233"), key: "legacy"})
        _render_raises(factory, TypeError, key)


def _controller_dirty(controller: Any) -> bool:
    dirty = controller.dirty
    if hasattr(dirty, "value"):
        return bool(dirty.value)
    return bool(dirty)


def _consumer_count(signal: Any) -> int:
    count = 0
    edge = signal.consumers
    while edge is not None:
        if edge.active:
            count += 1
        edge = edge.next_consumer
    return count


def _parameter_form_setup(component: Any) -> dict[str, Any]:
    from webcompy.ui import NumberInput

    def check(v: Any) -> str | None:
        return "too small" if isinstance(v, (int, float)) and v < 1 else None

    committed_field = use_field(Signal(5), validators=[check])
    committed_name: Signal[str] = Signal("alpha")
    calls: list[dict[str, Any]] = []
    captured: dict[str, Any] = {}

    def builder(controller: Any) -> Any:
        captured["controller"] = controller
        captured["drafts"] = controller.drafts
        return NumberInput(cast("Any", {"field": controller.drafts["count"]}))

    props: dict[str, Any] = {
        "fields": {"count": committed_field, "name": committed_name},
        "builder": builder,
        "on_apply": lambda values: calls.append(dict(values)),
    }
    return {
        "factory": _element(component, props),
        "committed_field": committed_field,
        "committed_name": committed_name,
        "calls": calls,
        "captured": captured,
    }


@pytest.mark.spec("TEST-UIPARAM-007")
class TestParameterForm:
    """ParameterForm staged drafts, dirty tracking, Apply gating, and Reset."""

    def test_builder_receives_staged_draft_clones(self) -> None:
        from webcompy.ui import ParameterForm

        setup = _parameter_form_setup(ParameterForm)
        with _render(setup["factory"]) as result:
            assert result.body_node is not None
            captured = setup["captured"]
            controller = captured["controller"]
            drafts = captured["drafts"]
            assert set(drafts.keys()) == {"count", "name"}
            assert drafts["count"] is not setup["committed_field"]
            assert drafts["name"] is not setup["committed_name"]
            assert drafts["count"].value.value == 5
            assert drafts["name"].value == "alpha"
            assert _controller_dirty(controller) is False
            assert _button_by_label(result.body_node, "Apply") is not None
            assert _button_by_label(result.body_node, "Reset") is not None

    def test_clean_apply_is_noop(self) -> None:
        from webcompy.ui import ParameterForm

        setup = _parameter_form_setup(ParameterForm)
        with _render(setup["factory"]) as result:
            controller = setup["captured"]["controller"]
            assert _controller_dirty(controller) is False
            _dispatch(_button_by_label(result.body_node, "Apply"), "click")
            assert setup["calls"] == []
            assert setup["committed_field"].value.value == 5
            assert setup["committed_name"].value == "alpha"

    def test_value_equal_invalid_draft_touches_all_without_on_apply(self) -> None:
        from webcompy.ui import ParameterForm

        setup = _parameter_form_setup(ParameterForm)
        with _render(setup["factory"]) as result:
            controller = setup["captured"]["controller"]
            draft_field = controller.drafts["count"]
            node = _typed_input(result.body_node, "number")
            _type_into(node, "-")
            assert draft_field.value.value == 5
            assert _controller_dirty(controller) is False
            assert "Invalid number" in draft_field.errors.value
            assert draft_field.touched.value is False
            _dispatch(_button_by_label(result.body_node, "Apply"), "click")
            assert setup["calls"] == []
            assert draft_field.touched.value is True
            assert setup["committed_field"].value.value == 5

    def test_committed_consumers_return_to_baseline_after_unmount(self) -> None:
        from webcompy.ui import ParameterForm

        setup = _parameter_form_setup(ParameterForm)
        committed_name = setup["committed_name"]
        committed_value = setup["committed_field"].value
        baseline_name = _consumer_count(committed_name)
        baseline_value = _consumer_count(committed_value)
        with _render(setup["factory"]) as result:
            assert result.body_node is not None
            assert _consumer_count(committed_name) > baseline_name
            assert _consumer_count(committed_value) > baseline_value
            result._instance._remove_element()
            assert _consumer_count(committed_name) == baseline_name
            assert _consumer_count(committed_value) == baseline_value

    def test_non_writable_committed_targets_raise(self) -> None:
        from webcompy.signal import Computed, readonly
        from webcompy.ui.headless import ParameterFormController

        with pytest.raises(WebComPyException, match="writable Signal"):
            ParameterFormController({"count": Computed(lambda: 5)})
        with pytest.raises(WebComPyException, match="writable Signal"):
            ParameterFormController({"name": readonly(Signal("alpha"))})
        with pytest.raises(WebComPyException, match="writable Signal"):
            ParameterFormController({"count": cast("Any", 5)})

    def test_invalid_untouched_apply_touches_all_and_blocks(self) -> None:
        from webcompy.ui import ParameterForm

        setup = _parameter_form_setup(ParameterForm)
        with _render(setup["factory"]) as result:
            controller = setup["captured"]["controller"]
            draft_field = controller.drafts["count"]
            draft_field.value.value = 0
            assert draft_field.touched.value is False
            assert _controller_dirty(controller) is True
            _dispatch(_button_by_label(result.body_node, "Apply"), "click")
            assert setup["calls"] == []
            assert draft_field.touched.value is True
            assert draft_field.value.value == 0
            assert setup["committed_field"].value.value == 5

    def test_reset_restores_committed_values_and_clears_dirty(self) -> None:
        from webcompy.ui import ParameterForm

        setup = _parameter_form_setup(ParameterForm)
        with _render(setup["factory"]) as result:
            controller = setup["captured"]["controller"]
            drafts = controller.drafts
            drafts["count"].value.value = 9
            drafts["name"].value = "beta"
            assert _controller_dirty(controller) is True
            _dispatch(_button_by_label(result.body_node, "Reset"), "click")
            assert setup["calls"] == []
            assert drafts["count"].value.value == 5
            assert drafts["name"].value == "alpha"
            assert _controller_dirty(controller) is False
            assert setup["committed_field"].value.value == 5
            assert setup["committed_name"].value == "alpha"

    def test_valid_dirty_apply_commits_and_invokes_on_apply_once(self) -> None:
        from webcompy.ui import ParameterForm

        setup = _parameter_form_setup(ParameterForm)
        with _render(setup["factory"]) as result:
            controller = setup["captured"]["controller"]
            drafts = controller.drafts
            drafts["count"].value.value = 9
            drafts["name"].value = "beta"
            assert _controller_dirty(controller) is True
            _dispatch(_button_by_label(result.body_node, "Apply"), "click")
            assert setup["calls"] == [{"count": 9, "name": "beta"}]
            assert setup["committed_field"].value.value == 9
            assert setup["committed_name"].value == "beta"
            assert _controller_dirty(controller) is False
            _dispatch(_button_by_label(result.body_node, "Apply"), "click")
            assert setup["calls"] == [{"count": 9, "name": "beta"}]

    @pytest.mark.parametrize(
        ("layer", "framework", "apply_framework"),
        [
            ("headless", "webcompy-headless-parameter-form", "webcompy-headless-parameter-form-apply"),
            ("themed", "webcompy-parameter-form", "webcompy-parameter-form-apply"),
        ],
    )
    def test_cls_hooks_append_after_defaults(self, layer: str, framework: str, apply_framework: str) -> None:
        parameter_form = _layer_component("ParameterForm", layer)

        setup = _parameter_form_setup(parameter_form)
        committed_field = setup["committed_field"]
        committed_name = setup["committed_name"]
        calls = setup["calls"]
        captured = setup["captured"]

        def builder(controller: Any) -> Any:
            from webcompy.ui import NumberInput

            captured["controller"] = controller
            captured["drafts"] = controller.drafts
            return NumberInput(cast("Any", {"field": controller.drafts["count"]}))

        props: dict[str, Any] = {
            "fields": {"count": committed_field, "name": committed_name},
            "builder": builder,
            "on_apply": lambda values: calls.append(dict(values)),
            "cls": "user-parameter-form-root",
            "cls_apply": "user-parameter-form-apply",
            "cls_reset": "user-parameter-form-reset",
            "cls_body": "user-parameter-form-body",
            "cls_actions": "user-parameter-form-actions",
        }
        with _render(_element(parameter_form, props)) as result:
            html_text = result.to_html()
            assert html_text.index(framework) < html_text.index("user-parameter-form-root")
            body = result.body_node
            apply_class = _button_by_label(body, "Apply").getAttribute("class") or ""
            assert apply_class.index(apply_framework) < apply_class.index("user-parameter-form-apply")

    @pytest.mark.parametrize("key", ["class_name", "class_apply"])
    def test_legacy_class_props_rejected(self, key: str) -> None:
        from webcompy.ui import ParameterForm

        setup = _parameter_form_setup(ParameterForm)
        props: dict[str, Any] = {
            "fields": {"count": setup["committed_field"]},
            "on_apply": lambda values: None,
            key: "legacy",
        }
        _render_raises(_element(ParameterForm, props), TypeError, key)

    def test_signal_write_exception_propagates_on_apply_and_reset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from webcompy.ui.headless import ParameterFormController

        committed: Signal[int] = Signal(1)
        controller = ParameterFormController({"count": committed})
        draft = cast("Signal[int]", controller.drafts["count"])
        draft.value = 2

        def _fail_apply(value: int, force: bool = False) -> None:
            raise RuntimeError("boom-apply")

        monkeypatch.setattr(committed, "set_value", _fail_apply)
        with pytest.raises(RuntimeError, match="boom-apply"):
            controller.apply()

        def _fail_reset(value: int, force: bool = False) -> None:
            raise RuntimeError("boom-reset")

        monkeypatch.setattr(draft, "set_value", _fail_reset)
        with pytest.raises(RuntimeError, match="boom-reset"):
            controller.reset()

        controller.dispose()


def _segmented_options() -> list[dict[str, Any]]:
    return [
        {"value": "a", "label": "A"},
        {"value": "b", "label": "B", "disabled": True},
        {"value": "c", "label": "C"},
    ]


def _minimal_props(name: str) -> dict[str, Any]:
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


_ALL_CONTROL_KEBAB: dict[str, str] = {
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


@pytest.mark.spec("TEST-UIPARAM-010")
class TestParameterControlsValidationAndParity:
    """API validation and three-namespace parity for all ten controls."""

    def test_three_namespace_parity_and_custom_element_names(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        for name, kebab_name in _ALL_CONTROL_KEBAB.items():
            assert getattr(ui_ns, name) is getattr(components_ns, name), name
            assert getattr(ui_ns, name) is not getattr(headless_ns, name), name
            assert name in ui_ns.__all__, name
            assert name in components_ns.__all__, name
            assert name in headless_ns.__all__, name
            assert f"{name}Props" in ui_ns.__all__, name
            assert f"{name}Props" in components_ns.__all__, name
            assert f"{name}Props" in headless_ns.__all__, name
            assert getattr(headless_ns, name).custom_element_name == f"headless-{kebab_name}", name
            assert getattr(components_ns, name).custom_element_name == f"webcompy-{kebab_name}", name

        assert "ParameterFormController" in ui_ns.__all__
        assert "ParameterFormController" in components_ns.__all__
        assert "ParameterFormController" in headless_ns.__all__
        assert ui_ns.ParameterFormController is components_ns.ParameterFormController
        assert ui_ns.ParameterFormController is headless_ns.ParameterFormController

    def test_legacy_class_props_rejected_on_all_ten_controls(self) -> None:
        import webcompy.ui as ui_ns

        for name in _ALL_CONTROL_KEBAB:
            component = getattr(ui_ns, name)
            for key in ("class_name", "class_legacy"):
                props = _minimal_props(name)
                props[key] = "legacy"
                _render_raises(_element(component, props), TypeError, key)


@pytest.mark.spec("TEST-UIPARAM-011")
class TestParameterFormControllerRegistration:
    """External ParameterFormController registration, dirty, and injection."""

    def test_controller_defaults_accept_none_and_register_bumps_dirty(self) -> None:
        from webcompy.ui.headless import ParameterFormController

        controller = ParameterFormController(fields=None, on_apply=None)
        assert controller.drafts == {}
        assert controller.dirty.value is False
        assert ParameterFormController().dirty.value is False

        committed: Signal[int] = Signal(5)
        draft: Signal[int] = Signal(9)
        controller.register("count", committed, draft)
        assert controller.drafts["count"] is draft
        assert controller.dirty.value is True
        draft.value = 5
        assert controller.dirty.value is False
        draft.value = 7
        assert controller.dirty.value is True
        controller.dispose()

    def test_register_rejects_duplicate_key(self) -> None:
        from webcompy.ui.headless import ParameterFormController

        controller = ParameterFormController()
        controller.register("count", Signal(5), Signal(5))
        with pytest.raises(WebComPyException):
            controller.register("count", Signal(6), Signal(6))
        controller.dispose()

    def test_register_rejects_mismatched_field_and_signal_kinds(self) -> None:
        from webcompy.forms import Field
        from webcompy.ui.headless import ParameterFormController

        field_committed = use_field(Signal(5))
        signal_draft: Signal[int] = Signal(5)
        controller = ParameterFormController()
        with pytest.raises(WebComPyException):
            controller.register("count", field_committed, signal_draft)
        controller.dispose()

        controller = ParameterFormController()
        field_draft = use_field(Signal(5))
        with pytest.raises(WebComPyException):
            controller.register("count", Signal(5), field_draft)
        controller.dispose()
        assert isinstance(field_committed, Field)

    def test_register_rejects_non_writable_targets_including_field_value(self) -> None:
        from webcompy.forms import Field
        from webcompy.signal import Computed, readonly
        from webcompy.ui.headless import ParameterFormController

        bad_pairs: list[tuple[Any, Any]] = [
            (Computed(lambda: 5), Signal(5)),
            (Signal(5), Computed(lambda: 5)),
            (readonly(Signal(5)), Signal(5)),
            (Field(cast("Any", Computed(lambda: 5))), use_field(Signal(5))),
            (use_field(Signal(5)), Field(cast("Any", Computed(lambda: 5)))),
            (cast("Any", 5), Signal(5)),
        ]
        for committed, draft in bad_pairs:
            controller = ParameterFormController()
            with pytest.raises(WebComPyException):
                controller.register("count", committed, draft)
            controller.dispose()

    def test_controller_dispose_is_idempotent_after_register(self) -> None:
        from webcompy.ui.headless import ParameterFormController

        controller = ParameterFormController(fields=None, on_apply=None)
        controller.register("count", Signal(5), Signal(5))
        controller.dispose()
        controller.dispose()

    @pytest.mark.parametrize("layer", ["headless", "themed"])
    def test_external_controller_accepted_with_none_fields_and_on_apply(self, layer: str) -> None:
        from webcompy.ui.headless import ParameterFormController

        parameter_form = _layer_component("ParameterForm", layer)
        controller = ParameterFormController(fields=None, on_apply=None)
        committed: Signal[int] = Signal(5)
        draft: Signal[int] = Signal(5)
        controller.register("count", committed, draft)
        captured: dict[str, Any] = {}

        def builder(received: Any) -> Any:
            captured["controller"] = received
            return None

        props: dict[str, Any] = {
            "controller": controller,
            "fields": None,
            "on_apply": None,
            "builder": builder,
        }
        with _render(_element(parameter_form, props)) as result:
            assert captured["controller"] is controller
            assert _button_by_label(result.body_node, "Apply") is not None
            assert _button_by_label(result.body_node, "Reset") is not None
            assert controller.dirty.value is False
            draft.value = 8
            assert controller.dirty.value is True
            _dispatch(_button_by_label(result.body_node, "Apply"), "click")
            assert committed.value == 8
        controller.dispose()
        controller.dispose()

    @pytest.mark.parametrize("layer", ["headless", "themed"])
    @pytest.mark.parametrize("conflict", ["empty-fields", "on-apply"])
    def test_external_controller_conflicts_raise(self, layer: str, conflict: str) -> None:
        from webcompy.ui.headless import ParameterFormController

        parameter_form = _layer_component("ParameterForm", layer)
        controller = ParameterFormController()
        props: dict[str, Any] = {"controller": controller, "fields": None, "on_apply": None}
        if conflict == "empty-fields":
            props["fields"] = {}
        else:
            props["on_apply"] = lambda values: None
        with pytest.raises(WebComPyException), _render(_element(parameter_form, props)):
            pass
        controller.dispose()
