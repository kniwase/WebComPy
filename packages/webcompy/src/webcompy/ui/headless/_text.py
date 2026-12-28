"""Headless Text component rendering styled text content."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Text", "TextProps"]


class TextProps(TypedDict, total=False):
    """Props accepted by the headless ``Text`` component."""

    variant: Literal["body", "muted", "caption"]
    cls: ClassValue


@define_component(custom_element_name="headless-text")
def Text(context: ComponentContext[TextProps]) -> Any:
    """Render text content with the requested ``variant`` styling hook.

    The ``variant`` prop (``body``, ``muted``, or ``caption``) selects
    the text presentation, and the ``default`` slot supplies the text
    content.

    Args:
        context: Component context carrying the ``variant`` and
            ``cls`` props plus the ``default`` slot.

    Returns:
        The rendered headless text element.

    Raises:
        ValueError: If ``variant`` is not a supported variant.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
