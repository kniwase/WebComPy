"""Headless Math component rendering LaTeX expressions as MathML Core."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase

__all__ = ["Math", "MathProps"]


class MathProps(TypedDict, total=False):
    """Props accepted by the headless ``Math`` component."""

    latex: str | SignalBase[str]
    display: bool | SignalBase[bool]
    cls: ClassValue
    cls_fallback: ClassValue


@define_component(custom_element_name="headless-math")
def Math(context: ComponentContext[MathProps]) -> Any:
    """Render a LaTeX expression as MathML Core.

    Args:
        context: Component context carrying the ``latex``, ``display``,
            ``cls``, and ``cls_fallback`` props.

    Returns:
        The rendered math element.

    Raises:
        NotImplementedError: Always, while the component is a stub.

    """
    raise NotImplementedError("stub")
