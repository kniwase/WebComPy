"""Headless Code component rendering inline code content."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props

__all__ = ["Code", "CodeProps"]


class CodeProps(TypedDict, total=False):
    """Props accepted by the headless ``Code`` component."""

    cls: ClassValue


@define_component(custom_element_name="headless-code")
def Code(context: ComponentContext[CodeProps]) -> Any:
    """Render inline code content.

    The ``default`` slot supplies the inline code content.

    Args:
        context: Component context carrying the ``cls`` prop plus
            the ``default`` slot.

    Returns:
        The rendered headless code element.

    Raises:
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.
        NotImplementedError: Always, while this component is a stub.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    raise NotImplementedError("Red stub")
