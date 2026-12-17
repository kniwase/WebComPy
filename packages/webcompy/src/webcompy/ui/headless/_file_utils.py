"""Shared binding, accept-filtering, and reset helpers for headless file controls."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, cast

from webcompy.components import ComponentContext
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.elements.types._refference import DomNodeRef
from webcompy.exception import WebComPyException
from webcompy.files._helpers import matches_accept
from webcompy.files._local_file import LocalFile
from webcompy.forms._field import Field
from webcompy.ports._file import FilePort
from webcompy.ports._keys import FILE_PORT_KEY
from webcompy.signal import Computed, Signal, SignalBase, use_computed, use_state
from webcompy.signal._graph import consumer_destroy
from webcompy.ui.headless._dom_id import component_dom_id
from webcompy.ui.headless._form_field_context import FormFieldContext
from webcompy.ui.headless._form_utils import ControlState, control_state


@dataclass(frozen=True)
class FileBindSpec:
    """Resolved ``list[LocalFile]`` binding target for a file control.

    Attributes:
        field: Bound ``Field`` in field mode, or ``None`` in raw/unbound mode.
        signal: Reactive ``Signal`` holding the current ``list[LocalFile]``.
        on_change: Optional change callback invoked after selection or clear.

    """

    field: Field[list[LocalFile]] | None
    signal: Signal[list[LocalFile]]
    on_change: Callable[[list[LocalFile]], None] | None


def resolve_file_bind_target(
    props: Mapping[str, Any],
    control: str,
    *,
    control_id: str = "",
) -> FileBindSpec:
    """Resolve ``field`` or ``value`` / ``on_change`` binding for a file control.

    Args:
        props: Component props mapping.
        control: Control display name used in error messages.
        control_id: Optional per-instance identifier used to key local state.

    Returns:
        The resolved :class:`FileBindSpec` backed by a ``list[LocalFile]`` signal.

    Raises:
        WebComPyException: When both ``field`` and ``value`` are supplied.

    """
    field = props.get("field")
    value = props.get("value")
    on_change = props.get("on_change")
    if field is not None and value is not None:
        raise WebComPyException(f"{control} accepts either 'field' or 'value'/'on_change', not both")
    if field is not None:
        return FileBindSpec(field=field, signal=field.value, on_change=on_change)
    state_key = f"file-value:{control_id}" if control_id else ""
    if value is not None:
        if isinstance(value, SignalBase):
            signal = cast("Signal[list[LocalFile]]", value)
            return FileBindSpec(field=None, signal=signal, on_change=on_change)
        seed = list(value)
        if not props.get("multiple", False) and seed:
            seed = seed[:1]
        if seed:
            return FileBindSpec(field=None, signal=Signal(seed), on_change=on_change)
        signal = use_state(state_key, lambda: []) if state_key else use_state(lambda: [])
        return FileBindSpec(field=None, signal=signal, on_change=on_change)
    signal = use_state(state_key, lambda: []) if state_key else use_state(lambda: [])
    return FileBindSpec(field=None, signal=signal, on_change=on_change)


def resolve_file_control_id(
    props: Mapping[str, Any],
    ctx: FormFieldContext | None,
    kind: str,
    context: ComponentContext[Any],
) -> str:
    """Resolve a hydration-stable DOM id for the hidden native file input.

    Args:
        props: Component props mapping.
        ctx: Surrounding ``FormFieldContext``, if any.
        kind: Fallback id prefix passed to :func:`component_dom_id`.
        context: Component context used for fallback id generation.

    Returns:
        The resolved DOM id string.

    """
    explicit = props.get("id", "")
    if explicit:
        return str(explicit)
    if ctx is not None:
        return ctx.control_id
    return component_dom_id(kind, context)


def resolve_file_port() -> FilePort | None:
    """Return the active non-noop :class:`FilePort`, or ``None`` on server/SSR.

    Returns:
        The injected ``FilePort`` when available and active, else ``None``.

    """
    port = inject(FILE_PORT_KEY, default=None)
    if port is None or port.noop:
        return None
    return port


def partition_files_by_accept(
    files: list[LocalFile],
    accept: str,
    *,
    multiple: bool,
    on_reject: Callable[[list[LocalFile]], None] | None,
) -> list[LocalFile]:
    """Filter extracted files against ``accept`` and normalize ``multiple``.

    Args:
        files: Extracted ``LocalFile`` objects.
        accept: HTML ``accept`` specifier string (empty matches all).
        multiple: Whether multiple files are permitted.
        on_reject: Optional callback invoked with rejected files.

    Returns:
        Accepted files, truncated to at most one element when ``multiple`` is ``False``.

    """
    if accept and accept.strip():
        accepted: list[LocalFile] = []
        rejected: list[LocalFile] = []
        for file in files:
            if matches_accept(file, accept):
                accepted.append(file)
            else:
                rejected.append(file)
    else:
        accepted = list(files)
        rejected = []

    if rejected and on_reject is not None:
        on_reject(rejected)

    if not multiple and accepted:
        return accepted[:1]
    return accepted


def clear_input_element_value(input_ref: DomNodeRef) -> None:
    """Reset the underlying ``<input type="file">`` DOM ``value`` to ``""``.

    Args:
        input_ref: Reference to the hidden native file input element.

    """
    with contextlib.suppress(Exception):
        input_ref.element.value = ""


def apply_file_selection(bind: FileBindSpec, accepted: list[LocalFile]) -> None:
    """Write accepted files to the bound state or mark a rejected touch.

    Args:
        bind: Resolved binding specification.
        accepted: Accepted ``LocalFile`` list after filtering.

    """
    if not accepted:
        if bind.field is not None:
            bind.field.touched.value = True
        return
    bind.signal.value = accepted
    if bind.field is not None:
        bind.field.dirty.value = True
        bind.field.touched.value = True
    if bind.on_change is not None:
        bind.on_change(accepted)


def clear_file_selection(bind: FileBindSpec, input_ref: DomNodeRef) -> None:
    """Clear selected files to ``[]`` and reset the native input element.

    Args:
        bind: Resolved binding specification.
        input_ref: Reference to the hidden native file input element.

    """
    bind.signal.value = []
    if bind.field is not None:
        bind.field.dirty.value = True
        bind.field.touched.value = True
    if bind.on_change is not None:
        bind.on_change([])
    clear_input_element_value(input_ref)


def watch_empty_reset(bind: FileBindSpec, input_ref: DomNodeRef) -> None:
    """Keep the native file input ``value`` cleared whenever the bound list is empty.

    Args:
        bind: Resolved binding specification.
        input_ref: Reference to the hidden native file input element.

    """

    def _on_update(files: list[LocalFile]) -> None:
        if not files:
            clear_input_element_value(input_ref)

    consumer = bind.signal.on_after_updating(_on_update)
    _register_before_destroy_chained(lambda: consumer_destroy(consumer))


def file_control_state(
    field: Field[list[LocalFile]] | None,
    ctx: FormFieldContext | None,
    files_signal: Signal[list[LocalFile]],
    disabled: bool | Signal[bool],
) -> tuple[ControlState, Computed[Any], Any]:
    """Build reactive state attributes for file controls.

    Args:
        field: Bound ``Field`` or ``None``.
        ctx: Surrounding ``FormFieldContext`` or ``None``.
        files_signal: Reactive file list signal.
        disabled: Static or reactive disabled flag.

    Returns:
        Tuple of ``(ControlState, data_has_files, data_disabled)``.

    """
    state = control_state(field, ctx)
    has_files = use_computed(lambda: "true" if len(files_signal.value) > 0 else False)
    if isinstance(disabled, SignalBase):
        disabled_sig = cast("Signal[bool]", disabled)
        data_disabled: Any = use_computed(lambda: "true" if disabled_sig.value else False)
    else:
        data_disabled = "true" if disabled else False
    return state, has_files, data_disabled


def format_file_summary(files: list[LocalFile], placeholder: str) -> str:
    """Format a concise summary string for the currently selected files.

    Args:
        files: Currently selected ``LocalFile`` list.
        placeholder: Fallback text when ``files`` is empty.

    Returns:
        Placeholder text, single filename, or ``"<N> files selected"``.

    """
    if not files:
        return placeholder
    if len(files) == 1:
        return files[0].name
    return f"{len(files)} files selected"
