"""Headless Kbd component rendering a keyboard shortcut label."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Kbd", "KbdProps"]


class KbdProps(TypedDict, total=False):
    """Props accepted by the headless ``Kbd`` component."""

    cls: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-kbd"


@define_component(custom_element_name="headless-kbd")
def Kbd(context: ComponentContext[KbdProps]) -> Any:
    """Render a keyboard shortcut label.

    The ``default`` slot supplies the keyboard shortcut content.

    Args:
        context: Component context carrying the ``cls`` prop plus
            the ``default`` slot.

    Returns:
        The rendered headless kbd element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
    }
    children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, (list, tuple)):
            children.extend(content)
        else:
            children.append(content)
    return create_element("kbd", attrs, *children)
