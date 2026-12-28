"""Themed Code component composing the headless Code with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._code import Code as HeadlessCode
from webcompy.ui.headless._code import CodeProps as HeadlessCodeProps

__all__ = ["Code", "CodeProps", "ThemedCodeProps"]


class ThemedCodeProps(TypedDict, total=False):
    """Props accepted by the themed ``Code`` component."""

    cls: ClassValue


CodeProps = ThemedCodeProps


@define_component(custom_element_name="webcompy-code")
def Code(context: ComponentContext[ThemedCodeProps]) -> Any:
    """Render themed inline code content.

    Composes the headless ``Code`` with the default ``webcompy-code``
    class. User classes are appended after the themed defaults. The
    ``default`` slot supplies the inline code content.

    Args:
        context: Component context carrying the ``cls`` prop plus
            the ``default`` slot.

    Returns:
        The rendered themed code element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessCodeProps = {
        "cls": cls_attr("webcompy-code", props.get("cls", None)),
    }
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessCode(headless_props, slots=slots)
