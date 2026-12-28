"""Headless Kbd component rendering a keyboard shortcut label."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Kbd", "KbdProps"]


class KbdProps(TypedDict, total=False):
    """Props accepted by the headless ``Kbd`` component."""

    cls: ClassValue


@define_component(custom_element_name="headless-kbd")
def Kbd(context: ComponentContext[KbdProps]) -> Any:
    """Render a keyboard shortcut label.

    The ``default`` slot supplies the keyboard shortcut content.

    Args:
        context: Component context carrying the ``cls`` prop plus
            the ``default`` slot.

    Returns:
        The rendered headless kbd element.

    Raises:
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
