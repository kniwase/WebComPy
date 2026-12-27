"""Themed FileDropzone component composing the headless FileDropzone."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.files._local_file import LocalFile
from webcompy.forms._field import Field
from webcompy.signal import Signal
from webcompy.ui.headless._file_dropzone import FileDropzone as HeadlessFileDropzone
from webcompy.ui.headless._file_dropzone import FileDropzoneProps as HeadlessFileDropzoneProps
from webcompy.ui.headless._form_utils import join_classes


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
    class_name: str
    class_dropzone: str
    class_prompt: str
    class_hint: str
    class_file_list: str
    class_clear_button: str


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
        "class_name": join_classes("webcompy-file-dropzone", props.get("class_name", "")),
        "class_dropzone": join_classes("webcompy-file-dropzone-surface", props.get("class_dropzone", "")),
        "class_prompt": join_classes("webcompy-file-dropzone-prompt", props.get("class_prompt", "")),
        "class_hint": join_classes("webcompy-file-dropzone-hint", props.get("class_hint", "")),
        "class_file_list": join_classes("webcompy-file-dropzone-files", props.get("class_file_list", "")),
        "class_clear_button": join_classes("webcompy-file-dropzone-clear", props.get("class_clear_button", "")),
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
