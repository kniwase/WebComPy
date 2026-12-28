"""Headless Stack component providing one-dimensional child layout."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Stack", "StackProps"]


class StackProps(TypedDict, total=False):
    """Props accepted by the headless ``Stack`` component."""

    direction: Literal["vertical", "horizontal"]
    gap: str
    align: str
    justify: str
    cls: ClassValue


@define_component(custom_element_name="headless-stack")
def Stack(context: ComponentContext[StackProps]) -> Any:
    """Render a stack arranging its children along a single axis.

    Args:
        context: Component context carrying the ``direction``, ``gap``,
            ``align``, ``justify``, and class pass-through props plus
            the ``default`` slot.

    Returns:
        The rendered headless stack element.

    Raises:
        NotImplementedError: While the component implementation is pending.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
