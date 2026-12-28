"""Themed DownloadButton component composing the headless DownloadButton with token styling."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._download_button import DownloadButton as HeadlessDownloadButton
from webcompy.ui.headless._download_button import DownloadButtonProps as HeadlessDownloadButtonProps

__all__ = ["DownloadButton", "DownloadButtonProps", "ThemedDownloadButtonProps"]


class ThemedDownloadButtonProps(TypedDict, total=False):
    """Props accepted by the themed ``DownloadButton`` component."""

    data: str | bytes | Callable[[], str | bytes]
    filename: str
    mime_type: str
    disabled: bool | SignalBase[bool]
    cls: ClassValue
    cls_label: ClassValue


DownloadButtonProps = ThemedDownloadButtonProps

_FRAMEWORK_CLASS = "webcompy-download-button"
_LABEL_CLASS = "webcompy-download-button-label"


@define_component(custom_element_name="webcompy-download-button")
def DownloadButton(context: ComponentContext[ThemedDownloadButtonProps]) -> Any:
    """Render a themed button that downloads a payload on click.

    Composes the headless ``DownloadButton`` with the default
    ``webcompy-download-button`` class and label class. User classes
    are appended after the themed defaults. Callable evaluation, MIME
    type defaults, and dispatch follow the headless component
    contract. The ``default`` slot supplies the button label.

    Args:
        context: Component context carrying the download props plus
            the ``cls`` and ``cls_label`` props and the ``default``
            slot.

    Returns:
        The rendered themed download button element.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_*`` prop is present.
        ValueError: If ``filename`` is missing or blank.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    filename = props.get("filename")
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("filename must be a non-blank string")
    headless_props: HeadlessDownloadButtonProps = {
        "filename": filename,
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_label": cls_attr(_LABEL_CLASS, props.get("cls_label", None)),
    }
    if props.get("data") is not None:
        headless_props["data"] = props["data"]
    if props.get("mime_type") is not None:
        headless_props["mime_type"] = props["mime_type"]
    if props.get("disabled") is not None:
        headless_props["disabled"] = props["disabled"]
    content = context.slots("default", fallback=lambda: None)
    slots: dict[str, Any] = {}
    if content is not None:
        slots["default"] = lambda c=content: c
    return HeadlessDownloadButton(headless_props, slots=slots)
