"""Headless FileInput control binding a native file picker to a Field or signal."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import DOMEvent, switch
from webcompy.elements.raw import create_element, noderef
from webcompy.elements.types._refference import DomNodeRef
from webcompy.files._local_file import LocalFile
from webcompy.forms._field import Field
from webcompy.signal import Signal, SignalBase, use_computed
from webcompy.ui.headless._file_utils import (
    apply_file_selection,
    clear_file_selection,
    clear_input_element_value,
    file_control_state,
    format_file_summary,
    partition_files_by_accept,
    resolve_file_bind_target,
    resolve_file_control_id,
    resolve_file_port,
    watch_empty_reset,
)
from webcompy.ui.headless._form_utils import form_field_context, join_classes

_FRAMEWORK_CLASS = "webcompy-headless-file-input"
_TRIGGER_CLASS = "webcompy-headless-file-input-trigger"
_BUTTON_CLASS = "webcompy-headless-file-input-button"
_FILE_LIST_CLASS = "webcompy-headless-file-input-files"
_CLEAR_CLASS = "webcompy-headless-file-input-clear"
_SR_ONLY_CLASS = "webcompy-sr-only"


class FileInputProps(TypedDict, total=False):
    """Props for the headless ``FileInput`` component."""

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


@define_component(custom_element_name="headless-file-input")
def FileInput(context: ComponentContext[FileInputProps]) -> Any:
    """Render an accessible file input preserving native User Activation.

    Renders a native ``<label for>`` trigger paired with a visually hidden
    ``<input type="file">`` so clicks and keyboard activation open the OS
    file picker synchronously on the main thread. Binds to ``list[LocalFile]``
    via ``field`` or ``value``/``on_change`` (supplying both raises
    ``WebComPyException``) without ``:bind``, clears the underlying input
    value after selection and on empty-list resets, and places an optional
    Clear ``<button type="button">`` outside the label. Passing a plain list
    to ``value`` seeds initial state only; pass a ``Signal`` or ``Field``
    for live updates.

    Args:
        context: Component context carrying the file input props.

    Returns:
        The rendered headless file input element.

    """
    props = context.props or {}
    ctx = form_field_context()
    control_id = resolve_file_control_id(props, ctx, "file-input", context)
    bind = resolve_file_bind_target(props, "FileInput", control_id=control_id)

    accept = props.get("accept", "")
    multiple = bool(props.get("multiple", False))
    disabled_raw = props.get("disabled", False)
    required = bool(props.get("required", False))
    clearable = bool(props.get("clearable", True))
    placeholder = props.get("placeholder", "No file selected")
    button_label = props.get("button_label") or ("Choose files" if multiple else "Choose file")
    clear_label = props.get("clear_label", "Clear")
    on_reject = props.get("on_reject")

    is_disabled_signal = isinstance(disabled_raw, SignalBase)

    def _is_disabled() -> bool:
        if is_disabled_signal:
            return bool(cast("Signal[bool]", disabled_raw).value)
        return bool(disabled_raw)

    state, has_files, data_disabled = file_control_state(bind.field, ctx, bind.signal, disabled_raw)
    input_ref = DomNodeRef()
    watch_empty_reset(bind, input_ref)

    def _on_change(ev: DOMEvent) -> None:
        if _is_disabled():
            return
        file_port = resolve_file_port()
        raw = file_port.extract_files(ev) if file_port is not None else []
        if not raw:
            clear_input_element_value(input_ref)
            return
        accepted = partition_files_by_accept(raw, accept, multiple=multiple, on_reject=on_reject)
        apply_file_selection(bind, accepted)
        clear_input_element_value(input_ref)

    def _on_blur(_ev: DOMEvent) -> None:
        if bind.field is not None:
            bind.field.touched.value = True

    input_attrs: dict[str, Any] = {
        noderef: input_ref,
        "type": "file",
        "id": control_id,
        "class": _SR_ONLY_CLASS,
        "aria-invalid": state.aria_invalid,
        "aria-describedby": state.aria_describedby,
        "@change": _on_change,
        "@blur": _on_blur,
    }
    if accept:
        input_attrs["accept"] = accept
    if multiple:
        input_attrs["multiple"] = True
    if is_disabled_signal:
        input_attrs["disabled"] = disabled_raw
    elif disabled_raw:
        input_attrs["disabled"] = True
    if required:
        input_attrs["aria-required"] = "true"
    name = props.get("name", "")
    if name:
        input_attrs["name"] = name
    aria_label = props.get("aria_label", "")
    if aria_label:
        input_attrs["aria-label"] = aria_label

    label_for = use_computed(lambda: False if _is_disabled() else control_id)
    aria_disabled = use_computed(lambda: "true" if _is_disabled() else False)
    summary = use_computed(lambda: format_file_summary(bind.signal.value, placeholder))
    show_clear = use_computed(lambda: bool(clearable and len(bind.signal.value) > 0 and not _is_disabled()))

    trigger = create_element(
        "label",
        {
            "for": label_for,
            "aria-disabled": aria_disabled,
            "class": join_classes(_TRIGGER_CLASS, props.get("class_trigger", "")),
        },
        create_element(
            "span",
            {"class": join_classes(_BUTTON_CLASS, props.get("class_button", ""))},
            button_label,
        ),
        create_element(
            "span",
            {"class": join_classes(_FILE_LIST_CLASS, props.get("class_file_list", ""))},
            summary,
        ),
    )

    clear_button = switch(
        {
            "case": show_clear,
            "generator": lambda: create_element(
                "button",
                {
                    "type": "button",
                    "class": join_classes(_CLEAR_CLASS, props.get("class_clear_button", "")),
                    "aria-label": clear_label,
                    "@click": lambda _ev: clear_file_selection(bind, input_ref),
                },
                clear_label,
            ),
        }
    )

    return create_element(
        "div",
        {
            "class": join_classes(_FRAMEWORK_CLASS, props.get("class_name", "")),
            "data-state": state.data_state,
            "data-has-files": has_files,
            "data-disabled": data_disabled,
        },
        create_element("input", input_attrs),
        trigger,
        clear_button,
    )


FileInput.scoped_style = {
    f".{_SR_ONLY_CLASS}": {
        "position": "absolute",
        "width": "1px",
        "height": "1px",
        "padding": "0",
        "margin": "-1px",
        "overflow": "hidden",
        "clip": "rect(0, 0, 0, 0)",
        "clip-path": "inset(50%)",
        "white-space": "nowrap",
        "border": "0",
    },
}
