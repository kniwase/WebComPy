"""Themed Pills component composing the headless Pills with token styling."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, Literal, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._pills import PillOption
from webcompy.ui.headless._pills import Pills as HeadlessPills

__all__ = ["PillOption", "Pills", "PillsProps", "ThemedPillsProps"]


class ThemedPillsProps(TypedDict, total=False):
    """Props accepted by the themed ``Pills`` component."""

    field: Field[Any]
    value: Any
    on_change: Callable[[Any], None]
    options: Sequence[PillOption]
    selection_mode: Literal["single", "multi"]
    clearable: bool
    id: str
    aria_label: str
    disabled: bool | SignalBase[bool]
    required: bool
    cls: ClassValue
    cls_pill: ClassValue


PillsProps = ThemedPillsProps

_FRAMEWORK_CLASS = "webcompy-pills"
_OPTION_CLASS = "webcompy-pills-pill"
_FORWARDED_PROPS = (
    "field",
    "value",
    "on_change",
    "options",
    "selection_mode",
    "clearable",
    "id",
    "aria_label",
    "disabled",
    "required",
)


@define_component(custom_element_name="webcompy-pills")
def Pills(context: ComponentContext[ThemedPillsProps]) -> Any:
    """Render a themed pill group composing the headless ``Pills``.

    Composes the headless ``Pills`` with the default
    ``webcompy-pills`` classes. Single- and multi-selection
    semantics, keyboard navigation, and validation follow the
    headless component contract; user classes are appended after the
    themed defaults.

    Args:
        context: Component context carrying the pills props plus the
            ``cls`` and ``cls_pill`` props.

    Returns:
        The rendered themed pills element.

    Raises:
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    if props.get("field") is not None and "value" in props:
        raise WebComPyException("Pills accepts either 'field' or 'value'/'on_change', not both")
    if props.get("on_change") is not None and props.get("field") is None and "value" not in props:
        raise WebComPyException("Pills 'on_change' requires a bound 'field' or 'value'")
    headless_props: dict[str, Any] = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_pill": cls_attr(_OPTION_CLASS, props.get("cls_pill", None)),
    }
    for prop_name in _FORWARDED_PROPS:
        if prop_name in props:
            headless_props[prop_name] = props[prop_name]
    return HeadlessPills(cast("Any", headless_props))
