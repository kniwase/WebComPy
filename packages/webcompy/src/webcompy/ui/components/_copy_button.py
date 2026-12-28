"""Themed CopyButton component composing the headless CopyButton with token styling."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._copy_button import CopyButton as HeadlessCopyButton
from webcompy.ui.headless._copy_button import CopyButtonProps as HeadlessCopyButtonProps

__all__ = ["CopyButton", "CopyButtonProps", "ThemedCopyButtonProps"]


class ThemedCopyButtonProps(TypedDict, total=False):
    """Props accepted by the themed ``CopyButton`` component."""

    text: str | SignalBase[str]
    disabled: bool | SignalBase[bool]
    reset_key: Any
    cls: ClassValue
    cls_status: ClassValue


CopyButtonProps = ThemedCopyButtonProps

_FRAMEWORK_CLASS = "webcompy-copy-button"
_STATUS_CLASS = "webcompy-copy-button-status"


@define_component(custom_element_name="webcompy-copy-button")
def CopyButton(context: ComponentContext[ThemedCopyButtonProps]) -> Any:
    """Render a themed button that copies text via the clipboard port.

    Composes the headless ``CopyButton`` with the default
    ``webcompy-copy-button`` class and status class. User classes are
    appended after the themed defaults. Click activation, state
    transitions, reset behaviour, and the accessible status
    announcement follow the headless component contract. The
    ``default`` slot supplies the button label.

    Args:
        context: Component context carrying the copy props plus the
            ``cls`` and ``cls_status`` props and the ``default`` slot.

    Returns:
        The rendered themed copy button element.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_*`` prop is present.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessCopyButtonProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_status": cls_attr(_STATUS_CLASS, props.get("cls_status", None)),
    }
    if props.get("text") is not None:
        headless_props["text"] = props["text"]
    if props.get("disabled") is not None:
        headless_props["disabled"] = props["disabled"]
    if props.get("reset_key") is not None:
        headless_props["reset_key"] = props["reset_key"]
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessCopyButton(headless_props, slots=slots)
