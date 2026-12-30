"""Themed MenuButton component composing the headless MenuButton with token styling."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._menu_button import MenuButton as HeadlessMenuButton
from webcompy.ui.headless._menu_button import MenuItem

__all__ = ["MenuButton", "MenuButtonProps", "MenuItem", "ThemedMenuButtonProps"]


class ThemedMenuButtonProps(TypedDict, total=False):
    """Props accepted by the themed ``MenuButton`` component."""

    label: str
    items: Sequence[MenuItem]
    placement: Literal["top", "bottom", "left", "right"]
    align: Literal["start", "end"]
    positioning: Literal["anchor", "none"]
    id: str
    aria_label: str
    disabled: bool | SignalBase[bool]
    cls: ClassValue
    cls_trigger: ClassValue
    cls_menu: ClassValue
    cls_item: ClassValue


MenuButtonProps = ThemedMenuButtonProps

_FRAMEWORK_CLASS = "webcompy-menu-button"
_TRIGGER_CLASS = "webcompy-menu-button-trigger"
_MENU_CLASS = "webcompy-menu-button-menu"
_ITEM_CLASS = "webcompy-menu-button-item"
_FORWARDED_PROPS = (
    "label",
    "items",
    "placement",
    "align",
    "positioning",
    "id",
    "aria_label",
    "disabled",
)


@define_component(custom_element_name="webcompy-menu-button")
def MenuButton(context: ComponentContext[ThemedMenuButtonProps]) -> Any:
    """Render a themed menu button composing the headless ``MenuButton``.

    Composes the headless ``MenuButton`` with the default
    ``webcompy-menu-button`` classes. Menu anchoring, keyboard
    handling, outside-click closing, and item validation follow the
    headless component contract; user classes are appended after the
    themed defaults. The ``trigger`` slot overrides the ``label``
    prop as the trigger content.

    Args:
        context: Component context carrying the menu button props plus
            the ``trigger`` slot.

    Returns:
        The rendered themed menu button element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    missing_slot: Any = object()
    trigger_content = context.slots("trigger", fallback=lambda: missing_slot)
    slots: dict[str, Any] = {}
    if trigger_content is not missing_slot:
        slots["trigger"] = lambda content=trigger_content: content
    headless_props: dict[str, Any] = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_trigger": cls_attr(_TRIGGER_CLASS, props.get("cls_trigger", None)),
        "cls_menu": cls_attr(_MENU_CLASS, props.get("cls_menu", None)),
        "cls_item": cls_attr(_ITEM_CLASS, props.get("cls_item", None)),
    }
    for prop_name in _FORWARDED_PROPS:
        if prop_name in props:
            headless_props[prop_name] = props[prop_name]
    return HeadlessMenuButton(cast("Any", headless_props), slots=slots)
