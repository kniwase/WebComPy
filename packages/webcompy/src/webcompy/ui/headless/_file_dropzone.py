"""Headless FileDropzone control with drag-depth tracking and native picker parity."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.elements import DOMEvent, switch
from webcompy.elements.raw import create_element, noderef
from webcompy.elements.types._refference import DomNodeRef
from webcompy.files._local_file import LocalFile
from webcompy.forms._field import Field
from webcompy.ports._keys import DOM_PORT_KEY
from webcompy.signal import Signal, SignalBase, use_computed, use_state
from webcompy.signal._graph import consumer_destroy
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


@define_component(custom_element_name="headless-file-dropzone")
def FileDropzone(context: ComponentContext[FileDropzoneProps]) -> Any:
    """Render an accessible drag-and-drop and click/keyboard file dropzone.

    Tracks nested ``dragenter`` / ``dragleave`` balance via ``drag_depth``
    to prevent child-crossing flicker, ignores non-file drags using
    ``FilePort.has_file_payload``, filters both ``@change`` and ``@drop``
    against ``accept`` via ``matches_accept``, and preserves browser User
    Activation using a native ``<label for>`` paired with a visually hidden
    ``<input type="file">``. Providing a ``default`` slot replaces the
    built-in prompt, hint, and file summary. Passing a plain list to
    ``value`` seeds initial state only; pass a ``Signal`` or ``Field`` for
    live updates. Supplying both ``field`` and ``value`` raises
    ``WebComPyException``.

    Args:
        context: Component context carrying dropzone props and optional
            default slot content.

    Returns:
        The rendered headless file dropzone element.

    """
    props = context.props or {}
    ctx = form_field_context()
    control_id = resolve_file_control_id(props, ctx, "file-dropzone", context)
    bind = resolve_file_bind_target(props, "FileDropzone", control_id=control_id)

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

    drag_depth = use_state(f"file-drag-depth:{control_id}", lambda: 0)
    data_dragging = use_computed(lambda: "true" if (not _is_disabled() and drag_depth.value > 0) else False)
    cleanups: list[Callable[[], None]] = []

    def _reset_drag_depth(_ev: Any = None) -> None:
        if drag_depth.value > 0:
            drag_depth.value = 0

    if is_disabled_signal:
        disabled_sig = cast("Signal[bool]", disabled_raw)
        disabled_consumer = disabled_sig.on_after_updating(lambda val: _reset_drag_depth() if val else None)
        cleanups.append(lambda: consumer_destroy(disabled_consumer))

    dom_port = inject(DOM_PORT_KEY, default=None)
    if dom_port is not None and not getattr(dom_port, "noop", False):
        cleanups.append(dom_port.add_document_event_listener("dragend", _reset_drag_depth))
        cleanups.append(dom_port.add_document_event_listener("drop", _reset_drag_depth))

    def _on_destroy() -> None:
        _reset_drag_depth()
        while cleanups:
            fn = cleanups.pop()
            with contextlib.suppress(Exception):
                fn()

    _register_before_destroy_chained(_on_destroy)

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

    def _on_dragenter(ev: DOMEvent) -> None:
        if _is_disabled():
            return
        file_port = resolve_file_port()
        if file_port is None or not file_port.has_file_payload(ev):
            return
        drag_depth.value += 1

    def _on_dragover(ev: DOMEvent) -> None:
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
        if not raw:
            return
        accepted = partition_files_by_accept(raw, accept, multiple=multiple, on_reject=on_reject)
        apply_file_selection(bind, accepted)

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
        surface_children.append(
            create_element(
                "span",
                {"class": join_classes(_PROMPT_CLASS, props.get("class_prompt", ""))},
                placeholder,
            )
        )
        if hint:
            surface_children.append(
                create_element(
                    "span",
                    {"class": join_classes(_HINT_CLASS, props.get("class_hint", ""))},
                    hint,
                )
            )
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

    def _on_root_drop(ev: DOMEvent) -> None:
        with contextlib.suppress(Exception):
            ev.preventDefault()
        drag_depth.value = 0

    return create_element(
        "div",
        {
            "class": join_classes(_FRAMEWORK_CLASS, props.get("class_name", "")),
            "data-state": state.data_state,
            "data-dragging": data_dragging,
            "data-has-files": has_files,
            "data-disabled": data_disabled,
            "@dragover": _on_dragover,
            "@drop": _on_root_drop,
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
