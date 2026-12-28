"""Headless Slider control binding a native range input to a Field or numeric signal."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from decimal import Decimal, InvalidOperation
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

__all__ = ["Slider", "SliderProps"]


class SliderProps(TypedDict, total=False):
    """Props accepted by the headless ``Slider`` component."""

    field: Field[Any]
    value: int | float | SignalBase[Any]
    on_change: Callable[[Any], None]
    min: int | float | str | SignalBase[Any] | None
    max: int | float | str | SignalBase[Any] | None
    step: int | float | str | SignalBase[Any] | None
    marks: Mapping[int | float, str]
    format_value: Callable[[Any], str]
    id: str
    aria_label: str
    name: str
    disabled: bool
    required: bool
    cls: ClassValue
    cls_input: ClassValue
    cls_marks: ClassValue
    cls_mark: ClassValue
    cls_readout: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-slider"
_INPUT_CLASS = "webcompy-headless-slider-input"
_MARKS_CLASS = "webcompy-headless-slider-marks"
_MARK_CLASS = "webcompy-headless-slider-mark"
_READOUT_CLASS = "webcompy-headless-slider-readout"


def _unwrap(raw: Any, default: Any = None) -> Any:
    """Return a signal's current value, or the raw value when not a signal."""
    if isinstance(raw, SignalBase):
        return raw.value
    return default if raw is None else raw


def _to_decimal(value: Any, name: str) -> Decimal:
    """Convert a numeric prop value to ``Decimal`` for validation."""
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name} must be a number") from exc
    if not result.is_finite():
        raise ValueError(f"{name} must be a number")
    return result


@define_component(custom_element_name="headless-slider")
def Slider(context: ComponentContext[SliderProps]) -> Any:
    """Render a native range input bound to a numeric value.

    The slider binds to either a forms-module ``Field`` (``field`` prop)
    or a raw numeric value (``value`` plus optional ``on_change``);
    supplying both is an error. The ``min``, ``max``, and ``step`` props
    bound the range, ``marks`` labels positions along it, and
    ``format_value`` formats the readout shown beside the input. Inside
    a ``FormField`` the control follows the canonical touched-and-invalid
    state attributes.

    Args:
        context: Component context carrying the slider props plus the
            ``cls``, ``cls_input``, ``cls_marks``, ``cls_mark``, and
            ``cls_readout`` props.

    Returns:
        The rendered headless slider element.

    Raises:
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.
        ValueError: When ``min`` is not below ``max`` or ``step`` is not
            positive.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    ctx = form_field_context()
    bind = resolve_bind_target(props, "Slider")
    on_change = props.get("on_change")
    if on_change is not None and bind.target is None:
        raise WebComPyException("Slider 'on_change' requires a bound 'field' or 'value'")

    min_value = _unwrap(props.get("min"), 0)
    max_value = _unwrap(props.get("max"), 100)
    step_value = _unwrap(props.get("step"), 1)
    min_dec = _to_decimal(min_value, "min")
    max_dec = _to_decimal(max_value, "max")
    step_dec = _to_decimal(step_value, "step")
    if min_dec >= max_dec:
        raise ValueError("min must be less than max")
    if step_dec <= 0:
        raise ValueError("step must be greater than zero")

    state = control_state(bind.field, ctx)

    base: dict[str, Any] = {
        "type": "range",
        **optional_text_attrs(props, ("name", "disabled", "required")),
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
    input_el = create_element("input", attrs)

    signal = bind.signal
    fmt = props.get("format_value")

    def _readout() -> str:
        if signal is None:
            return ""
        current = signal.value
        if current is None:
            return ""
        if fmt is not None:
            return str(fmt(current))
        return str(current)

    readout_el = create_element(
        "span",
        {"class": cls_attr(_READOUT_CLASS, props.get("cls_readout", None))},
        use_computed(_readout),
    )

    children: list[Any] = [input_el, readout_el]
    marks = props.get("marks")
    if marks:
        mark_children: list[Any] = []
        for mark_value, mark_label in marks.items():
            mark_children.append(
                create_element(
                    "span",
                    {
                        "class": cls_attr(_MARK_CLASS, props.get("cls_mark", None)),
                        "data-value": str(mark_value),
                    },
                    str(mark_label),
                )
            )
        children.append(
            create_element(
                "span",
                {"class": cls_attr(_MARKS_CLASS, props.get("cls_marks", None))},
                *mark_children,
            )
        )

    return create_element(
        "div",
        {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))},
        *children,
    )
