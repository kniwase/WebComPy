"""Themed Kbd component composing the headless Kbd with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._kbd import Kbd as HeadlessKbd
from webcompy.ui.headless._kbd import KbdProps as HeadlessKbdProps

__all__ = ["Kbd", "KbdProps", "ThemedKbdProps"]


class ThemedKbdProps(TypedDict, total=False):
    """Props accepted by the themed ``Kbd`` component."""

    cls: ClassValue


KbdProps = ThemedKbdProps


@define_component(custom_element_name="webcompy-kbd")
def Kbd(context: ComponentContext[ThemedKbdProps]) -> Any:
    """Render a themed keyboard shortcut label.

    Composes the headless ``Kbd`` with the default ``webcompy-kbd``
    class. User classes are appended after the themed defaults. The
    ``default`` slot supplies the keyboard shortcut content.

    Args:
        context: Component context carrying the ``cls`` prop plus
            the ``default`` slot.

    Returns:
        The rendered themed kbd element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessKbdProps = {
        "cls": cls_attr("webcompy-kbd", props.get("cls", None)),
    }
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessKbd(headless_props, slots=slots)
