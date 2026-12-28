"""Headless Heading component rendering a semantic heading element."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Heading", "HeadingProps"]


class HeadingProps(TypedDict, total=False):
    """Props accepted by the headless ``Heading`` component."""

    level: int
    cls: ClassValue


@define_component(custom_element_name="headless-heading")
def Heading(context: ComponentContext[HeadingProps]) -> Any:
    """Render a semantic heading element for the requested ``level``.

    The ``level`` prop (an integer from 1 to 6) selects the heading
    element rendered, and the ``default`` slot supplies the heading
    content.

    Args:
        context: Component context carrying the ``level`` and ``cls``
            props plus the ``default`` slot.

    Returns:
        The rendered headless heading element.

    Raises:
        ValueError: If ``level`` is not an integer in the range 1 to 6.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
