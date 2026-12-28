"""Themed Divider component composing the headless Divider with token styling."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Divider", "DividerProps", "ThemedDividerProps"]


class ThemedDividerProps(TypedDict, total=False):
    """Props accepted by the themed ``Divider`` component."""

    orientation: Literal["horizontal", "vertical"]
    cls: ClassValue


DividerProps = ThemedDividerProps


@define_component(custom_element_name="webcompy-divider")
def Divider(context: ComponentContext[ThemedDividerProps]) -> Any:
    """Render a themed separator dividing content into groups.

    Args:
        context: Component context carrying the ``orientation`` and
            class pass-through props.

    Returns:
        The rendered themed divider element.

    Raises:
        NotImplementedError: While the component implementation is pending.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
