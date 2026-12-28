"""Themed Text component composing the headless Text with token styling."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Text", "TextProps", "ThemedTextProps"]


class ThemedTextProps(TypedDict, total=False):
    """Props accepted by the themed ``Text`` component."""

    variant: Literal["body", "muted", "caption"]
    cls: ClassValue


TextProps = ThemedTextProps


@define_component(custom_element_name="webcompy-text")
def Text(context: ComponentContext[ThemedTextProps]) -> Any:
    """Render themed text content with the requested ``variant`` styling.

    Composes the headless ``Text`` with the default ``webcompy-text``
    class plus a variant modifier. User classes are appended after
    the themed defaults. The ``default`` slot supplies the text
    content.

    Args:
        context: Component context carrying the ``variant`` and
            ``cls`` props plus the ``default`` slot.

    Returns:
        The rendered themed text element.

    Raises:
        ValueError: If ``variant`` is not a supported variant.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
