"""Headless Grid component providing column-based child layout."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Grid", "GridProps"]


class GridProps(TypedDict, total=False):
    """Props accepted by the headless ``Grid`` component."""

    columns: int
    gap: str
    cls: ClassValue


@define_component(custom_element_name="headless-grid")
def Grid(context: ComponentContext[GridProps]) -> Any:
    """Render a grid arranging its children into a column layout.

    Args:
        context: Component context carrying the ``columns``, ``gap``,
            and class pass-through props plus the ``default`` slot.

    Returns:
        The rendered headless grid element.

    Raises:
        NotImplementedError: While the component implementation is pending.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
