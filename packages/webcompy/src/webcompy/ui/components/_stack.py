"""Themed Stack component composing the headless Stack with token styling."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._stack import _DIRECTIONS
from webcompy.ui.headless._stack import Stack as HeadlessStack
from webcompy.ui.headless._stack import StackProps as HeadlessStackProps

__all__ = ["Stack", "StackProps", "ThemedStackProps"]


class ThemedStackProps(TypedDict, total=False):
    """Props accepted by the themed ``Stack`` component."""

    direction: Literal["vertical", "horizontal"]
    gap: str
    align: str
    justify: str
    cls: ClassValue


StackProps = ThemedStackProps


@define_component(custom_element_name="webcompy-stack")
def Stack(context: ComponentContext[ThemedStackProps]) -> Any:
    """Render a themed stack arranging its children along a single axis.

    Composes the headless ``Stack`` with the default ``webcompy-stack``
    class plus a ``webcompy-stack--{direction}`` modifier whose flex
    rules live in the layout stylesheet. ``gap``, ``align``, and
    ``justify`` are forwarded so the headless layer exposes them via
    ``data-*`` attributes and inline styles. User classes are appended
    after the themed defaults.

    Args:
        context: Component context carrying the ``direction``, ``gap``,
            ``align``, ``justify``, and class pass-through props plus
            the ``default`` slot.

    Returns:
        The rendered themed stack element.

    Raises:
        ValueError: If ``direction`` is not ``vertical`` or ``horizontal``.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    direction = props.get("direction", "vertical")
    if direction not in _DIRECTIONS:
        raise ValueError(f"direction must be 'vertical' or 'horizontal', got {direction!r}")
    headless_props: HeadlessStackProps = {
        "direction": direction,
        "cls": cls_attr(f"webcompy-stack webcompy-stack--{direction}", props.get("cls", None)),
    }
    if props.get("gap"):
        headless_props["gap"] = props["gap"]
    if props.get("align"):
        headless_props["align"] = props["align"]
    if props.get("justify"):
        headless_props["justify"] = props["justify"]
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessStack(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
