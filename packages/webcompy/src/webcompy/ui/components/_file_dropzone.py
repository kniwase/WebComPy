"""Themed FileDropzone component composing the headless FileDropzone."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.files._local_file import LocalFile
from webcompy.forms._field import Field
from webcompy.signal import Signal
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._file_dropzone import FileDropzone as HeadlessFileDropzone
from webcompy.ui.headless._file_dropzone import FileDropzoneProps as HeadlessFileDropzoneProps


class FileDropzoneProps(TypedDict, total=False):
    """Props for the themed ``FileDropzone`` component."""

    field: Field[list[LocalFile]]
    value: list[LocalFile] | Signal[list[LocalFile]]
    on_change: Callable[[list[LocalFile]], None]
    on_reject: Callable[[list[LocalFile]], None]
    accept: str
    multiple: bool
    disabled: bool | Signal[bool]
    required: bool
    clearable: bool
    placeholder: str
    hint: str
    clear_label: str
    id: str
    name: str
    aria_label: str
    cls: ClassValue
    cls_dropzone: ClassValue
    cls_prompt: ClassValue
    cls_hint: ClassValue
    cls_file_list: ClassValue
    cls_clear_button: ClassValue


@define_component(custom_element_name="webcompy-file-dropzone")
def FileDropzone(context: ComponentContext[FileDropzoneProps]) -> Any:
    """Render a themed file dropzone control.

    Composes the headless ``FileDropzone`` and supplies token-based
    default classes; all drag-depth tracking, ``has_file_payload``
    filtering, ``accept`` matching, User Activation preservation, reset,
    and accessibility behavior is inherited from the headless component.
    User class props are appended after the themed defaults.

    Args:
        context: Component context carrying the dropzone props and optional
            default slot content.

    Returns:
        The rendered themed file dropzone element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    slot_content = context.slots("default", fallback=lambda: None)
    headless_props: HeadlessFileDropzoneProps = {
        "accept": props.get("accept", ""),
        "multiple": props.get("multiple", False),
        "disabled": props.get("disabled", False),
        "required": props.get("required", False),
        "clearable": props.get("clearable", True),
        "placeholder": props.get("placeholder", "Drop files here or click to browse"),
        "hint": props.get("hint", ""),
        "clear_label": props.get("clear_label", "Clear"),
        "id": props.get("id", ""),
        "name": props.get("name", ""),
        "aria_label": props.get("aria_label", ""),
        "cls": cls_attr("webcompy-file-dropzone", props.get("cls", None)),
        "cls_dropzone": cls_attr("webcompy-file-dropzone-surface", props.get("cls_dropzone", None)),
        "cls_prompt": cls_attr("webcompy-file-dropzone-prompt", props.get("cls_prompt", None)),
        "cls_hint": cls_attr("webcompy-file-dropzone-hint", props.get("cls_hint", None)),
        "cls_file_list": cls_attr("webcompy-file-dropzone-files", props.get("cls_file_list", None)),
        "cls_clear_button": cls_attr("webcompy-file-dropzone-clear", props.get("cls_clear_button", None)),
    }
    if (field := props.get("field")) is not None:
        headless_props["field"] = field
    if (value := props.get("value")) is not None:
        headless_props["value"] = value
    if (on_change := props.get("on_change")) is not None:
        headless_props["on_change"] = on_change
    if (on_reject := props.get("on_reject")) is not None:
        headless_props["on_reject"] = on_reject
    slots: dict[str, Any] = {}
    if slot_content is not None:
        slots["default"] = lambda: slot_content
    return HeadlessFileDropzone(headless_props, slots=slots)  # type: ignore[call-arg]
