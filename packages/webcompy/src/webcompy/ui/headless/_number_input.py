"""Headless NumberInput control with steppers and Decimal step arithmetic."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from math import isfinite
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal import use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._form_utils import (
    bound_value,
    compose_attrs,
    compose_control_id,
    control_state,
    form_field_context,
    optional_text_attrs,
    resolve_bind_target,
)

__all__ = ["NumberInput", "NumberInputProps"]


class NumberInputProps(TypedDict, total=False):
    """Props accepted by the headless ``NumberInput`` component."""

    field: Field[Any]
    value: int | float | SignalBase[Any]
    on_change: Callable[[Any], None]
    min: int | float | str | SignalBase[Any] | None
    max: int | float | str | SignalBase[Any] | None
    step: int | float | str | SignalBase[Any] | None
    id: str
    aria_label: str
    name: str
    placeholder: str
    disabled: bool
    required: bool
    cls: ClassValue
    cls_input: ClassValue
    cls_step_up: ClassValue
    cls_step_down: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-number-input"
_INPUT_CLASS = "webcompy-headless-number-input-input"
_STEP_UP_CLASS = "webcompy-headless-number-input-step-up"
_STEP_DOWN_CLASS = "webcompy-headless-number-input-step-down"


def _unwrap(raw: Any, default: Any = None) -> Any:
    """Return a signal's current value, or the raw value when not a signal."""
    if isinstance(raw, SignalBase):
        return raw.value
    return default if raw is None else raw


def _to_decimal(value: Any, name: str) -> Decimal:
    """Convert a numeric prop value to ``Decimal``."""
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name} must be a number") from exc
    if not result.is_finite():
        raise ValueError(f"{name} must be a number")
    return result


def _is_int_typed(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return not isinstance(value, float) or isfinite(value)


@define_component(custom_element_name="headless-number-input")
def NumberInput(context: ComponentContext[NumberInputProps]) -> Any:
    """Render a numeric input with bounded stepper buttons.

    The input binds to either a forms-module ``Field`` (``field`` prop)
    or a raw numeric value (``value`` plus optional ``on_change``);
    supplying both is an error. Stepping uses exact ``Decimal``
    arithmetic clamped to ``[min, max]``, where ``min`` or ``max`` of
    ``None`` leaves that side unbounded. Finite out-of-range typed input
    is clamped on blur, while unparseable intermediate text leaves the
    bound value unchanged and stays in the field. Inside a ``FormField``
    the control follows the canonical touched-and-invalid state
    attributes.

    Args:
        context: Component context carrying the number-input props plus
            the ``cls``, ``cls_input``, ``cls_step_up``, and
            ``cls_step_down`` props.

    Returns:
        The rendered headless number-input element.

    Raises:
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.
        ValueError: When ``step`` is not positive, ``min`` exceeds
            ``max``, or a fractional ``step`` is used with an
            ``int``-valued signal.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    ctx = form_field_context()
    bind = resolve_bind_target(props, "NumberInput")
    on_change = props.get("on_change")
    if on_change is not None and bind.target is None:
        raise WebComPyException("NumberInput 'on_change' requires a bound 'field' or 'value'")

    min_present = props.get("min") is not None
    max_present = props.get("max") is not None
    min_dec = _to_decimal(_unwrap(props.get("min")), "min") if min_present else None
    max_dec = _to_decimal(_unwrap(props.get("max")), "max") if max_present else None
    step_dec = _to_decimal(_unwrap(props.get("step"), 1), "step")
    if step_dec <= 0:
        raise ValueError("step must be greater than zero")
    if min_dec is not None and max_dec is not None and min_dec > max_dec:
        raise ValueError("min must not be greater than max")

    signal = bind.signal
    initial = signal.value if signal is not None else None
    if _is_int_typed(initial) and step_dec != step_dec.to_integral_value():
        raise ValueError("step must be an integer for an int-valued signal")

    disabled_raw = props.get("disabled", False)

    def _global_disabled() -> bool:
        if isinstance(disabled_raw, SignalBase):
            return bool(disabled_raw.value)
        return bool(disabled_raw)

    def _current_min_dec() -> Decimal | None:
        if props.get("min") is None:
            return None
        return _to_decimal(_unwrap(props.get("min")), "min")

    def _current_max_dec() -> Decimal | None:
        if props.get("max") is None:
            return None
        return _to_decimal(_unwrap(props.get("max")), "max")

    def _current_step_dec() -> Decimal:
        return _to_decimal(_unwrap(props.get("step"), 1), "step")

    def _clamp_decimal(value: Decimal) -> Decimal:
        low = _current_min_dec()
        high = _current_max_dec()
        if low is not None and value < low:
            return low
        if high is not None and value > high:
            return high
        return value

    def _convert(value: Decimal, int_typed: bool) -> int | float:
        return int(value) if int_typed else float(value)

    def _down_disabled() -> bool:
        if _global_disabled():
            return True
        if signal is None or not _is_finite_number(signal.value):
            return False
        low = _current_min_dec()
        if low is None:
            return False
        return Decimal(str(signal.value)) <= low

    def _up_disabled() -> bool:
        if _global_disabled():
            return True
        if signal is None or not _is_finite_number(signal.value):
            return False
        high = _current_max_dec()
        if high is None:
            return False
        return Decimal(str(signal.value)) >= high

    def _step(direction: str) -> None:
        if _global_disabled() or signal is None:
            return
        current = signal.value
        if not _is_finite_number(current):
            return
        int_typed = _is_int_typed(current)
        delta = _current_step_dec()
        new_dec = Decimal(str(current)) + (delta if direction == "up" else -delta)
        new_dec = _clamp_decimal(new_dec)
        converted = _convert(new_dec, int_typed)
        if bind.field is not None:
            bind.field.dirty.value = True
            with contextlib.suppress(Exception):
                bind.field._clear_parse_error()
        signal.value = converted
        if on_change is not None:
            on_change(converted)

    def _on_blur(_ev: Any = None) -> None:
        if signal is None:
            return
        if bind.field is not None:
            parse_error = getattr(bind.field, "_parse_error", None)
            if parse_error is not None and getattr(parse_error, "value", None) is not None:
                return
        current = signal.value
        if not _is_finite_number(current):
            return
        int_typed = _is_int_typed(current)
        current_dec = Decimal(str(current))
        clamped = _clamp_decimal(current_dec)
        if clamped == current_dec:
            return
        converted = _convert(clamped, int_typed)
        if bind.field is not None:
            bind.field.dirty.value = True
            with contextlib.suppress(Exception):
                bind.field._clear_parse_error()
        signal.value = converted
        if on_change is not None:
            on_change(converted)

    state = control_state(bind.field, ctx)
    base: dict[str, Any] = {
        "type": "number",
        **optional_text_attrs(props, ("placeholder", "name", "disabled", "required")),
    }
    for numeric_attr in ("min", "max", "step"):
        if props.get(numeric_attr) is not None:
            base[numeric_attr] = props[numeric_attr]
    attrs = compose_attrs(
        base,
        framework_class=_INPUT_CLASS,
        props=props,
        state=state,
        control_id=compose_control_id(props, ctx),
    )
    attrs["class"] = cls_attr(_INPUT_CLASS, props.get("cls_input", None))
    if bind.target is not None:
        attrs[":bind"] = bind.target
    if on_change is not None:
        attrs["@input"] = lambda ev: on_change(bound_value(bind, 0))
    attrs["@blur"] = _on_blur
    input_el = create_element("input", attrs)

    down_button = create_element(
        "button",
        {
            "type": "button",
            "class": cls_attr(_STEP_DOWN_CLASS, props.get("cls_step_down", None)),
            "aria-label": "Decrease",
            "disabled": use_computed(_down_disabled),
            "@click": lambda ev: _step("down"),
        },
        "-",
    )
    up_button = create_element(
        "button",
        {
            "type": "button",
            "class": cls_attr(_STEP_UP_CLASS, props.get("cls_step_up", None)),
            "aria-label": "Increase",
            "disabled": use_computed(_up_disabled),
            "@click": lambda ev: _step("up"),
        },
        "+",
    )

    return create_element(
        "div",
        {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))},
        down_button,
        input_el,
        up_button,
    )
