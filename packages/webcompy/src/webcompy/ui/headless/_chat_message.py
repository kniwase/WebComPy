"""Headless ChatMessage component rendering a single conversational message."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue, switch
from webcompy.elements.raw import create_element
from webcompy.signal import use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._markdown import Markdown as HeadlessMarkdown
from webcompy.ui.headless._url_utils import sanitize_safe_url

__all__ = ["ChatMessage", "ChatMessageProps"]


class ChatMessageProps(TypedDict, total=False):
    """Props accepted by the headless ``ChatMessage`` component."""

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


_ROOT_CLASS = "webcompy-headless-chat-message"
_AVATAR_CLASS = "webcompy-headless-chat-message-avatar"
_BODY_CLASS = "webcompy-headless-chat-message-body"
_HEADER_CLASS = "webcompy-headless-chat-message-header"
_CONTENT_CLASS = "webcompy-headless-chat-message-content"
_TIMESTAMP_CLASS = "webcompy-headless-chat-message-timestamp"
_STREAMING_CLASS = "webcompy-headless-chat-message-streaming"

_MISSING: Any = object()


def _unwrap(raw: Any, default: Any = None) -> Any:
    """Return the current value of ``raw``, unwrapping signals.

    Args:
        raw: Plain value or ``SignalBase`` to read.
        default: Value returned when the unwrapped value is ``None``.

    Returns:
        The unwrapped value, or ``default`` when it is ``None``.

    """
    value = raw.value if isinstance(raw, SignalBase) else raw
    return default if value is None else value


def _read_text(raw: Any, default: str = "") -> str:
    """Read a text prop as a display string.

    Args:
        raw: Plain value or ``SignalBase`` holding the text.
        default: Text used when the unwrapped value is ``None``.

    Returns:
        The text string.

    """
    value = _unwrap(raw, None)
    return default if value is None else str(value)


def _read_bool(raw: Any) -> bool:
    """Read a boolean prop, unwrapping signals.

    Args:
        raw: Plain value or ``SignalBase`` holding the flag.

    Returns:
        The truthiness of the unwrapped value.

    """
    return bool(_unwrap(raw, False))


@define_component(custom_element_name="headless-chat-message")
def ChatMessage(context: ComponentContext[ChatMessageProps]) -> Any:
    """Render a single role-scoped conversational message bubble.

    Unsafe avatar schemes are omitted entirely rather than rendered.
    Raw text content renders strictly as a text node, Markdown content
    delegates to the sanitized headless Markdown component, and default
    slot content renders directly. Legacy ``class_name``/``class_*``
    props raise ``TypeError``.

    Args:
        context: Component context carrying the chat message props plus
            the ``cls``, ``cls_avatar``, ``cls_body``, ``cls_header``,
            ``cls_content``, ``cls_timestamp``, and ``cls_streaming``
            props.

    Returns:
        The rendered headless chat message element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    avatar_raw = props.get("avatar")
    avatar_alt_raw = props.get("avatar_alt")
    name_raw = props.get("name")
    timestamp_raw = props.get("timestamp")
    streaming_raw = props.get("streaming", False)
    markdown_raw = props.get("markdown", False)

    def _role_value() -> str:
        """Return the normalized message role.

        Returns:
            The role string, defaulting to ``"assistant"``.

        """
        value = _unwrap(props.get("role"), "assistant")
        text = str(value) if value else "assistant"
        return text if text in ("user", "assistant", "system") else "assistant"

    def _streaming_value() -> bool:
        """Return whether the message is streaming.

        Returns:
            The effective streaming flag.

        """
        return _read_bool(streaming_raw)

    def _safe_avatar() -> str | None:
        """Return the avatar URL only when it is safe to render.

        Returns:
            The safe URL string, or ``None`` when unsafe or absent.

        """
        return sanitize_safe_url(avatar_raw)

    def _make_avatar() -> Any:
        """Build the avatar image element.

        Returns:
            The rendered avatar image element.

        """
        return create_element(
            "img",
            {
                "src": use_computed(lambda: _safe_avatar() or ""),
                "alt": use_computed(lambda: _read_text(avatar_alt_raw)),
                "class": cls_attr(_AVATAR_CLASS, props.get("cls_avatar", None)),
            },
        )

    def _make_name() -> Any:
        """Build the sender name element.

        Returns:
            The rendered name element.

        """
        return create_element("span", {}, use_computed(lambda: _read_text(name_raw)))

    def _make_timestamp() -> Any:
        """Build the timestamp element.

        Returns:
            The rendered timestamp element.

        """
        return create_element(
            "time",
            {"class": cls_attr(_TIMESTAMP_CLASS, props.get("cls_timestamp", None))},
            use_computed(lambda: _read_text(timestamp_raw)),
        )

    def _make_streaming() -> Any:
        """Build the streaming indicator element.

        Returns:
            The rendered streaming indicator element.

        """
        return create_element(
            "span",
            {"class": cls_attr(_STREAMING_CLASS, props.get("cls_streaming", None))},
            "Streaming",
        )

    avatar_case = use_computed(lambda: _safe_avatar() is not None)
    name_case = use_computed(lambda: bool(_read_text(name_raw)))
    timestamp_case = use_computed(lambda: bool(_read_text(timestamp_raw)))
    streaming_case = use_computed(_streaming_value)

    header_el = create_element(
        "div",
        {"class": cls_attr(_HEADER_CLASS, props.get("cls_header", None))},
        switch({"case": name_case, "generator": _make_name}),
        switch({"case": timestamp_case, "generator": _make_timestamp}),
        switch({"case": streaming_case, "generator": _make_streaming}),
    )

    slot_content = context.slots("default", fallback=lambda: _MISSING)
    content_children: list[Any] = []
    if slot_content is not _MISSING:
        if slot_content is None:
            content_children = []
        elif isinstance(slot_content, (list, tuple)):
            content_children = list(slot_content)
        else:
            content_children = [slot_content]
    elif _read_bool(markdown_raw):
        content_children = [HeadlessMarkdown({"content": props.get("content")})]  # type: ignore[call-arg]
    else:
        content_children = [use_computed(lambda: _read_text(props.get("content")))]

    content_el = create_element(
        "div",
        {"class": cls_attr(_CONTENT_CLASS, props.get("cls_content", None))},
        *content_children,
    )
    body_el = create_element(
        "div",
        {"class": cls_attr(_BODY_CLASS, props.get("cls_body", None))},
        header_el,
        content_el,
    )
    root_attrs: dict[str, Any] = {
        "class": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "data-role": use_computed(_role_value),
        "data-streaming": use_computed(lambda: "true" if _streaming_value() else "false"),
    }
    return create_element(
        "article",
        root_attrs,
        switch({"case": avatar_case, "generator": _make_avatar}),
        body_el,
    )
