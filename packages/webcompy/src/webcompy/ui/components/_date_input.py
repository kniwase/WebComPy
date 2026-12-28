"""Themed DateInput component composing the headless DateInput with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.forms._field import Field
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._date_input import DateInput as HeadlessDateInput
from webcompy.ui.headless._date_input import DateInputProps as HeadlessDateInputProps

__all__ = ["DateInput", "DateInputProps", "ThemedDateInputProps"]


class ThemedDateInputProps(TypedDict, total=False):
    """Props accepted by the themed ``DateInput`` component."""

    field: Field[Any]
    value: str | SignalBase[Any] | None
    on_change: Callable[[Any], None]
    min: str | SignalBase[Any] | None
    max: str | SignalBase[Any] | None
    id: str
    aria_label: str
    name: str
    disabled: bool
    required: bool
    cls: ClassValue
    cls_input: ClassValue


DateInputProps = ThemedDateInputProps

_FRAMEWORK_CLASS = "webcompy-date-input"
_INPUT_CLASS = "webcompy-date-input-input"


@define_component(custom_element_name="webcompy-date-input")
def DateInput(context: ComponentContext[ThemedDateInputProps]) -> Any:
    """Render a themed date input composing the headless ``DateInput``.

    Composes the headless ``DateInput`` with the default
    ``webcompy-date-input`` class and input class. User classes are
    appended after the themed defaults. Calendar validation,
    ``min``/``max`` bounds, empty clearing, and the canonical
    touched-and-invalid state follow the headless component contract.

    Args:
        context: Component context carrying the date-input props plus
            the ``cls`` and ``cls_input`` props.

    Returns:
        The rendered themed date-input element.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_*`` prop is present.
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessDateInputProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_input": cls_attr(_INPUT_CLASS, props.get("cls_input", None)),
    }
    if props.get("value") is not None:
        headless_props["value"] = props["value"]  # type: ignore[typeddict-item]
    if (field := props.get("field")) is not None:
        headless_props["field"] = field
    if (on_change := props.get("on_change")) is not None:
        headless_props["on_change"] = on_change
    for key in ("min", "max"):
        if props.get(key) is not None:
            headless_props[key] = props[key]  # type: ignore[literal-required]
    for key in ("id", "aria_label", "name"):
        if props.get(key):
            headless_props[key] = props[key]  # type: ignore[literal-required]
    if props.get("disabled"):
        headless_props["disabled"] = props["disabled"]  # type: ignore[typeddict-item]
    if props.get("required"):
        headless_props["required"] = props["required"]  # type: ignore[typeddict-item]
    return HeadlessDateInput(headless_props)  # type: ignore[call-arg]
