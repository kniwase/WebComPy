"""Themed ChatThread component rendering a styled scrolling conversational log."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._chat_thread import ChatThread as HeadlessChatThread
from webcompy.ui.headless._chat_thread import ChatThreadProps as HeadlessChatThreadProps

__all__ = ["ChatThread", "ChatThreadProps", "ThemedChatThreadProps"]


class ThemedChatThreadProps(TypedDict, total=False):
    """Props accepted by the themed ``ChatThread`` component."""

    bottom_threshold: int
    aria_label: str
    jump_label: str
    auto_scroll: bool
    scroll_trigger: SignalBase[Any] | None
    cls: ClassValue
    cls_list: ClassValue
    cls_jump_button: ClassValue


ChatThreadProps = ThemedChatThreadProps

_ROOT_CLASS = "webcompy-chat-thread"
_LIST_CLASS = "webcompy-chat-thread-list"
_JUMP_BUTTON_CLASS = "webcompy-chat-thread-jump-button"

_MISSING: Any = object()


@define_component(custom_element_name="webcompy-chat-thread")
def ChatThread(context: ComponentContext[ThemedChatThreadProps]) -> Any:
    """Render a themed scrolling log region holding conversational messages.

    Composes the headless ``ChatThread`` component with token-based
    default classes and forwards the default slot. Auto-scroll,
    pin tracking, and teardown follow the headless component
    contract. Legacy ``class_name``/``class_*`` props raise
    ``TypeError``.

    Args:
        context: Component context carrying the chat thread props plus
            the ``cls``, ``cls_list``, and ``cls_jump_button`` props.

    Returns:
        The rendered themed chat thread element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessChatThreadProps = {
        "cls": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "cls_list": cls_attr(_LIST_CLASS, props.get("cls_list", None)),
        "cls_jump_button": cls_attr(_JUMP_BUTTON_CLASS, props.get("cls_jump_button", None)),
    }
    if props.get("bottom_threshold") is not None:
        headless_props["bottom_threshold"] = props["bottom_threshold"]
    if props.get("aria_label") is not None:
        headless_props["aria_label"] = props["aria_label"]
    if props.get("jump_label") is not None:
        headless_props["jump_label"] = props["jump_label"]
    if props.get("auto_scroll") is not None:
        headless_props["auto_scroll"] = props["auto_scroll"]
    if props.get("scroll_trigger") is not None:
        headless_props["scroll_trigger"] = props["scroll_trigger"]
    slot_content = context.slots("default", fallback=lambda: _MISSING)
    slots: dict[str, Any] = {}
    if slot_content is not _MISSING:
        slots["default"] = lambda c=slot_content: c
    return HeadlessChatThread(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
