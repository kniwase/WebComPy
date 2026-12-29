"""Themed Input component composing the headless Input."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.forms._field import Field
from webcompy.signal import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._input import Input as HeadlessInput
from webcompy.ui.headless._input import InputProps as HeadlessInputProps


class InputProps(TypedDict, total=False):
    """Props for the themed ``Input`` component."""

    field: Field[Any]
    value: Any
    on_change: Any
    input_type: str
    id: str
    aria_label: str
    placeholder: str
    name: str
    disabled: bool
    required: bool
    min: int | float | str | SignalBase[Any] | None
    max: int | float | str | SignalBase[Any] | None
    step: int | float | str | SignalBase[Any] | None
    cls: ClassValue


@define_component(custom_element_name="webcompy-input")
def Input(context: ComponentContext[InputProps]) -> Any:
    """Render a themed text input.

    Composes the headless ``Input`` and supplies token-based default
    classes; all binding, state, and accessibility behavior is inherited
    from the headless component. The ``min``, ``max``, and ``step`` props
    are forwarded whenever they are not ``None``, and a bound numeric
    zero renders as ``"0"`` or ``"0.0"``. The user ``cls`` is appended
    after the themed default so user rules win at equal specificity.

    Args:
        context: Component context with the input props.

    Returns:
        The themed input element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessInputProps = {
        "input_type": props.get("input_type", "text"),
        "id": props.get("id", ""),
        "aria_label": props.get("aria_label", ""),
        "placeholder": props.get("placeholder", ""),
        "name": props.get("name", ""),
        "disabled": props.get("disabled", False),
        "required": props.get("required", False),
        "cls": cls_attr("webcompy-input", props.get("cls", None)),
    }
    if "value" in props and props["value"] is not None:
        headless_props["value"] = props["value"]
    if props.get("min") is not None:
        headless_props["min"] = props["min"]
    if props.get("max") is not None:
        headless_props["max"] = props["max"]
    if props.get("step") is not None:
        headless_props["step"] = props["step"]
    if (field := props.get("field")) is not None:
        headless_props["field"] = field
    if (on_change := props.get("on_change")) is not None:
        headless_props["on_change"] = on_change
    return HeadlessInput(headless_props)  # type: ignore[call-arg]
