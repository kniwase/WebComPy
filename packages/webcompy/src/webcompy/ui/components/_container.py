"""Themed Container component composing the headless Container with token styling."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._container import _SIZES
from webcompy.ui.headless._container import Container as HeadlessContainer
from webcompy.ui.headless._container import ContainerProps as HeadlessContainerProps

__all__ = ["Container", "ContainerProps", "ThemedContainerProps"]


class ThemedContainerProps(TypedDict, total=False):
    """Props accepted by the themed ``Container`` component."""

    size: Literal["sm", "md", "lg", "xl", "full"]
    cls: ClassValue


ContainerProps = ThemedContainerProps


@define_component(custom_element_name="webcompy-container")
def Container(context: ComponentContext[ThemedContainerProps]) -> Any:
    """Render a themed content container constrained to a size preset.

    Composes the headless ``Container`` with the default
    ``webcompy-container`` class plus a ``webcompy-container--{size}``
    modifier whose max-width rules live in the layout stylesheet.
    User classes are appended after the themed defaults.

    Args:
        context: Component context carrying the ``size`` and class
            pass-through props plus the ``default`` slot.

    Returns:
        The rendered themed container element.

    Raises:
        ValueError: If ``size`` is not a supported preset.
        TypeError: If a legacy ``class_name``/``class_*`` prop is passed.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    size = props.get("size", "lg")
    if size not in _SIZES:
        raise ValueError(f"size must be one of 'sm', 'md', 'lg', 'xl', 'full', got {size!r}")
    headless_props: HeadlessContainerProps = {
        "size": size,
        "cls": cls_attr(f"webcompy-container webcompy-container--{size}", props.get("cls", None)),
    }
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessContainer(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
