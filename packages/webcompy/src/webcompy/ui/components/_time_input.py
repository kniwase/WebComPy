"""Themed TimeInput component composing the headless TimeInput with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._time_input import TimeInput as HeadlessTimeInput

__all__ = ["ThemedTimeInputProps", "TimeInput", "TimeInputProps"]


class ThemedTimeInputProps(TypedDict, total=False):
    """Props accepted by the themed ``TimeInput`` component."""

    field: Field[Any]
    value: str | SignalBase[str | None] | None
    on_change: Callable[[str | None], None]
    min: str | SignalBase[str | None] | None
    max: str | SignalBase[str | None] | None
    step: int | float | str | SignalBase[Any] | None
    id: str
    aria_label: str
    name: str
    disabled: bool | SignalBase[bool]
    required: bool
    cls: ClassValue
    cls_input: ClassValue


TimeInputProps = ThemedTimeInputProps

_FRAMEWORK_CLASS = "webcompy-time-input"
_INPUT_CLASS = "webcompy-time-input-input"
_FORWARDED_PROPS = (
    "field",
    "value",
    "on_change",
    "min",
    "max",
    "step",
    "id",
    "aria_label",
    "name",
    "disabled",
    "required",
)


@define_component(custom_element_name="webcompy-time-input")
def TimeInput(context: ComponentContext[ThemedTimeInputProps]) -> Any:
    """Render a themed time input composing the headless ``TimeInput``.

    Composes the headless ``TimeInput`` with the default
    ``webcompy-time-input`` classes. User classes are appended after
    the themed defaults. Naive local ISO validation, bounds,
    precision preservation, and the canonical touched-and-invalid
    state follow the headless component contract.

    Args:
        context: Component context carrying the time-input props plus
            the ``cls`` and ``cls_input`` props.

    Returns:
        The rendered themed time-input element.

    Raises:
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    if props.get("field") is not None and "value" in props:
        raise WebComPyException("TimeInput accepts either 'field' or 'value'/'on_change', not both")
    if props.get("on_change") is not None and props.get("field") is None and "value" not in props:
        raise WebComPyException("TimeInput 'on_change' requires a bound 'field' or 'value'")
    headless_props: dict[str, Any] = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_input": cls_attr(_INPUT_CLASS, props.get("cls_input", None)),
    }
    for prop_name in _FORWARDED_PROPS:
        if prop_name in props:
            headless_props[prop_name] = props[prop_name]
    return HeadlessTimeInput(cast("Any", headless_props))
