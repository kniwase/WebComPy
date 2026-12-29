"""Headless DownloadButton component delegating downloads to the download port."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element, event
from webcompy.files._helpers import download_bytes, download_text
from webcompy.signal import use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["DownloadButton", "DownloadButtonProps"]


class DownloadButtonProps(TypedDict, total=False):
    """Props accepted by the headless ``DownloadButton`` component."""

    data: str | bytes | Callable[[], str | bytes]
    filename: str
    mime_type: str
    disabled: bool | SignalBase[bool]
    cls: ClassValue
    cls_label: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-download-button"
_LABEL_CLASS = "webcompy-headless-download-button-label"


def _read_bool(raw: Any) -> bool:
    if isinstance(raw, SignalBase):
        return bool(raw.value)
    return bool(raw)


@define_component(custom_element_name="headless-download-button")
def DownloadButton(context: ComponentContext[DownloadButtonProps]) -> Any:
    """Render a button that downloads a payload on click.

    Click activation evaluates a callable ``data`` payload at click
    time, defaults the MIME type to ``text/plain;charset=utf-8`` for
    ``str`` payloads and ``application/octet-stream`` for ``bytes``
    payloads when ``mime_type`` is omitted, and dispatches through the
    client download helpers. A payload that is neither ``str`` nor
    ``bytes`` (after evaluating a callable) raises ``TypeError`` at
    click time. The ``default`` slot supplies the button label,
    wrapped in a label element targeted by ``cls_label``.

    Args:
        context: Component context carrying the download props plus
            the ``cls`` and ``cls_label`` props and the ``default``
            slot.

    Returns:
        The rendered headless download button element.

    Raises:
        ValueError: If ``filename`` is missing or blank.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    filename = props.get("filename")
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("filename must be a non-blank string")
    data_raw = props.get("data", "")
    mime_type = props.get("mime_type")
    disabled_raw = props.get("disabled", False)

    def _handle_click(_event_obj: Any = None) -> None:
        if _read_bool(disabled_raw):
            return
        payload = data_raw() if callable(data_raw) else data_raw
        if isinstance(payload, str):
            download_text(payload, filename, mime_type=mime_type or "text/plain;charset=utf-8")
        elif isinstance(payload, (bytes, bytearray, memoryview)):
            download_bytes(payload, filename, mime_type=mime_type or "application/octet-stream")
        else:
            raise TypeError(
                f"data must be str, bytes, or a callable returning str or bytes, got {type(payload).__name__}"
            )

    attrs: dict[str, Any] = {
        "type": "button",
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        event("click"): _handle_click,
    }
    if isinstance(disabled_raw, SignalBase):
        attrs["disabled"] = use_computed(lambda: bool(_read_bool(disabled_raw)))
    elif _read_bool(disabled_raw):
        attrs["disabled"] = True

    label_children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, (list, tuple)):
            label_children.extend(content)
        else:
            label_children.append(content)
    label = create_element(
        "span",
        {"class": cls_attr(_LABEL_CLASS, props.get("cls_label", None))},
        *label_children,
    )
    return create_element("button", attrs, label)
