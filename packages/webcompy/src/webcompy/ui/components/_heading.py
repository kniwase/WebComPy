"""Themed Heading component composing the headless Heading with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._heading import Heading as HeadlessHeading
from webcompy.ui.headless._heading import HeadingProps as HeadlessHeadingProps

__all__ = ["Heading", "HeadingProps", "ThemedHeadingProps"]


class ThemedHeadingProps(TypedDict, total=False):
    """Props accepted by the themed ``Heading`` component."""

    level: int
    cls: ClassValue


HeadingProps = ThemedHeadingProps


@define_component(custom_element_name="webcompy-heading")
def Heading(context: ComponentContext[ThemedHeadingProps]) -> Any:
    """Render a themed semantic heading element for the requested ``level``.

    Composes the headless ``Heading`` with the default
    ``webcompy-heading`` class. User classes are appended after the
    themed defaults. The ``default`` slot supplies the heading
    content.

    Args:
        context: Component context carrying the ``level`` and ``cls``
            props plus the ``default`` slot.

    Returns:
        The rendered themed heading element.

    Raises:
        ValueError: If ``level`` is not an integer in the range 1 to 6.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    level = props.get("level", 2)
    if isinstance(level, bool) or not isinstance(level, int) or level < 1 or level > 6:
        raise ValueError(f"level must be an integer between 1 and 6, got {level!r}")
    headless_props: HeadlessHeadingProps = {
        "level": level,
        "cls": cls_attr(f"webcompy-heading webcompy-heading--{level}", props.get("cls", None)),
    }
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessHeading(headless_props, slots=slots)
