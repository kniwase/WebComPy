"""Themed Container component composing the headless Container with token styling."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Container", "ContainerProps", "ThemedContainerProps"]


class ThemedContainerProps(TypedDict, total=False):
    """Props accepted by the themed ``Container`` component."""

    size: Literal["sm", "md", "lg", "xl", "full"]
    cls: ClassValue


ContainerProps = ThemedContainerProps


@define_component(custom_element_name="webcompy-container")
def Container(context: ComponentContext[ThemedContainerProps]) -> Any:
    """Render a themed content container constrained to a size preset.

    Args:
        context: Component context carrying the ``size`` and class
            pass-through props plus the ``default`` slot.

    Returns:
        The rendered themed container element.

    Raises:
        NotImplementedError: While the component implementation is pending.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
