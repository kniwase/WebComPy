"""Headless Code component rendering inline code content."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Code", "CodeProps"]


class CodeProps(TypedDict, total=False):
    """Props accepted by the headless ``Code`` component."""

    cls: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-code"


@define_component(custom_element_name="headless-code")
def Code(context: ComponentContext[CodeProps]) -> Any:
    """Render inline code content.

    The ``default`` slot supplies the inline code content.

    Args:
        context: Component context carrying the ``cls`` prop plus
            the ``default`` slot.

    Returns:
        The rendered headless code element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
    }
    children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, (list, tuple)):
            children.extend(content)
        else:
            children.append(content)
    return create_element("code", attrs, *children)
