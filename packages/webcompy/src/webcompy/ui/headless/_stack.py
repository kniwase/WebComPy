"""Headless Stack component providing one-dimensional child layout."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Stack", "StackProps"]

_DIRECTIONS = ("vertical", "horizontal")

_FRAMEWORK_CLASS = "webcompy-headless-stack"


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

    The ``direction`` prop (``vertical`` or ``horizontal``; default
    ``vertical``) is exposed via ``data-direction`` and a modifier
    class. Optional ``gap``, ``align``, and ``justify`` strings are
    exposed via ``data-*`` attributes and applied as inline styles
    (``--wc-stack-gap``, ``align-items``, and ``justify-content``).
    The ``default`` slot supplies the arranged children.

    Args:
        context: Component context carrying the ``direction``, ``gap``,
            ``align``, ``justify``, and class pass-through props plus
            the ``default`` slot.

    Returns:
        The rendered headless stack element.

    Raises:
        ValueError: If ``direction`` is not ``vertical`` or ``horizontal``.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    direction = props.get("direction", "vertical")
    if direction not in _DIRECTIONS:
        raise ValueError(f"direction must be 'vertical' or 'horizontal', got {direction!r}")
    gap = props.get("gap")
    align = props.get("align")
    justify = props.get("justify")
    attrs: dict[str, Any] = {
        "data-direction": direction,
        "class": cls_attr(f"{_FRAMEWORK_CLASS} {_FRAMEWORK_CLASS}--{direction}", props.get("cls", None)),
    }
    if gap:
        attrs["data-gap"] = gap
    if align:
        attrs["data-align"] = align
    if justify:
        attrs["data-justify"] = justify
    style_parts: list[str] = []
    if gap:
        style_parts.append(f"--wc-stack-gap: {gap}")
    if align:
        style_parts.append(f"align-items: {align}")
    if justify:
        style_parts.append(f"justify-content: {justify}")
    if style_parts:
        attrs["style"] = "; ".join(style_parts)
    children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, list):
            children.extend(content)
        else:
            children.append(content)
    return create_element("div", attrs, *children)
