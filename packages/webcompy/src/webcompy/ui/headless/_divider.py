"""Headless Divider component providing a separator between content groups."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Divider", "DividerProps"]


class DividerProps(TypedDict, total=False):
    """Props accepted by the headless ``Divider`` component."""

    orientation: Literal["horizontal", "vertical"]
    cls: ClassValue


@define_component(custom_element_name="headless-divider")
def Divider(context: ComponentContext[DividerProps]) -> Any:
    """Render a separator dividing content into groups.

    Args:
        context: Component context carrying the ``orientation`` and
            class pass-through props.

    Returns:
        The rendered headless divider element.

    Raises:
        NotImplementedError: While the component implementation is pending.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
