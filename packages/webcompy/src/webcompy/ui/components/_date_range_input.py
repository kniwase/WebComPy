"""Themed DateRangeInput component composing the headless DateRangeInput with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.forms._field import Field
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._date_range_input import DateRangeInput as HeadlessDateRangeInput
from webcompy.ui.headless._date_range_input import DateRangeInputProps as HeadlessDateRangeInputProps

__all__ = ["DateRangeInput", "DateRangeInputProps", "ThemedDateRangeInputProps"]


class ThemedDateRangeInputProps(TypedDict, total=False):
    """Props accepted by the themed ``DateRangeInput`` component."""

    field: Field[Any]
    value: tuple[str | None, str | None] | list[str | None] | SignalBase[Any] | None
    on_change: Callable[[Any], None]
    min: str | SignalBase[Any] | None
    max: str | SignalBase[Any] | None
    aria_label: str
    name: str
    disabled: bool
    required: bool
    cls: ClassValue
    cls_start: ClassValue
    cls_end: ClassValue


DateRangeInputProps = ThemedDateRangeInputProps

_FRAMEWORK_CLASS = "webcompy-date-range-input"
_START_CLASS = "webcompy-date-range-input-start"
_END_CLASS = "webcompy-date-range-input-end"


@define_component(custom_element_name="webcompy-date-range-input")
def DateRangeInput(context: ComponentContext[ThemedDateRangeInputProps]) -> Any:
    """Render a themed date range composing the headless ``DateRangeInput``.

    Composes the headless ``DateRangeInput`` with the default
    ``webcompy-date-range-input`` class and start/end input classes.
    User classes are appended after the themed defaults. Range
    ordering, calendar validation, ``min``/``max`` bounds, empty
    endpoints, and the canonical touched-and-invalid state follow the
    headless component contract.

    Args:
        context: Component context carrying the date-range props plus
            the ``cls``, ``cls_start``, and ``cls_end`` props.

    Returns:
        The rendered themed date-range-input element.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_*`` prop is present.
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessDateRangeInputProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_start": cls_attr(_START_CLASS, props.get("cls_start", None)),
        "cls_end": cls_attr(_END_CLASS, props.get("cls_end", None)),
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
    for key in ("aria_label", "name"):
        if props.get(key):
            headless_props[key] = props[key]  # type: ignore[literal-required]
    if props.get("disabled"):
        headless_props["disabled"] = props["disabled"]  # type: ignore[typeddict-item]
    if props.get("required"):
        headless_props["required"] = props["required"]  # type: ignore[typeddict-item]
    return HeadlessDateRangeInput(headless_props)  # type: ignore[call-arg]
