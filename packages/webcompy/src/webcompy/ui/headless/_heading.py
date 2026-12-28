"""Headless Heading component rendering a semantic heading element."""

from __future__ import annotations

from typing import Any, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Heading", "HeadingProps"]


class HeadingProps(TypedDict, total=False):
    """Props accepted by the headless ``Heading`` component."""

    level: int
    cls: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-heading"


@define_component(custom_element_name="headless-heading")
def Heading(context: ComponentContext[HeadingProps]) -> Any:
    """Render a semantic heading element for the requested ``level``.

    The ``level`` prop (an integer from 1 to 6; default ``2``) selects
    the heading element rendered, and the ``default`` slot supplies
    the heading content.

    Args:
        context: Component context carrying the ``level`` and ``cls``
            props plus the ``default`` slot.

    Returns:
        The rendered headless heading element.

    Raises:
        ValueError: If ``level`` is not an integer in the range 1 to 6.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    level = props.get("level", 2)
    if isinstance(level, bool) or not isinstance(level, int) or level < 1 or level > 6:
        raise ValueError(f"level must be an integer between 1 and 6, got {level!r}")
    attrs: dict[str, Any] = {
        "data-level": str(level),
        "class": cls_attr(f"{_FRAMEWORK_CLASS} {_FRAMEWORK_CLASS}--{level}", props.get("cls", None)),
    }
    children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, (list, tuple)):
            children.extend(content)
        else:
            children.append(content)
    return create_element(cast("Any", f"h{level}"), attrs, *children)
