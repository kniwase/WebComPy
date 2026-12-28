"""Themed NumberInput component composing the headless NumberInput."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.forms._field import Field
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._number_input import NumberInput as HeadlessNumberInput
from webcompy.ui.headless._number_input import NumberInputProps as HeadlessNumberInputProps

__all__ = ["NumberInput", "NumberInputProps", "ThemedNumberInputProps"]


class ThemedNumberInputProps(TypedDict, total=False):
    """Props accepted by the themed ``NumberInput`` component."""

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


NumberInputProps = ThemedNumberInputProps

_FRAMEWORK_CLASS = "webcompy-number-input"
_INPUT_CLASS = "webcompy-number-input-input"
_STEP_UP_CLASS = "webcompy-number-input-step-up"
_STEP_DOWN_CLASS = "webcompy-number-input-step-down"


@define_component(custom_element_name="webcompy-number-input")
def NumberInput(context: ComponentContext[ThemedNumberInputProps]) -> Any:
    """Render a themed number input composing the headless ``NumberInput``.

    Decimal stepping, bounds, blur clamping, stepper disabling, and
    touched-and-invalid gating follow the headless component contract,
    with token-based default classes supplied by the themed layer.

    Args:
        context: Component context carrying the number-input props plus
            the ``cls``, ``cls_input``, ``cls_step_up``, and
            ``cls_step_down`` props.

    Returns:
        The rendered themed number-input element.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_*`` prop is present.
        ValueError: When ``step`` is not positive, ``min`` exceeds
            ``max``, or a fractional ``step`` is used with an
            ``int``-valued signal.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessNumberInputProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_input": cls_attr(_INPUT_CLASS, props.get("cls_input", None)),
        "cls_step_up": cls_attr(_STEP_UP_CLASS, props.get("cls_step_up", None)),
        "cls_step_down": cls_attr(_STEP_DOWN_CLASS, props.get("cls_step_down", None)),
    }
    if props.get("value") is not None:
        headless_props["value"] = props["value"]  # type: ignore[typeddict-item]
    if (field := props.get("field")) is not None:
        headless_props["field"] = field
    if (on_change := props.get("on_change")) is not None:
        headless_props["on_change"] = on_change
    for key in ("min", "max", "step"):
        if props.get(key) is not None:
            headless_props[key] = props[key]  # type: ignore[literal-required]
    for key in ("id", "aria_label", "name", "placeholder"):
        if props.get(key):
            headless_props[key] = props[key]  # type: ignore[literal-required]
    if props.get("disabled"):
        headless_props["disabled"] = props["disabled"]  # type: ignore[typeddict-item]
    if props.get("required"):
        headless_props["required"] = props["required"]  # type: ignore[typeddict-item]
    return HeadlessNumberInput(headless_props)  # type: ignore[call-arg]
