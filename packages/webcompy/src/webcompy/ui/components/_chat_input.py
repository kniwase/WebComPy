"""Themed ChatInput component rendering a message composer with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._chat_input import ChatInput as HeadlessChatInput
from webcompy.ui.headless._chat_input import ChatInputProps as HeadlessChatInputProps

__all__ = ["ChatInput", "ChatInputProps", "ThemedChatInputProps"]


class ThemedChatInputProps(TypedDict, total=False):
    """Props accepted by the themed ``ChatInput`` component."""

    value: str | SignalBase[str] | None
    on_change: Callable[[str], None]
    on_submit: Callable[[str], None]
    on_stop: Callable[[], None]
    streaming: bool | SignalBase[bool]
    disabled: bool | SignalBase[bool]
    placeholder: str
    rows: int
    max_rows: int
    submit_label: str
    stop_label: str
    aria_label: str
    cls: ClassValue
    cls_textarea: ClassValue
    cls_actions: ClassValue
    cls_submit: ClassValue
    cls_stop: ClassValue


ChatInputProps = ThemedChatInputProps

_ROOT_CLASS = "webcompy-chat-input"
_TEXTAREA_CLASS = "webcompy-chat-input-textarea"
_ACTIONS_CLASS = "webcompy-chat-input-actions"
_SUBMIT_CLASS = "webcompy-chat-input-submit"
_STOP_CLASS = "webcompy-chat-input-stop"


@define_component(custom_element_name="webcompy-chat-input")
def ChatInput(context: ComponentContext[ThemedChatInputProps]) -> Any:
    """Render a themed conversational message composer.

    Composes the headless ``ChatInput`` component with token-based
    default classes. Enter-to-send, IME, auto-grow, and Stop-toggle
    behavior follows the headless component contract. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the chat input props plus
            the ``cls``, ``cls_textarea``, ``cls_actions``,
            ``cls_submit``, and ``cls_stop`` props.

    Returns:
        The rendered themed chat input element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessChatInputProps = {
        "cls": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "cls_textarea": cls_attr(_TEXTAREA_CLASS, props.get("cls_textarea", None)),
        "cls_actions": cls_attr(_ACTIONS_CLASS, props.get("cls_actions", None)),
        "cls_submit": cls_attr(_SUBMIT_CLASS, props.get("cls_submit", None)),
        "cls_stop": cls_attr(_STOP_CLASS, props.get("cls_stop", None)),
    }
    if props.get("value") is not None:
        headless_props["value"] = props["value"]
    if props.get("on_change") is not None:
        headless_props["on_change"] = props["on_change"]
    if props.get("on_submit") is not None:
        headless_props["on_submit"] = props["on_submit"]
    if props.get("on_stop") is not None:
        headless_props["on_stop"] = props["on_stop"]
    if props.get("streaming") is not None:
        headless_props["streaming"] = props["streaming"]
    if props.get("disabled") is not None:
        headless_props["disabled"] = props["disabled"]
    if props.get("placeholder") is not None:
        headless_props["placeholder"] = props["placeholder"]
    if props.get("rows") is not None:
        headless_props["rows"] = props["rows"]
    if props.get("max_rows") is not None:
        headless_props["max_rows"] = props["max_rows"]
    if props.get("submit_label") is not None:
        headless_props["submit_label"] = props["submit_label"]
    if props.get("stop_label") is not None:
        headless_props["stop_label"] = props["stop_label"]
    if props.get("aria_label") is not None:
        headless_props["aria_label"] = props["aria_label"]
    return HeadlessChatInput(headless_props)  # type: ignore[call-arg]
