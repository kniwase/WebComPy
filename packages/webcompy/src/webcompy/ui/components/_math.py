"""Themed Math component rendering LaTeX expressions with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._math import Math as HeadlessMath
from webcompy.ui.headless._math import MathProps as HeadlessMathProps

__all__ = ["Math", "MathProps", "ThemedMathProps"]


class ThemedMathProps(TypedDict, total=False):
    """Props accepted by the themed ``Math`` component."""

    latex: str | SignalBase[str]
    display: bool | SignalBase[bool]
    cls: ClassValue
    cls_fallback: ClassValue


MathProps = ThemedMathProps

_FRAMEWORK_CLASS = "webcompy-math"
_FALLBACK_CLASS = "webcompy-math-fallback"


@define_component(custom_element_name="webcompy-math")
def Math(context: ComponentContext[ThemedMathProps]) -> Any:
    """Render a themed LaTeX expression as MathML Core.

    Composes the headless ``Math`` component with the ``webcompy-math``
    and ``webcompy-math-fallback`` classes placed before any user
    ``cls`` or ``cls_fallback`` values. Expression rendering, fallback
    handling, and reactive updates follow the headless component
    contract. Legacy ``class_name``/``class_*`` props raise
    ``TypeError``.

    Args:
        context: Component context carrying the ``latex``, ``display``,
            ``cls``, and ``cls_fallback`` props.

    Returns:
        The rendered themed math element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessMathProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_fallback": cls_attr(_FALLBACK_CLASS, props.get("cls_fallback", None)),
    }
    if props.get("latex") is not None:
        headless_props["latex"] = props["latex"]
    if props.get("display") is not None:
        headless_props["display"] = props["display"]
    return HeadlessMath(headless_props)  # type: ignore[call-arg]
