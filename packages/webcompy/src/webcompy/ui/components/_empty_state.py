"""Themed EmptyState component rendering a fallback placeholder."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._empty_state import EmptyState as HeadlessEmptyState
from webcompy.ui.headless._empty_state import EmptyStateProps as HeadlessEmptyStateProps

__all__ = ["EmptyState", "EmptyStateProps", "ThemedEmptyStateProps"]


class ThemedEmptyStateProps(TypedDict, total=False):
    """Props accepted by the themed ``EmptyState`` component."""

    title: str | SignalBase[Any]
    description: str | SignalBase[Any]
    cls: ClassValue
    cls_icon: ClassValue
    cls_title: ClassValue
    cls_description: ClassValue
    cls_action: ClassValue


EmptyStateProps = ThemedEmptyStateProps

_FRAMEWORK_CLASS = "webcompy-empty-state"
_ICON_CLASS = "webcompy-empty-state-icon"
_TITLE_CLASS = "webcompy-empty-state-title"
_DESCRIPTION_CLASS = "webcompy-empty-state-description"
_ACTION_CLASS = "webcompy-empty-state-action"


@define_component(custom_element_name="webcompy-empty-state")
def EmptyState(context: ComponentContext[ThemedEmptyStateProps]) -> Any:
    """Render a themed empty-state placeholder with icon, text, and action areas.

    Composes the headless ``EmptyState`` with the default
    ``webcompy-empty-state`` classes whose token-based rules live in
    the shipped primitives stylesheet. Slot rendering and the
    title/description prop fallbacks follow the headless component
    contract; user classes are appended after the themed defaults.

    Args:
        context: Component context carrying the empty-state props plus
            the ``cls``, ``cls_icon``, ``cls_title``,
            ``cls_description``, and ``cls_action`` props and the
            ``icon``, ``title``, ``description``, and ``action`` slots.

    Returns:
        The rendered themed empty-state element.

    Raises:
        TypeError: When a legacy ``class_name``/``class_*`` prop is given.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessEmptyStateProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_icon": cls_attr(_ICON_CLASS, props.get("cls_icon", None)),
        "cls_title": cls_attr(_TITLE_CLASS, props.get("cls_title", None)),
        "cls_description": cls_attr(_DESCRIPTION_CLASS, props.get("cls_description", None)),
        "cls_action": cls_attr(_ACTION_CLASS, props.get("cls_action", None)),
    }
    if props.get("title") is not None:
        headless_props["title"] = props["title"]
    if props.get("description") is not None:
        headless_props["description"] = props["description"]
    slots: dict[str, Any] = {}
    for name in ("icon", "title", "description", "action"):
        content = context.slots(name, fallback=lambda: None)
        if content is not None:
            slots[name] = lambda c=content: c
    return HeadlessEmptyState(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
