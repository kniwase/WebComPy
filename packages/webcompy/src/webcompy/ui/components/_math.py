"""Themed Math component rendering LaTeX expressions with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase

__all__ = ["Math", "MathProps", "ThemedMathProps"]


class ThemedMathProps(TypedDict, total=False):
    """Props accepted by the themed ``Math`` component."""

    latex: str | SignalBase[str]
    display: bool | SignalBase[bool]
    cls: ClassValue
    cls_fallback: ClassValue


MathProps = ThemedMathProps


@define_component(custom_element_name="webcompy-math")
def Math(context: ComponentContext[ThemedMathProps]) -> Any:
    """Render a themed LaTeX expression as MathML Core.

    Args:
        context: Component context carrying the ``latex``, ``display``,
            ``cls``, and ``cls_fallback`` props.

    Returns:
        The rendered themed math element.

    Raises:
        NotImplementedError: Always, while the component is a stub.

    """
    raise NotImplementedError("stub")
