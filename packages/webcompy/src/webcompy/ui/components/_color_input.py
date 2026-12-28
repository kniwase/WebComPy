"""Themed ColorInput component composing the headless ColorInput with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.forms._field import Field
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._color_input import ColorInput as HeadlessColorInput
from webcompy.ui.headless._color_input import ColorInputProps as HeadlessColorInputProps

__all__ = ["ColorInput", "ColorInputProps", "ThemedColorInputProps"]


class ThemedColorInputProps(TypedDict, total=False):
    """Props accepted by the themed ``ColorInput`` component."""

    field: Field[Any]
    value: str | SignalBase[Any] | None
    on_change: Callable[[Any], None]
    id: str
    aria_label: str
    name: str
    disabled: bool
    required: bool
    cls: ClassValue
    cls_color: ClassValue
    cls_text: ClassValue


ColorInputProps = ThemedColorInputProps

_FRAMEWORK_CLASS = "webcompy-color-input"
_COLOR_CLASS = "webcompy-color-input-color"
_TEXT_CLASS = "webcompy-color-input-text"


@define_component(custom_element_name="webcompy-color-input")
def ColorInput(context: ComponentContext[ThemedColorInputProps]) -> Any:
    """Render a themed color input composing the headless ``ColorInput``.

    Composes the headless ``ColorInput`` with the default
    ``webcompy-color-input`` class and color/text input classes. User
    classes are appended after the themed defaults. Hex normalization,
    rejection of shorthand and invalid values, two-input
    synchronization, and the canonical touched-and-invalid state follow
    the headless component contract.

    Args:
        context: Component context carrying the color-input props plus
            the ``cls``, ``cls_color``, and ``cls_text`` props.

    Returns:
        The rendered themed color-input element.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_*`` prop is present.
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessColorInputProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_color": cls_attr(_COLOR_CLASS, props.get("cls_color", None)),
        "cls_text": cls_attr(_TEXT_CLASS, props.get("cls_text", None)),
    }
    if props.get("value") is not None:
        headless_props["value"] = props["value"]  # type: ignore[typeddict-item]
    if (field := props.get("field")) is not None:
        headless_props["field"] = field
    if (on_change := props.get("on_change")) is not None:
        headless_props["on_change"] = on_change
    for key in ("id", "aria_label", "name"):
        if props.get(key):
            headless_props[key] = props[key]  # type: ignore[literal-required]
    if props.get("disabled"):
        headless_props["disabled"] = props["disabled"]  # type: ignore[typeddict-item]
    if props.get("required"):
        headless_props["required"] = props["required"]  # type: ignore[typeddict-item]
    return HeadlessColorInput(headless_props)  # type: ignore[call-arg]
