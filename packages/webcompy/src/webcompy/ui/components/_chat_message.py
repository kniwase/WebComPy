"""Themed ChatMessage component rendering a conversational message with token styling."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.components._markdown import Markdown as ThemedMarkdown
from webcompy.ui.headless._chat_message import ChatMessage as HeadlessChatMessage
from webcompy.ui.headless._chat_message import ChatMessageProps as HeadlessChatMessageProps

__all__ = ["ChatMessage", "ChatMessageProps", "ThemedChatMessageProps"]


class ThemedChatMessageProps(TypedDict, total=False):
    """Props accepted by the themed ``ChatMessage`` component."""

    role: Literal["user", "assistant", "system"]
    content: str | SignalBase[str] | None
    markdown: bool
    avatar: str | SignalBase[str] | None
    avatar_alt: str
    name: str | SignalBase[str] | None
    timestamp: str | SignalBase[str] | None
    streaming: bool | SignalBase[bool]
    cls: ClassValue
    cls_avatar: ClassValue
    cls_body: ClassValue
    cls_header: ClassValue
    cls_content: ClassValue
    cls_timestamp: ClassValue
    cls_streaming: ClassValue


ChatMessageProps = ThemedChatMessageProps

_ROOT_CLASS = "webcompy-chat-message"
_AVATAR_CLASS = "webcompy-chat-message-avatar"
_BODY_CLASS = "webcompy-chat-message-body"
_HEADER_CLASS = "webcompy-chat-message-header"
_CONTENT_CLASS = "webcompy-chat-message-content"
_TIMESTAMP_CLASS = "webcompy-chat-message-timestamp"
_STREAMING_CLASS = "webcompy-chat-message-streaming"

_MISSING: Any = object()


@define_component(custom_element_name="webcompy-chat-message")
def ChatMessage(context: ComponentContext[ThemedChatMessageProps]) -> Any:
    """Render a themed role-scoped conversational message bubble.

    Composes the headless ``ChatMessage`` component with token-based
    default classes. When Markdown rendering is requested without
    slot content, the themed Markdown component renders the content
    so prose styling applies. Legacy ``class_name``/``class_*`` props
    raise ``TypeError``.

    Args:
        context: Component context carrying the chat message props plus
            the ``cls``, ``cls_avatar``, ``cls_body``, ``cls_header``,
            ``cls_content``, ``cls_timestamp``, and ``cls_streaming``
            props.

    Returns:
        The rendered themed chat message element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessChatMessageProps = {
        "cls": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "cls_avatar": cls_attr(_AVATAR_CLASS, props.get("cls_avatar", None)),
        "cls_body": cls_attr(_BODY_CLASS, props.get("cls_body", None)),
        "cls_header": cls_attr(_HEADER_CLASS, props.get("cls_header", None)),
        "cls_content": cls_attr(_CONTENT_CLASS, props.get("cls_content", None)),
        "cls_timestamp": cls_attr(_TIMESTAMP_CLASS, props.get("cls_timestamp", None)),
        "cls_streaming": cls_attr(_STREAMING_CLASS, props.get("cls_streaming", None)),
    }
    if props.get("role") is not None:
        headless_props["role"] = props["role"]
    if props.get("avatar") is not None:
        headless_props["avatar"] = props["avatar"]
    if props.get("avatar_alt") is not None:
        headless_props["avatar_alt"] = props["avatar_alt"]
    if props.get("name") is not None:
        headless_props["name"] = props["name"]
    if props.get("timestamp") is not None:
        headless_props["timestamp"] = props["timestamp"]
    if props.get("streaming") is not None:
        headless_props["streaming"] = props["streaming"]
    slot_content = context.slots("default", fallback=lambda: _MISSING)
    slots: dict[str, Any] = {}
    markdown_raw = props.get("markdown", False)
    markdown_value = markdown_raw.value if isinstance(markdown_raw, SignalBase) else markdown_raw
    if slot_content is not _MISSING:
        slots["default"] = lambda c=slot_content: c
    elif bool(markdown_value):
        content_value = props.get("content")
        slots["default"] = lambda c=content_value: ThemedMarkdown({"content": c})  # type: ignore[call-arg]
    elif props.get("content") is not None:
        headless_props["content"] = props["content"]
    return HeadlessChatMessage(headless_props, slots=slots)  # type: ignore[call-arg, arg-type]
