"""Themed Kbd component composing the headless Kbd with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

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

    Raises:
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
