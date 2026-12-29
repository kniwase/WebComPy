"""Themed Chip component rendering a removable tag label."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._chip import Chip as HeadlessChip
from webcompy.ui.headless._chip import ChipProps as HeadlessChipProps

__all__ = ["Chip", "ChipProps", "ThemedChipProps"]


class ThemedChipProps(TypedDict, total=False):
    """Props accepted by the themed ``Chip`` component."""

    label: str | SignalBase[Any]
    removable: bool | SignalBase[bool]
    on_remove: Callable[[], None]
    variant: str | SignalBase[str]
    disabled: bool | SignalBase[bool]
    remove_label: str | SignalBase[str]
    cls: ClassValue
    cls_label: ClassValue
    cls_remove: ClassValue


ChipProps = ThemedChipProps

_FRAMEWORK_CLASS = "webcompy-chip"
_LABEL_CLASS = "webcompy-chip-label"
_REMOVE_CLASS = "webcompy-chip-remove"


@define_component(custom_element_name="webcompy-chip")
def Chip(context: ComponentContext[ThemedChipProps]) -> Any:
    """Render a themed tag label with an optional dismiss button.

    Composes the headless ``Chip`` with the default ``webcompy-chip``
    classes whose token-based rules live in the shipped primitives
    stylesheet. Label rendering, dismiss behaviour, and disabled
    handling follow the headless component contract; user classes are
    appended after the themed defaults.

    Args:
        context: Component context carrying the chip props plus the
            ``cls``, ``cls_label``, and ``cls_remove`` props.

    Returns:
        The rendered themed chip element.

    Raises:
        TypeError: When a legacy ``class_name``/``class_*`` prop is given.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessChipProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_label": cls_attr(_LABEL_CLASS, props.get("cls_label", None)),
        "cls_remove": cls_attr(_REMOVE_CLASS, props.get("cls_remove", None)),
    }
    if props.get("label") is not None:
        headless_props["label"] = props["label"]
    if props.get("removable") is not None:
        headless_props["removable"] = props["removable"]
    if props.get("on_remove") is not None:
        headless_props["on_remove"] = props["on_remove"]
    if props.get("variant") is not None:
        headless_props["variant"] = props["variant"]
    if props.get("disabled") is not None:
        headless_props["disabled"] = props["disabled"]
    if props.get("remove_label") is not None:
        headless_props["remove_label"] = props["remove_label"]
    return HeadlessChip(headless_props)  # type: ignore[call-arg]
