"""Themed Heading component composing the headless Heading with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Heading", "HeadingProps", "ThemedHeadingProps"]


class ThemedHeadingProps(TypedDict, total=False):
    """Props accepted by the themed ``Heading`` component."""

    level: int
    cls: ClassValue


HeadingProps = ThemedHeadingProps


@define_component(custom_element_name="webcompy-heading")
def Heading(context: ComponentContext[ThemedHeadingProps]) -> Any:
    """Render a themed semantic heading element for the requested ``level``.

    Composes the headless ``Heading`` with the default
    ``webcompy-heading`` class. User classes are appended after the
    themed defaults. The ``default`` slot supplies the heading
    content.

    Args:
        context: Component context carrying the ``level`` and ``cls``
            props plus the ``default`` slot.

    Returns:
        The rendered themed heading element.

    Raises:
        ValueError: If ``level`` is not an integer in the range 1 to 6.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
