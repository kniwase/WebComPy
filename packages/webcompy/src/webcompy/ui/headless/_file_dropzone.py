"""Headless FileDropzone control with drag-depth tracking and native picker parity."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.elements import DOMEvent, create_element, noderef, switch
from webcompy.elements.types._refference import DomNodeRef
from webcompy.events import use_document_event
from webcompy.files._local_file import LocalFile
from webcompy.forms._field import Field
from webcompy.signal import Signal, SignalBase, effect, use_computed, use_state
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

_FRAMEWORK_CLASS = "webcompy-headless-file-dropzone"
_DROPZONE_CLASS = "webcompy-headless-file-dropzone-surface"
_PROMPT_CLASS = "webcompy-headless-file-dropzone-prompt"
_HINT_CLASS = "webcompy-headless-file-dropzone-hint"
_FILE_LIST_CLASS = "webcompy-headless-file-dropzone-files"
_CLEAR_CLASS = "webcompy-headless-file-dropzone-clear"
_SR_ONLY_CLASS = "webcompy-sr-only"


class FileDropzoneProps(TypedDict, total=False):
    """Props for the headless ``FileDropzone`` component."""

    field: Field[list[LocalFile]]
    value: list[LocalFile] | Signal[list[LocalFile]]
    on_change: Callable[[list[LocalFile]], None]
    on_reject: Callable[[list[LocalFile]], None]
    accept: str
    multiple: bool
    disabled: bool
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
    class_file_list: str
    class_clear_button: str


@define_component(custom_element_name="headless-file-dropzone")
def FileDropzone(context: ComponentContext[FileDropzoneProps]) -> Any:
    """Render an accessible drag-and-drop and click/keyboard file dropzone.

    Tracks nested ``dragenter`` / ``dragleave`` balance via ``drag_depth``
    to prevent child-crossing flicker, ignores non-file drags using
    ``FilePort.has_file_payload``, filters both ``@change`` and ``@drop``
    against ``accept`` via ``matches_accept``, and preserves browser User
    Activation using a native ``<label for>`` paired with a visually hidden
    ``<input type="file">``.

    Args:
        context: Component context carrying dropzone props and optional
            default slot content.

    Returns:
        The rendered headless file dropzone element.

    Raises:
        WebComPyException: When both ``field`` and ``value`` are supplied.

    """
    props = context.props or {}
    ctx = form_field_context()
    bind = resolve_file_bind_target(props, "FileDropzone")
    control_id = resolve_file_control_id(props, ctx, "file-dropzone", context)

    accept = props.get("accept", "")
    multiple = bool(props.get("multiple", False))
    disabled_raw = props.get("disabled", False)
    required = bool(props.get("required", False))
    clearable = bool(props.get("clearable", True))
    placeholder = props.get("placeholder", "Drop files here or click to browse")
    hint = props.get("hint", "")
    clear_label = props.get("clear_label", "Clear")
    on_reject = props.get("on_reject")

    is_disabled_signal = isinstance(disabled_raw, SignalBase)

    def _is_disabled() -> bool:
        if is_disabled_signal:
            return bool(cast("Signal[bool]", disabled_raw).value)
        return bool(disabled_raw)

    drag_depth = use_state(lambda: 0)
    data_dragging = use_computed(lambda: "true" if drag_depth.value > 0 else False)

    if is_disabled_signal:
        disabled_sig = cast("Signal[bool]", disabled_raw)

        def _reset_when_disabled() -> None:
            if disabled_sig.value and drag_depth.value > 0:
                drag_depth.value = 0

        effect(_reset_when_disabled)

    def _reset_drag_depth(_ev: Any = None) -> None:
        if drag_depth.value > 0:
            drag_depth.value = 0

    use_document_event("dragend", _reset_drag_depth)
    use_document_event("drop", _reset_drag_depth)
    _register_before_destroy_chained(_reset_drag_depth)

    state, has_files, data_disabled = file_control_state(bind.field, ctx, bind.signal, disabled_raw)
    input_ref = DomNodeRef()
    watch_empty_reset(bind, input_ref)

    def _on_change(ev: DOMEvent) -> None:
        if _is_disabled():
            return
        file_port = resolve_file_port()
        raw = file_port.extract_files(ev) if file_port is not None else []
        accepted = partition_files_by_accept(raw, accept, multiple=multiple, on_reject=on_reject)
        apply_file_selection(bind, accepted)
        clear_input_element_value(input_ref)

    def _on_blur(_ev: DOMEvent) -> None:
        if bind.field is not None:
            bind.field.touched.value = True

    def _on_dragenter(ev: DOMEvent) -> None:
        if _is_disabled():
            return
        file_port = resolve_file_port()
        if file_port is None or not file_port.has_file_payload(ev):
            return
        drag_depth.value += 1

    def _on_dragover(ev: DOMEvent) -> None:
        if _is_disabled():
            return
        file_port = resolve_file_port()
        if file_port is not None and file_port.has_file_payload(ev):
            with contextlib.suppress(Exception):
                ev.preventDefault()

    def _on_dragleave(_ev: DOMEvent) -> None:
        if drag_depth.value > 0:
            drag_depth.value = max(0, drag_depth.value - 1)

    def _on_drop(ev: DOMEvent) -> None:
        with contextlib.suppress(Exception):
            ev.preventDefault()
        drag_depth.value = 0
        if _is_disabled():
            return
        file_port = resolve_file_port()
        raw = file_port.extract_files(ev) if file_port is not None else []
        accepted = partition_files_by_accept(raw, accept, multiple=multiple, on_reject=on_reject)
        apply_file_selection(bind, accepted)

    def _on_keydown(ev: DOMEvent) -> None:
        if _is_disabled():
            return
        key = getattr(ev, "key", None)
        if key in ("Enter", " "):
            target = getattr(ev, "target", None)
            if target is not None and input_ref._node is not None and target is not input_ref._node:
                with contextlib.suppress(Exception):
                    ev.preventDefault()
                    input_ref.element.click()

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
        input_attrs["required"] = True
    name = props.get("name", "")
    if name:
        input_attrs["name"] = name
    aria_label = props.get("aria_label", "")
    if aria_label:
        input_attrs["aria-label"] = aria_label

    label_for = use_computed(lambda: False if _is_disabled() else control_id)
    aria_disabled = use_computed(lambda: "true" if _is_disabled() else False)
    summary = use_computed(lambda: format_file_summary(bind.signal.value, ""))
    has_summary = use_computed(lambda: len(bind.signal.value) > 0)
    show_clear = use_computed(lambda: bool(clearable and len(bind.signal.value) > 0 and not _is_disabled()))

    slot_content = context.slots("default", fallback=lambda: None)
    surface_children: list[Any] = []
    if slot_content is not None:
        if isinstance(slot_content, list):
            surface_children.extend(slot_content)
        else:
            surface_children.append(slot_content)
    else:
        surface_children.append(create_element("span", {"class": _PROMPT_CLASS}, placeholder))
        if hint:
            surface_children.append(create_element("span", {"class": _HINT_CLASS}, hint))
        surface_children.append(
            switch(
                {
                    "case": has_summary,
                    "generator": lambda: create_element(
                        "span",
                        {"class": join_classes(_FILE_LIST_CLASS, props.get("class_file_list", ""))},
                        summary,
                    ),
                }
            )
        )

    surface = create_element(
        "label",
        {
            "for": label_for,
            "aria-disabled": aria_disabled,
            "class": join_classes(_DROPZONE_CLASS, props.get("class_dropzone", "")),
            "@dragenter": _on_dragenter,
            "@dragover": _on_dragover,
            "@dragleave": _on_dragleave,
            "@drop": _on_drop,
            "@keydown": _on_keydown,
        },
        *surface_children,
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
            "data-dragging": data_dragging,
            "data-has-files": has_files,
            "data-disabled": data_disabled,
        },
        create_element("input", input_attrs),
        surface,
        clear_button,
    )


FileDropzone.scoped_style = {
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
