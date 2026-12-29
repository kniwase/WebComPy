"""Unit tests for Slider, SelectSlider, NumberInput, and SegmentedControl."""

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


def _find_tag(node: Any, tag: str) -> Any:
    for found in _find_all(node, lambda n: getattr(n, "nodeName", "").upper() == tag):
        return found
    return None


def _by_class_token(body: Any, token: str) -> list[Any]:
    return _find_all(body, lambda n: token in (n.getAttribute("class") or "").split())


def _dispatch(node: Any, event_type: str, key: str | None = None) -> None:
    event = VirtualDOMEvent(event_type, bubbles=True, cancelable=True)
    if key is not None:
        cast("Any", event).key = key
    node.dispatchEvent(event)


def _set_and_dispatch(node: Any, value: Any, event_type: str = "input") -> None:
    node.value = value
    _dispatch(node, event_type)


def _range_input(body: Any) -> Any:
    for node in _find_all(body, lambda n: n.nodeName == "INPUT" and n.getAttribute("type") == "range"):
        return node
    raise AssertionError("expected a range input")


def _number_input(body: Any) -> Any:
    for node in _find_all(body, lambda n: n.nodeName == "INPUT" and n.getAttribute("type") == "number"):
        return node
    raise AssertionError("expected a number input")


def _is_disabled(node: Any) -> bool:
    return node.getAttribute("disabled") is not None or bool(getattr(node, "disabled", False))


def _page(factory: Any) -> Any:
    @define_component(custom_element_name=_next_page_name("test-param-page"))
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


@pytest.mark.spec("TEST-UIPARAM-001")
class TestSlider:
    """Slider binding, marks, readout, gating, and validation."""

    def test_zero_int_and_zero_float_preserved_with_bounds(self) -> None:
        from webcompy.ui.headless import Slider

        int_signal: Signal[int] = Signal(0)
        with _render(_element(Slider, {"value": int_signal, "min": 0, "max": 10, "step": 2})) as result:
            node = _range_input(result.body_node)
            assert node.getAttribute("value") == "0"
            assert node.getAttribute("min") == "0"
            assert node.getAttribute("max") == "10"
            assert node.getAttribute("step") == "2"

        float_signal: Signal[float] = Signal(0.0)
        with _render(_element(Slider, {"value": float_signal, "min": 0, "max": 1, "step": 0.1})) as result:
            node = _range_input(result.body_node)
            assert node.getAttribute("value") == "0.0"
            assert node.getAttribute("step") == "0.1"

    def test_moving_updates_signal_and_formatted_readout(self) -> None:
        from webcompy.ui import Slider

        signal: Signal[float] = Signal(0.0)
        props = {
            "value": signal,
            "min": 0,
            "max": 1,
            "step": 0.1,
            "format_value": lambda v: f"{float(v):.1f}",
        }
        with _render(_element(Slider, props)) as result:
            body = result.body_node
            readout = _by_class_token(body, "webcompy-slider-readout")
            assert readout and readout[0].textContent.strip() == "0.0"
            _set_and_dispatch(_range_input(body), "0.8")
            assert signal.value == 0.8
            assert readout[0].textContent.strip() == "0.8"

    def test_on_change_not_called_for_invalid_input(self) -> None:
        from webcompy.ui.headless import Slider

        signal: Signal[int] = Signal(5)
        changes: list[Any] = []
        props = {"value": signal, "min": 0, "max": 10, "step": 1, "on_change": changes.append}
        with _render(_element(Slider, props)) as result:
            node = _range_input(result.body_node)
            for text in ("", "NaN", "-"):
                _set_and_dispatch(node, text)
                assert changes == []
                assert signal.value == 5
            node.value = "7"
            node.validity = SimpleNamespace(badInput=True)
            _dispatch(node, "input")
            assert changes == []
            assert signal.value == 5
            node.validity = SimpleNamespace(badInput=False)
            _set_and_dispatch(node, "7")
            assert changes == [7]
            assert signal.value == 7

    def test_field_on_change_not_called_for_invalid_input(self) -> None:
        from webcompy.ui.headless import Slider

        field = use_field(Signal(5))
        changes: list[Any] = []
        props = {"field": field, "min": 0, "max": 10, "step": 1, "on_change": changes.append}
        with _render(_element(Slider, props)) as result:
            node = _range_input(result.body_node)
            for text in ("", "NaN", "-"):
                _set_and_dispatch(node, text)
                assert changes == []
                assert field.value.value == 5
            node.value = "7"
            node.validity = SimpleNamespace(badInput=True)
            _dispatch(node, "input")
            assert changes == []
            assert field.value.value == 5
            node.validity = SimpleNamespace(badInput=False)
            _set_and_dispatch(node, "7")
            assert changes == [7]
            assert field.value.value == 7

    def test_field_binding_write_back_and_blur_touched(self) -> None:
        from webcompy.ui.headless import Slider

        def check(v: Any) -> str | None:
            return "too low" if isinstance(v, (int, float)) and v < 0.5 else None

        field = use_field(Signal(0.0), validators=[check])
        factory = _element(Slider, {"field": field, "min": 0, "max": 1, "step": 0.1})
        with _render(factory) as result:
            node = _range_input(result.body_node)
            _set_and_dispatch(node, "0.8")
            assert field.value.value == 0.8
            assert field.dirty.value is True
            assert field.touched.value is False
            _dispatch(node, "blur")
            assert field.touched.value is True

    def test_marks_render_in_order_with_values(self) -> None:
        from webcompy.ui.headless import Slider

        signal: Signal[int] = Signal(0)
        props = {"value": signal, "min": 0, "max": 10, "step": 1, "marks": {0: "Low", 5: "Mid", 10: "High"}}
        with _render(_element(Slider, props)) as result:
            marks = _by_class_token(result.body_node, "webcompy-headless-slider-mark")
            assert [m.textContent.strip() for m in marks] == ["Low", "Mid", "High"]
            assert [m.getAttribute("data-value") for m in marks] == ["0", "5", "10"]

    def test_no_marks_when_omitted(self) -> None:
        from webcompy.ui.headless import Slider

        with _render(_element(Slider, {"value": Signal(0), "min": 0, "max": 10})) as result:
            assert _by_class_token(result.body_node, "webcompy-headless-slider-mark") == []

    @pytest.mark.parametrize("layer", ["headless", "themed"])
    def test_formfield_touched_and_invalid_gating_and_move(self, layer: str) -> None:
        if layer == "headless":
            from webcompy.ui.headless import FormField, Slider
        else:
            from webcompy.ui.components import FormField, Slider  # type: ignore[assignment]

        def check(v: Any) -> str | None:
            return "too low" if isinstance(v, (int, float)) and v < 0.5 else None

        field = use_field(Signal(0.0), validators=[check])
        control = _element(Slider, {"field": field, "min": 0, "max": 1, "step": 0.1})
        factory = _form_field_element(field, control, FormField)
        with _render(factory) as result:
            body = result.body_node
            node = _range_input(body)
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

    @pytest.mark.parametrize(("minimum", "maximum"), [(10, 10), (11, 10)])
    def test_min_not_below_max_raises_value_error(self, minimum: Any, maximum: Any) -> None:
        from webcompy.ui import Slider

        factory = _element(Slider, {"value": Signal(0), "min": minimum, "max": maximum})
        _render_raises(factory, ValueError, r"min.*max|max.*min")

    @pytest.mark.parametrize("step", [0, -1])
    def test_non_positive_step_raises_value_error(self, step: Any) -> None:
        from webcompy.ui.headless import Slider

        factory = _element(Slider, {"value": Signal(0), "min": 0, "max": 10, "step": step})
        _render_raises(factory, ValueError, "step")

    @pytest.mark.parametrize(
        "overrides",
        [
            {"min": float("nan")},
            {"max": float("inf")},
            {"step": float("-inf")},
            {"step": "NaN"},
        ],
    )
    def test_non_finite_bounds_raise_value_error(self, overrides: dict[str, Any]) -> None:
        from webcompy.ui.headless import Slider

        props: dict[str, Any] = {"value": Signal(0), "min": 0, "max": 10, "step": 1}
        props.update(overrides)
        factory = _element(Slider, props)
        _render_raises(factory, ValueError, "must be a number")

    def test_dual_field_and_value_raises(self) -> None:
        from webcompy.ui import Slider

        field = use_field(Signal(0))
        factory = _element(Slider, {"field": field, "value": Signal(0), "min": 0, "max": 10})
        _render_raises(factory, WebComPyException, "not both")

    @pytest.mark.parametrize(
        ("layer", "framework", "input_framework", "readout_framework"),
        [
            (
                "headless",
                "webcompy-headless-slider",
                "webcompy-headless-slider-input",
                "webcompy-headless-slider-readout",
            ),
            ("themed", "webcompy-slider", "webcompy-slider-input", "webcompy-slider-readout"),
        ],
    )
    def test_cls_hooks_append_after_defaults(
        self, layer: str, framework: str, input_framework: str, readout_framework: str
    ) -> None:
        if layer == "headless":
            from webcompy.ui.headless import Slider
        else:
            from webcompy.ui.components import Slider  # type: ignore[assignment]

        props = {
            "value": Signal(0),
            "min": 0,
            "max": 10,
            "cls": "user-slider-root",
            "cls_input": "user-slider-input",
            "cls_readout": "user-slider-readout",
            "cls_marks": "user-slider-marks",
            "cls_mark": "user-slider-mark",
            "marks": {0: "Low", 10: "High"},
            "format_value": lambda v: str(v),
        }
        with _render(_element(Slider, props)) as result:
            html_text = result.to_html()
            assert html_text.index(framework) < html_text.index("user-slider-root")
            node = _range_input(result.body_node)
            node_class = node.getAttribute("class") or ""
            assert node_class.index(input_framework) < node_class.index("user-slider-input")
            readout = _by_class_token(result.body_node, "user-slider-readout")
            assert readout
            readout_class = readout[0].getAttribute("class") or ""
            assert readout_class.index(readout_framework) < readout_class.index("user-slider-readout")

    @pytest.mark.parametrize("key", ["class_name", "class_input", "class_readout"])
    def test_legacy_class_props_rejected(self, key: str) -> None:
        from webcompy.ui.headless import Slider

        factory = _element(Slider, {"value": Signal(0), "min": 0, "max": 10, key: "legacy"})
        _render_raises(factory, TypeError, key)


@pytest.mark.spec("TEST-UIPARAM-002")
class TestSelectSlider:
    """SelectSlider discrete mapping, fallback, and validation."""

    OPTIONS = ("low", "medium", "high")

    def test_index_mapping_updates_value_and_aria_valuetext(self) -> None:
        from webcompy.ui import SelectSlider

        signal: Signal[str] = Signal("low")
        factory = _element(SelectSlider, {"value": signal, "options": self.OPTIONS})
        with _render(factory) as result:
            node = _range_input(result.body_node)
            assert node.getAttribute("aria-valuetext") == "low"
            assert node.getAttribute("aria-valuenow") == "0"
            _set_and_dispatch(node, "2")
            assert signal.value == "high"
            assert node.getAttribute("aria-valuetext") == "high"
            assert node.getAttribute("aria-valuenow") == "2"

    def test_field_binding_write_back(self) -> None:
        from webcompy.ui.headless import SelectSlider

        field = use_field(Signal("low"))
        factory = _element(SelectSlider, {"field": field, "options": self.OPTIONS})
        with _render(factory) as result:
            node = _range_input(result.body_node)
            _set_and_dispatch(node, "1")
            assert field.value.value == "medium"
            assert node.getAttribute("aria-valuetext") == "medium"

    def test_single_option_stays_at_index_zero(self) -> None:
        from webcompy.ui.headless import SelectSlider

        signal: Signal[str] = Signal("only")
        factory = _element(SelectSlider, {"value": signal, "options": ["only"]})
        with _render(factory) as result:
            node = _range_input(result.body_node)
            assert node.getAttribute("aria-valuetext") == "only"
            assert node.getAttribute("aria-valuenow") == "0"
            _set_and_dispatch(node, "1")
            assert signal.value == "only"
            assert node.getAttribute("aria-valuetext") == "only"
            assert node.getAttribute("aria-valuenow") == "0"

    def test_duplicate_labels_resolved_by_index(self) -> None:
        from webcompy.ui import SelectSlider

        signal: Signal[str] = Signal("same")
        factory = _element(SelectSlider, {"value": signal, "options": ["same", "same", "other"]})
        with _render(factory) as result:
            node = _range_input(result.body_node)
            assert node.getAttribute("aria-valuenow") == "0"
            _set_and_dispatch(node, "1")
            assert signal.value == "same"
            assert node.getAttribute("aria-valuenow") == "1"
            assert node.getAttribute("aria-valuetext") == "same"

    def test_missing_initial_falls_back_to_index_zero(self) -> None:
        from webcompy.ui.headless import SelectSlider

        signal: Signal[str] = Signal("missing")
        factory = _element(SelectSlider, {"value": signal, "options": self.OPTIONS})
        with _render(factory) as result:
            node = _range_input(result.body_node)
            assert node.getAttribute("aria-valuenow") == "0"
            assert node.getAttribute("aria-valuetext") == "low"
            assert signal.value == "low"

    def test_empty_options_raises_value_error(self) -> None:
        from webcompy.ui import SelectSlider

        factory = _element(SelectSlider, {"value": Signal("low"), "options": []})
        _render_raises(factory, ValueError, "options")

    def test_dual_field_and_value_raises(self) -> None:
        from webcompy.ui.headless import SelectSlider

        field = use_field(Signal("low"))
        factory = _element(SelectSlider, {"field": field, "value": Signal("low"), "options": self.OPTIONS})
        _render_raises(factory, WebComPyException, "not both")

    @pytest.mark.parametrize(
        ("layer", "framework", "input_framework"),
        [
            ("headless", "webcompy-headless-select-slider", "webcompy-headless-select-slider-input"),
            ("themed", "webcompy-select-slider", "webcompy-select-slider-input"),
        ],
    )
    def test_cls_hooks_append_after_defaults(self, layer: str, framework: str, input_framework: str) -> None:
        if layer == "headless":
            from webcompy.ui.headless import SelectSlider
        else:
            from webcompy.ui.components import SelectSlider  # type: ignore[assignment]

        props = {
            "value": Signal("low"),
            "options": self.OPTIONS,
            "cls": "user-select-slider-root",
            "cls_input": "user-select-slider-input",
        }
        with _render(_element(SelectSlider, props)) as result:
            html_text = result.to_html()
            assert html_text.index(framework) < html_text.index("user-select-slider-root")
            node_class = _range_input(result.body_node).getAttribute("class") or ""
            assert node_class.index(input_framework) < node_class.index("user-select-slider-input")

    @pytest.mark.parametrize("key", ["class_name", "class_input"])
    def test_legacy_class_props_rejected(self, key: str) -> None:
        from webcompy.ui import SelectSlider

        factory = _element(SelectSlider, {"value": Signal("low"), "options": self.OPTIONS, key: "legacy"})
        _render_raises(factory, TypeError, key)


def _stepper(body: Any, direction: str) -> Any:
    want = "increase" if direction == "up" else "decrease"
    symbol = "+" if direction == "up" else "-"
    buttons = _find_all(body, lambda n: n.nodeName == "BUTTON")
    for node in buttons:
        label = (node.getAttribute("aria-label") or "").lower()
        text = (node.textContent or "").strip().lower()
        if want in label or want in text:
            return node
    for node in buttons:
        if (node.textContent or "").strip() == symbol:
            return node
    raise AssertionError(f"expected a {direction} stepper button")


@pytest.mark.spec("TEST-UIPARAM-003")
class TestNumberInput:
    """NumberInput Decimal stepping, clamping, Option-C text, and validation."""

    def test_decimal_stepping_is_exact(self) -> None:
        from webcompy.ui import NumberInput

        signal: Signal[float] = Signal(0.1)
        props = {"value": signal, "min": 0, "max": 1, "step": 0.2}
        with _render(_element(NumberInput, props)) as result:
            body = result.body_node
            node = _number_input(body)
            assert node.getAttribute("value") == "0.1"
            assert node.getAttribute("min") == "0"
            assert node.getAttribute("max") == "1"
            assert node.getAttribute("step") == "0.2"
            _dispatch(_stepper(body, "up"), "click")
            assert signal.value == 0.3
            _dispatch(_stepper(body, "down"), "click")
            assert signal.value == 0.1

    def test_int_signal_stepping_stays_int(self) -> None:
        from webcompy.ui.headless import NumberInput

        signal: Signal[int] = Signal(1)
        factory = _element(NumberInput, {"value": signal, "min": 0, "max": 10, "step": 2})
        with _render(factory) as result:
            _dispatch(_stepper(result.body_node, "up"), "click")
            assert signal.value == 3
            assert isinstance(signal.value, int)

    def test_typed_valid_value_coerces_to_float_signal(self) -> None:
        from webcompy.ui.headless import NumberInput

        signal: Signal[float] = Signal(0.0)
        factory = _element(NumberInput, {"value": signal, "min": 0, "max": 100, "step": 1})
        with _render(factory) as result:
            node = _number_input(result.body_node)
            _set_and_dispatch(node, "42")
            assert signal.value == 42.0
            assert isinstance(signal.value, float)

    def test_unbounded_min_none_max_none(self) -> None:
        from webcompy.ui import NumberInput

        signal: Signal[int] = Signal(0)
        props = {"value": signal, "min": None, "max": None, "step": 1}
        with _render(_element(NumberInput, props)) as result:
            body = result.body_node
            node = _number_input(body)
            assert node.getAttribute("min") is None
            assert node.getAttribute("max") is None
            assert not _is_disabled(_stepper(body, "down"))
            assert not _is_disabled(_stepper(body, "up"))
            for _ in range(3):
                _dispatch(_stepper(body, "down"), "click")
            assert signal.value == -3
            for _ in range(6):
                _dispatch(_stepper(body, "up"), "click")
            assert signal.value == 3

    def test_steppers_disabled_at_bounds(self) -> None:
        from webcompy.ui.headless import NumberInput

        signal: Signal[int] = Signal(0)
        factory = _element(NumberInput, {"value": signal, "min": 0, "max": 2, "step": 1})
        with _render(factory) as result:
            body = result.body_node
            assert _is_disabled(_stepper(body, "down"))
            assert not _is_disabled(_stepper(body, "up"))
            _dispatch(_stepper(body, "up"), "click")
            _dispatch(_stepper(body, "up"), "click")
            assert signal.value == 2
            assert not _is_disabled(_stepper(body, "down"))
            assert _is_disabled(_stepper(body, "up"))

    @pytest.mark.parametrize(("typed", "expected"), [("99", 10), ("-5", 0)])
    def test_blur_clamps_finite_out_of_range(self, typed: str, expected: int) -> None:
        from webcompy.ui import NumberInput

        signal: Signal[int] = Signal(5)
        factory = _element(NumberInput, {"value": signal, "min": 0, "max": 10, "step": 1})
        with _render(factory) as result:
            node = _number_input(result.body_node)
            _set_and_dispatch(node, typed)
            _dispatch(node, "blur")
            assert signal.value == expected
            assert node.value == str(expected)

    @pytest.mark.parametrize("text", ["NaN", "Inf", "-inf", "-"])
    def test_invalid_intermediate_text_preserves_signal_and_dom_text(self, text: str) -> None:
        from webcompy.ui.headless import NumberInput

        signal: Signal[int] = Signal(5)
        factory = _element(NumberInput, {"value": signal, "min": 0, "max": 10, "step": 1})
        with _render(factory) as result:
            node = _number_input(result.body_node)
            _set_and_dispatch(node, text)
            assert signal.value == 5
            assert node.value == text
            _dispatch(node, "blur")
            assert signal.value == 5

    def test_raw_on_change_not_called_for_invalid_input(self) -> None:
        from webcompy.ui.headless import NumberInput

        signal: Signal[int] = Signal(5)
        changes: list[Any] = []
        props = {"value": signal, "min": 0, "max": 10, "step": 1, "on_change": changes.append}
        with _render(_element(NumberInput, props)) as result:
            node = _number_input(result.body_node)
            for text in ("", "-", "NaN"):
                _set_and_dispatch(node, text)
                assert changes == []
                assert signal.value == 5
            node.value = "7"
            node.validity = SimpleNamespace(badInput=True)
            _dispatch(node, "input")
            assert changes == []
            assert signal.value == 5
            node.validity = SimpleNamespace(badInput=False)
            _set_and_dispatch(node, "7")
            assert changes == [7]
            assert signal.value == 7

    def test_field_on_change_not_called_for_invalid_input(self) -> None:
        from webcompy.ui.headless import NumberInput

        field = use_field(Signal(5))
        changes: list[Any] = []
        props = {"field": field, "min": 0, "max": 10, "step": 1, "on_change": changes.append}
        with _render(_element(NumberInput, props)) as result:
            node = _number_input(result.body_node)
            for text in ("", "-", "NaN"):
                _set_and_dispatch(node, text)
                assert changes == []
                assert field.value.value == 5
            node.value = "7"
            node.validity = SimpleNamespace(badInput=True)
            _dispatch(node, "input")
            assert changes == []
            assert field.value.value == 5
            node.validity = SimpleNamespace(badInput=False)
            _set_and_dispatch(node, "7")
            assert changes == [7]
            assert field.value.value == 7

    def test_on_change_called_for_stepping_and_blur_clamping(self) -> None:
        from webcompy.ui.headless import NumberInput

        signal: Signal[int] = Signal(5)
        changes: list[Any] = []
        props = {"value": signal, "min": 0, "max": 10, "step": 1, "on_change": changes.append}
        with _render(_element(NumberInput, props)) as result:
            body = result.body_node
            _dispatch(_stepper(body, "up"), "click")
            assert changes == [6]
            _dispatch(_stepper(body, "down"), "click")
            assert changes == [6, 5]
            node = _number_input(body)
            _set_and_dispatch(node, "99")
            assert changes == [6, 5, 99]
            _dispatch(node, "blur")
            assert signal.value == 10
            assert changes == [6, 5, 99, 10]

    def test_formfield_touched_and_invalid_gating(self) -> None:
        from webcompy.ui.headless import FormField, NumberInput

        def check(v: Any) -> str | None:
            return "too small" if isinstance(v, (int, float)) and v < 1 else None

        field = use_field(Signal(0), validators=[check])
        control = _element(NumberInput, {"field": field, "min": 0, "max": 10, "step": 1})
        factory = _form_field_element(field, control, FormField)
        with _render(factory) as result:
            body = result.body_node
            node = _number_input(body)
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

    def test_int_signal_fractional_step_raises_value_error(self) -> None:
        from webcompy.ui import NumberInput

        factory = _element(NumberInput, {"value": Signal(0), "min": 0, "max": 10, "step": 0.5})
        _render_raises(factory, ValueError, "step")

    @pytest.mark.parametrize("step", [0, -0.5])
    def test_non_positive_step_raises_value_error(self, step: Any) -> None:
        from webcompy.ui.headless import NumberInput

        factory = _element(NumberInput, {"value": Signal(0.0), "min": 0, "max": 10, "step": step})
        _render_raises(factory, ValueError, "step")

    def test_min_greater_than_max_raises_value_error(self) -> None:
        from webcompy.ui import NumberInput

        factory = _element(NumberInput, {"value": Signal(5), "min": 10, "max": 0, "step": 1})
        _render_raises(factory, ValueError, r"min.*max|max.*min")

    @pytest.mark.parametrize(
        "overrides",
        [
            {"min": float("nan")},
            {"max": float("inf")},
            {"step": float("-inf")},
            {"step": "Infinity"},
        ],
    )
    def test_non_finite_bounds_raise_value_error(self, overrides: dict[str, Any]) -> None:
        from webcompy.ui.headless import NumberInput

        props: dict[str, Any] = {"value": Signal(5), "min": 0, "max": 10, "step": 1}
        props.update(overrides)
        factory = _element(NumberInput, props)
        _render_raises(factory, ValueError, "must be a number")

    def test_dual_field_and_value_raises(self) -> None:
        from webcompy.ui.headless import NumberInput

        field = use_field(Signal(0))
        factory = _element(NumberInput, {"field": field, "value": Signal(0), "min": 0, "max": 10})
        _render_raises(factory, WebComPyException, "not both")

    @pytest.mark.parametrize(
        ("layer", "framework", "input_framework", "up_framework", "down_framework"),
        [
            (
                "headless",
                "webcompy-headless-number-input",
                "webcompy-headless-number-input-input",
                "webcompy-headless-number-input-step-up",
                "webcompy-headless-number-input-step-down",
            ),
            (
                "themed",
                "webcompy-number-input",
                "webcompy-number-input-input",
                "webcompy-number-input-step-up",
                "webcompy-number-input-step-down",
            ),
        ],
    )
    def test_cls_hooks_append_after_defaults(
        self, layer: str, framework: str, input_framework: str, up_framework: str, down_framework: str
    ) -> None:
        if layer == "headless":
            from webcompy.ui.headless import NumberInput
        else:
            from webcompy.ui.components import NumberInput  # type: ignore[assignment]

        props = {
            "value": Signal(5),
            "min": 0,
            "max": 10,
            "step": 1,
            "cls": "user-number-root",
            "cls_input": "user-number-input",
            "cls_step_up": "user-number-up",
            "cls_step_down": "user-number-down",
        }
        with _render(_element(NumberInput, props)) as result:
            html_text = result.to_html()
            assert html_text.index(framework) < html_text.index("user-number-root")
            body = result.body_node
            node_class = _number_input(body).getAttribute("class") or ""
            assert node_class.index(input_framework) < node_class.index("user-number-input")
            up_class = _stepper(body, "up").getAttribute("class") or ""
            assert up_class.index(up_framework) < up_class.index("user-number-up")
            down_class = _stepper(body, "down").getAttribute("class") or ""
            assert down_class.index(down_framework) < down_class.index("user-number-down")

    @pytest.mark.parametrize("key", ["class_name", "class_input", "class_step_up"])
    def test_legacy_class_props_rejected(self, key: str) -> None:
        from webcompy.ui import NumberInput

        factory = _element(NumberInput, {"value": Signal(0), "min": 0, "max": 10, key: "legacy"})
        _render_raises(factory, TypeError, key)


def _segmented_options() -> list[dict[str, Any]]:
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
    target_body = radios[checked[0]] if checked else radios[0]
    _dispatch(target_body, "keydown", key=key)


@pytest.mark.spec("TEST-UIPARAM-004")
class TestSegmentedControl:
    """SegmentedControl radiogroup semantics and keyboard navigation."""

    def test_radiogroup_structure_and_checked_state(self) -> None:
        from webcompy.ui import SegmentedControl

        signal: Signal[str] = Signal("a")
        factory = _element(SegmentedControl, {"value": signal, "options": _segmented_options()})
        with _render(factory) as result:
            body = result.body_node
            groups = _find_all(body, lambda n: n.getAttribute("role") == "radiogroup")
            assert len(groups) == 1
            radios = _radios(body)
            assert len(radios) == 4
            assert [r.textContent.strip() for r in radios] == ["A", "B", "C", "D"]
            assert _checked_indices(body) == [0]
            assert radios[0].getAttribute("aria-checked") == "true"
            assert radios[1].getAttribute("aria-checked") == "false"
            assert _is_disabled(radios[1]) or radios[1].getAttribute("aria-disabled") == "true"
            assert _is_disabled(radios[3]) or radios[3].getAttribute("aria-disabled") == "true"

    def test_arrow_keys_wrap_skipping_disabled(self) -> None:
        from webcompy.ui.headless import SegmentedControl

        signal: Signal[str] = Signal("a")
        factory = _element(SegmentedControl, {"value": signal, "options": _segmented_options()})
        with _render(factory) as result:
            body = result.body_node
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

    def test_home_and_end_pick_first_and_last_enabled(self) -> None:
        from webcompy.ui import SegmentedControl

        signal: Signal[str] = Signal("c")
        factory = _element(SegmentedControl, {"value": signal, "options": _segmented_options()})
        with _render(factory) as result:
            body = result.body_node
            _press_key_on_checked(body, "Home")
            assert signal.value == "a"
            assert _checked_indices(body) == [0]
            _press_key_on_checked(body, "End")
            assert signal.value == "c"
            assert _checked_indices(body) == [2]

    def test_home_and_end_move_focus(self) -> None:
        from webcompy.ports._keys import HOST_PORT_KEY
        from webcompy.ui.headless import SegmentedControl

        signal: Signal[str] = Signal("a")
        factory = _element(SegmentedControl, {"value": signal, "options": _segmented_options()})
        with _render(factory) as result:
            body = result.body_node
            host_port = result._scope.inject(HOST_PORT_KEY, default=None)

            def active() -> Any:
                if host_port is None:
                    return None
                getter = host_port.create_js_global_getter(
                    "document",
                    wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
                )
                return getter()

            _press_key_on_checked(body, "End")
            assert active() is _radios(body)[2]
            _press_key_on_checked(body, "Home")
            assert active() is _radios(body)[0]

    def test_click_selects_option(self) -> None:
        from webcompy.ui import SegmentedControl

        signal: Signal[str] = Signal("a")
        factory = _element(SegmentedControl, {"value": signal, "options": _segmented_options()})
        with _render(factory) as result:
            body = result.body_node
            _dispatch(_radios(body)[2], "click")
            assert signal.value == "c"
            assert _checked_indices(body) == [2]

    def test_field_binding_keyboard_write_back(self) -> None:
        from webcompy.ui.headless import SegmentedControl

        field = use_field(Signal("a"))
        factory = _element(SegmentedControl, {"field": field, "options": _segmented_options()})
        with _render(factory) as result:
            _press_key_on_checked(result.body_node, "ArrowRight")
            assert field.value.value == "c"

    def test_all_disabled_group_ignores_keys(self) -> None:
        from webcompy.ui import SegmentedControl

        signal: Signal[str] = Signal("a")
        options = [
            {"value": "a", "label": "A", "disabled": True},
            {"value": "b", "label": "B", "disabled": True},
        ]
        factory = _element(SegmentedControl, {"value": signal, "options": options})
        with _render(factory) as result:
            body = result.body_node
            assert _checked_indices(body) == [0]
            for key in ("ArrowRight", "ArrowLeft", "Home", "End"):
                _press_key_on_checked(body, key)
                assert signal.value == "a"
                assert _checked_indices(body) == [0]

    def test_disabled_selected_option_falls_back_to_first_enabled_tabbable(self) -> None:
        from webcompy.ui import SegmentedControl

        signal: Signal[str] = Signal("b")
        factory = _element(SegmentedControl, {"value": signal, "options": _segmented_options()})
        with _render(factory) as result:
            radios = _radios(result.body_node)
            assert _checked_indices(result.body_node) == [1]
            assert [r.getAttribute("tabindex") for r in radios] == ["0", "-1", "-1", "-1"]

    def test_empty_options_raises_value_error(self) -> None:
        from webcompy.ui.headless import SegmentedControl

        factory = _element(SegmentedControl, {"value": Signal("a"), "options": []})
        _render_raises(factory, ValueError, "options")

    def test_dual_field_and_value_raises(self) -> None:
        from webcompy.ui import SegmentedControl

        field = use_field(Signal("a"))
        factory = _element(SegmentedControl, {"field": field, "value": Signal("a"), "options": _segmented_options()})
        _render_raises(factory, WebComPyException, "not both")

    @pytest.mark.parametrize(
        ("layer", "framework", "option_framework"),
        [
            ("headless", "webcompy-headless-segmented-control", "webcompy-headless-segmented-control-option"),
            ("themed", "webcompy-segmented-control", "webcompy-segmented-control-option"),
        ],
    )
    def test_cls_hooks_append_after_defaults(self, layer: str, framework: str, option_framework: str) -> None:
        if layer == "headless":
            from webcompy.ui.headless import SegmentedControl
        else:
            from webcompy.ui.components import SegmentedControl  # type: ignore[assignment]

        props = {
            "value": Signal("a"),
            "options": _segmented_options(),
            "cls": "user-segmented-root",
            "cls_option": "user-segmented-option",
        }
        with _render(_element(SegmentedControl, props)) as result:
            html_text = result.to_html()
            assert html_text.index(framework) < html_text.index("user-segmented-root")
            radios = _radios(result.body_node)
            assert radios
            option_class = radios[0].getAttribute("class") or ""
            assert option_class.index(option_framework) < option_class.index("user-segmented-option")

    @pytest.mark.parametrize("key", ["class_name", "class_option"])
    def test_legacy_class_props_rejected(self, key: str) -> None:
        from webcompy.ui.headless import SegmentedControl

        factory = _element(SegmentedControl, {"value": Signal("a"), "options": _segmented_options(), key: "legacy"})
        _render_raises(factory, TypeError, key)

    def test_signal_write_exception_propagates_on_select(
        self, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
    ) -> None:
        from webcompy.ui.headless import SegmentedControl

        signal: Signal[str] = Signal("a")

        def _fail_select(value: str, force: bool = False) -> None:
            raise RuntimeError("boom-select")

        monkeypatch.setattr(signal, "set_value", _fail_select)
        with _render(_element(SegmentedControl, {"value": signal, "options": _segmented_options()})) as result:
            radios = _radios(result.body_node)
            with caplog.at_level("ERROR"):
                _dispatch(radios[2], "click")
        assert "boom-select" in caplog.text
        assert signal.value == "a"


@pytest.mark.spec("TEST-UIPARAM-010")
class TestParameterSlidersValidationAndParity:
    """API validation and three-namespace parity for the four controls."""

    def test_three_namespace_parity_and_custom_element_names(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        kebab = {
            "Slider": "slider",
            "SelectSlider": "select-slider",
            "NumberInput": "number-input",
            "SegmentedControl": "segmented-control",
        }
        for name, kebab_name in kebab.items():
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
