"""Headless ButtonGroup component grouping related buttons."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["ButtonGroup", "ButtonGroupProps"]


class ButtonGroupProps(TypedDict, total=False):
    """Props accepted by the headless ``ButtonGroup`` component."""

    aria_label: str
    cls: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-button-group"


@define_component(custom_element_name="headless-button-group")
def ButtonGroup(context: ComponentContext[ButtonGroupProps]) -> Any:
    """Render a group wrapping related buttons.

    The wrapper carries ``role="group"``. The ``aria_label`` prop
    supplies the accessible name for the group when provided, and
    the ``default`` slot supplies the grouped buttons.

    Args:
        context: Component context carrying the ``aria_label`` and
            ``cls`` props plus the ``default`` slot.

    Returns:
        The rendered headless button group element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    attrs: dict[str, Any] = {
        "role": "group",
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
    }
    aria_label = props.get("aria_label")
    if aria_label:
        attrs["aria-label"] = aria_label
    children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, (list, tuple)):
            children.extend(content)
        else:
            children.append(content)
    return create_element("div", attrs, *children)
