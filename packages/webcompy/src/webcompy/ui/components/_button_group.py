"""Themed ButtonGroup component composing the headless ButtonGroup with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._button_group import ButtonGroup as HeadlessButtonGroup
from webcompy.ui.headless._button_group import ButtonGroupProps as HeadlessButtonGroupProps

__all__ = ["ButtonGroup", "ButtonGroupProps", "ThemedButtonGroupProps"]


class ThemedButtonGroupProps(TypedDict, total=False):
    """Props accepted by the themed ``ButtonGroup`` component."""

    aria_label: str
    cls: ClassValue


ButtonGroupProps = ThemedButtonGroupProps


@define_component(custom_element_name="webcompy-button-group")
def ButtonGroup(context: ComponentContext[ThemedButtonGroupProps]) -> Any:
    """Render a themed group wrapping related buttons.

    Composes the headless ``ButtonGroup`` with the default
    ``webcompy-button-group`` class. User classes are appended after
    the themed defaults. The ``aria_label`` prop supplies the
    accessible name for the group when provided, and the ``default``
    slot supplies the grouped buttons.

    Args:
        context: Component context carrying the ``aria_label`` and
            ``cls`` props plus the ``default`` slot.

    Returns:
        The rendered themed button group element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessButtonGroupProps = {
        "cls": cls_attr("webcompy-button-group", props.get("cls", None)),
    }
    if (aria_label := props.get("aria_label")) is not None:
        headless_props["aria_label"] = aria_label
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessButtonGroup(headless_props, slots=slots)
