"""Themed FileInput component composing the headless FileInput."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.files._local_file import LocalFile
from webcompy.forms._field import Field
from webcompy.signal import Signal
from webcompy.ui.headless._file_input import FileInput as HeadlessFileInput
from webcompy.ui.headless._file_input import FileInputProps as HeadlessFileInputProps
from webcompy.ui.headless._form_utils import join_classes


class FileInputProps(TypedDict, total=False):
    """Props for the themed ``FileInput`` component."""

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
    button_label: str
    clear_label: str
    id: str
    name: str
    aria_label: str
    class_name: str
    class_trigger: str
    class_button: str
    class_file_list: str
    class_clear_button: str


@define_component(custom_element_name="webcompy-file-input")
def FileInput(context: ComponentContext[FileInputProps]) -> Any:
    """Render a themed file input control.

    Composes the headless ``FileInput`` and supplies token-based default
    classes; all binding, User Activation, ``accept`` filtering, reset,
    and accessibility behavior is inherited from the headless component.
    User class props are appended after the themed defaults.

    Args:
        context: Component context carrying the file input props.

    Returns:
        The rendered themed file input element.

    """
    props = context.props or {}
    headless_props: HeadlessFileInputProps = {
        "accept": props.get("accept", ""),
        "multiple": props.get("multiple", False),
        "disabled": props.get("disabled", False),
        "required": props.get("required", False),
        "clearable": props.get("clearable", True),
        "placeholder": props.get("placeholder", "No file selected"),
        "button_label": props.get("button_label", ""),
        "clear_label": props.get("clear_label", "Clear"),
        "id": props.get("id", ""),
        "name": props.get("name", ""),
        "aria_label": props.get("aria_label", ""),
        "class_name": join_classes("webcompy-file-input", props.get("class_name", "")),
        "class_trigger": join_classes("webcompy-file-input-trigger", props.get("class_trigger", "")),
        "class_button": join_classes("webcompy-file-input-button", props.get("class_button", "")),
        "class_file_list": join_classes("webcompy-file-input-files", props.get("class_file_list", "")),
        "class_clear_button": join_classes("webcompy-file-input-clear", props.get("class_clear_button", "")),
    }
    if (field := props.get("field")) is not None:
        headless_props["field"] = field
    if (value := props.get("value")) is not None:
        headless_props["value"] = value
    if (on_change := props.get("on_change")) is not None:
        headless_props["on_change"] = on_change
    if (on_reject := props.get("on_reject")) is not None:
        headless_props["on_reject"] = on_reject
    return HeadlessFileInput(headless_props)  # type: ignore[call-arg]
