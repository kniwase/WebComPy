"""Headless ChatInput component rendering a conversational message composer."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any, TypedDict

import webcompy.utils._environment as _environment_module
from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.elements import ClassValue, switch
from webcompy.elements.raw import create_element, event
from webcompy.ports._keys import DOM_PORT_KEY
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._dom_id import component_dom_id

__all__ = ["ChatInput", "ChatInputProps"]


class ChatInputProps(TypedDict, total=False):
    """Props accepted by the headless ``ChatInput`` component."""

    value: str | SignalBase[str] | None
    on_change: Callable[[str], None]
    on_submit: Callable[[str], None]
    on_stop: Callable[[], None]
    streaming: bool | SignalBase[bool]
    disabled: bool | SignalBase[bool]
    placeholder: str
    rows: int
    max_rows: int
    submit_label: str
    stop_label: str
    aria_label: str
    cls: ClassValue
    cls_textarea: ClassValue
    cls_actions: ClassValue
    cls_submit: ClassValue
    cls_stop: ClassValue


_ROOT_CLASS = "webcompy-headless-chat-input"
_TEXTAREA_CLASS = "webcompy-headless-chat-input-textarea"
_ACTIONS_CLASS = "webcompy-headless-chat-input-actions"
_SUBMIT_CLASS = "webcompy-headless-chat-input-submit"
_STOP_CLASS = "webcompy-headless-chat-input-stop"


def _unwrap(raw: Any, default: Any = None) -> Any:
    """Return the current value of ``raw``, unwrapping signals.

    Args:
        raw: Plain value or ``SignalBase`` to read.
        default: Value returned when the unwrapped value is ``None``.

    Returns:
        The unwrapped value, or ``default`` when it is ``None``.

    """
    value = raw.value if isinstance(raw, SignalBase) else raw
    return default if value is None else value


def _read_bool(raw: Any) -> bool:
    """Read a boolean prop, unwrapping signals.

    Args:
        raw: Plain value or ``SignalBase`` holding the flag.

    Returns:
        The truthiness of the unwrapped value.

    """
    return bool(_unwrap(raw, False))


def _to_int(raw: Any, default: int) -> int:
    """Convert ``raw`` to an integer row count.

    Args:
        raw: Plain value or ``SignalBase`` holding the number.
        default: Fallback used when conversion fails.

    Returns:
        The integer row count.

    """
    value = _unwrap(raw, None)
    if isinstance(value, bool):
        return default
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        try:
            return int(float(value))  # type: ignore[arg-type]
        except (TypeError, ValueError, OverflowError):
            return default


def _ev_get(event_obj: Any, name: str, default: Any = None) -> Any:
    """Read ``name`` from an event object or mapping payload.

    Args:
        event_obj: DOM event or mapping carrying event fields.
        name: Field name to read.
        default: Value used when the field is absent.

    Returns:
        The field value, or ``default`` when absent.

    """
    if isinstance(event_obj, dict):
        return event_obj.get(name, default)
    return getattr(event_obj, name, default)


def _target_of(event_obj: Any) -> Any:
    """Return the event target element.

    Args:
        event_obj: DOM event or mapping carrying a target.

    Returns:
        The target element, or ``None`` when absent.

    """
    target = _ev_get(event_obj, "target", None)
    return target


def _prevent(event_obj: Any) -> None:
    """Prevent the default action of ``event_obj`` when supported.

    Args:
        event_obj: DOM event or mapping to prevent.

    """
    fn = _ev_get(event_obj, "preventDefault", None)
    if callable(fn):
        with contextlib.suppress(Exception):
            fn()


@define_component(custom_element_name="headless-chat-input")
def ChatInput(context: ComponentContext[ChatInputProps]) -> Any:
    """Render a conversational message composer with a textarea and actions.

    Enter submits trimmed non-empty text while idle, Shift+Enter
    inserts a newline, and Enter is suppressed during IME
    composition, while streaming, or while disabled. The textarea
    auto-grows in a live client up to ``max_rows`` and keeps fixed
    rows without inline height during server rendering. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the chat input props plus
            the ``cls``, ``cls_textarea``, ``cls_actions``,
            ``cls_submit``, and ``cls_stop`` props.

    Returns:
        The rendered headless chat input element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    on_change = props.get("on_change")
    on_submit = props.get("on_submit")
    on_stop = props.get("on_stop")
    streaming_raw = props.get("streaming", False)
    disabled_raw = props.get("disabled", False)
    textarea_id = component_dom_id("chat-input-textarea", context)

    value_raw = props.get("value")
    external_value: Any = value_raw if isinstance(value_raw, SignalBase) else None
    internal_value: Any = None
    if external_value is None:
        initial_value = "" if value_raw is None else str(_unwrap(value_raw, "") or "")
        internal_value = use_state(lambda value=initial_value: value)

    composing: list[bool] = [False]
    textarea_ref: list[Any] = [None]

    try:
        setup_dom = inject(DOM_PORT_KEY, default=None)
    except Exception:
        setup_dom = None

    def _is_streaming() -> bool:
        """Return whether the composer is in streaming mode.

        Returns:
            The effective streaming flag.

        """
        return _read_bool(streaming_raw)

    def _is_disabled() -> bool:
        """Return whether the composer is disabled.

        Returns:
            The effective disabled flag.

        """
        return _read_bool(disabled_raw)

    def _base_rows() -> int:
        """Return the base textarea row count.

        Returns:
            The base row count, at least ``1``.

        """
        return max(1, _to_int(props.get("rows", 1), 1))

    def _max_rows() -> int:
        """Return the maximum textarea row count.

        Returns:
            The maximum row count, clamped to at least the base rows.

        """
        return max(_base_rows(), _to_int(props.get("max_rows", 6), 6))

    def _current_value() -> str:
        """Return the current composer text.

        Returns:
            The current text value.

        """
        if external_value is not None:
            raw = external_value.value
        elif internal_value is not None:
            raw = internal_value.value
        else:
            raw = value_raw
        return "" if raw is None else str(raw)

    def _store_value(new_value: str) -> None:
        """Store ``new_value`` without invoking callbacks.

        Args:
            new_value: Text to store.

        """
        if external_value is not None:
            with contextlib.suppress(Exception):
                external_value.value = new_value
        elif internal_value is not None:
            internal_value.value = new_value

    def _line_count(text: str) -> int:
        """Count lines in ``text``.

        Args:
            text: Text whose lines are counted.

        Returns:
            The line count, where empty text counts as one line.

        """
        return len(text.replace("\r\n", "\n").split("\n"))

    def _desired_rows() -> int:
        """Return the auto-grown row count for the current text.

        Returns:
            The row count capped at ``max_rows``.

        """
        lines = _line_count(_current_value())
        return min(_max_rows(), max(_base_rows(), lines))

    def _resolve_textarea() -> Any:
        """Resolve the rendered textarea DOM node.

        Returns:
            The textarea node, or ``None`` when unavailable.

        """
        dom = setup_dom
        if dom is None:
            try:
                dom = inject(DOM_PORT_KEY, default=None)
            except Exception:
                dom = None
        if dom is not None:
            try:
                node = dom.get_element_by_id(textarea_id)
            except Exception:
                node = None
            if node is not None:
                return node
        ref = textarea_ref[0]
        getter = getattr(ref, "_get_existing_node", None)
        if callable(getter):
            try:
                node = getter()
            except Exception:
                node = None
            if node is not None:
                return node
        return None

    def _apply_auto_grow(target: Any = None) -> None:
        """Grow the textarea toward its content within row caps.

        Args:
            target: Textarea node from the triggering event, if any.

        """
        if not _environment_module.is_live_client():
            return
        node = target if target is not None else _resolve_textarea()
        if node is None:
            return
        desired = _desired_rows()
        set_rows_attr = getattr(node, "setAttribute", None)
        if callable(set_rows_attr):
            with contextlib.suppress(Exception):
                set_rows_attr("rows", str(desired))
        with contextlib.suppress(Exception):
            node.rows = desired
        scroll_height: Any = None
        with contextlib.suppress(Exception):
            scroll_height = getattr(node, "scrollHeight", None)
        if not isinstance(scroll_height, (int, float)) or isinstance(scroll_height, bool):
            return
        if scroll_height <= 0:
            return
        style_obj = getattr(node, "style", None)
        if style_obj is not None and not isinstance(style_obj, str):
            with contextlib.suppress(Exception):
                style_obj.height = "auto"
            with contextlib.suppress(Exception):
                measured = getattr(node, "scrollHeight", None)
                if isinstance(measured, (int, float)) and not isinstance(measured, bool) and measured > 0:
                    scroll_height = measured
        lines = _line_count(_current_value())
        per_line = float(scroll_height) / max(lines, 1)
        height = per_line * desired
        overflow = "auto" if lines > _max_rows() else "hidden"
        if style_obj is not None and not isinstance(style_obj, str):
            with contextlib.suppress(Exception):
                style_obj.height = f"{height:g}px"
            with contextlib.suppress(Exception):
                style_obj.overflowY = overflow
            return
        set_attr = getattr(node, "setAttribute", None)
        if callable(set_attr):
            with contextlib.suppress(Exception):
                set_attr("style", f"height: {height:g}px; overflow-y: {overflow};")

    def _reset_auto_grow(node: Any = None) -> None:
        """Reset textarea inline height after the text is cleared.

        Args:
            node: Textarea node to reset, if resolved.

        """
        if not _environment_module.is_live_client():
            return
        target = node if node is not None else _resolve_textarea()
        if target is None:
            return
        style_obj = getattr(target, "style", None)
        if style_obj is not None and not isinstance(style_obj, str):
            with contextlib.suppress(Exception):
                style_obj.height = ""
            with contextlib.suppress(Exception):
                style_obj.overflowY = ""
        with contextlib.suppress(Exception):
            target.rows = _base_rows()
        set_rows_attr = getattr(target, "setAttribute", None)
        if callable(set_rows_attr):
            with contextlib.suppress(Exception):
                set_rows_attr("rows", str(_base_rows()))

    def _submit(target: Any = None) -> None:
        """Submit the trimmed composer text once when allowed.

        Args:
            target: Textarea node from the triggering event, if any.

        """
        text = _current_value()
        dom_text = getattr(target, "value", None) if target is not None else None
        if isinstance(dom_text, dict):
            dom_text = None
        if isinstance(dom_text, str) and dom_text != "":
            text = dom_text
        trimmed = text.strip()
        if not trimmed:
            return
        _store_value("")
        node_name = str(getattr(target, "nodeName", "") or "").upper() if target is not None else ""
        clear_node = target if node_name == "TEXTAREA" else _resolve_textarea()
        if clear_node is not None:
            with contextlib.suppress(Exception):
                clear_node.value = ""
        _reset_auto_grow(clear_node)
        if callable(on_change):
            on_change("")
        if callable(on_submit):
            on_submit(trimmed)

    def _on_input(event_obj: Any) -> None:
        """Sync the composer value from a textarea input event.

        Args:
            event_obj: DOM input event.

        """
        target = _target_of(event_obj)
        raw_value = getattr(target, "value", None) if target is not None else None
        if raw_value is None:
            raw_value = _ev_get(event_obj, "value", "")
        new_value = "" if raw_value is None else str(raw_value)
        _store_value(new_value)
        if callable(on_change):
            on_change(new_value)
        _apply_auto_grow(target)

    def _on_keydown(event_obj: Any) -> None:
        """Handle Enter-to-send with IME and streaming guards.

        Args:
            event_obj: DOM keyboard event.

        """
        if _ev_get(event_obj, "key", None) != "Enter":
            return
        if composing[0]:
            return
        if bool(_ev_get(event_obj, "isComposing", False)):
            return
        if _ev_get(event_obj, "keyCode", None) == 229:
            return
        if bool(_ev_get(event_obj, "shiftKey", False)):
            return
        _prevent(event_obj)
        if _is_streaming() or _is_disabled():
            return
        _submit(_target_of(event_obj))

    def _on_composition_start(_event_obj: Any = None) -> None:
        """Mark IME composition as active.

        Args:
            _event_obj: DOM composition event.

        """
        composing[0] = True

    def _on_composition_end(_event_obj: Any = None) -> None:
        """Mark IME composition as finished.

        Args:
            _event_obj: DOM composition event.

        """
        composing[0] = False

    def _submit_label() -> str:
        """Return the submit button label.

        Returns:
            The submit label, defaulting to ``"Send"``.

        """
        value = _unwrap(props.get("submit_label"), None)
        return "Send" if value is None else str(value)

    def _stop_label() -> str:
        """Return the stop button label.

        Returns:
            The stop label, defaulting to ``"Stop"``.

        """
        value = _unwrap(props.get("stop_label"), None)
        return "Stop" if value is None else str(value)

    def _on_submit_click(_event_obj: Any = None) -> None:
        """Submit the composer from the send button.

        Args:
            _event_obj: DOM click event.

        """
        if _is_disabled() or _is_streaming():
            return
        _submit(None)

    def _on_stop_click(_event_obj: Any = None) -> None:
        """Invoke the stop callback from the stop button.

        Args:
            _event_obj: DOM click event.

        """
        if callable(on_stop):
            on_stop()

    def _make_submit() -> Any:
        """Build the send button element.

        Returns:
            The rendered send button element.

        """
        submit_attrs: dict[str, Any] = {
            "type": "button",
            "aria-label": use_computed(_submit_label),
            "class": cls_attr(_SUBMIT_CLASS, props.get("cls_submit", None)),
            event("click"): _on_submit_click,
        }
        if isinstance(disabled_raw, SignalBase):
            submit_attrs["disabled"] = use_computed(_is_disabled)
        elif bool(disabled_raw):
            submit_attrs["disabled"] = True
        return create_element(
            "button",
            submit_attrs,
            use_computed(_submit_label),
        )

    def _make_stop() -> Any:
        """Build the stop button element.

        Returns:
            The rendered stop button element.

        """
        return create_element(
            "button",
            {
                "type": "button",
                "aria-label": use_computed(_stop_label),
                "class": cls_attr(_STOP_CLASS, props.get("cls_stop", None)),
                event("click"): _on_stop_click,
            },
            use_computed(_stop_label),
        )

    textarea_attrs: dict[str, Any] = {
        "id": textarea_id,
        "class": cls_attr(_TEXTAREA_CLASS, props.get("cls_textarea", None)),
        "rows": _base_rows(),
        event("input"): _on_input,
        event("keydown"): _on_keydown,
        event("compositionstart"): _on_composition_start,
        event("compositionend"): _on_composition_end,
    }
    if isinstance(disabled_raw, SignalBase):
        textarea_attrs["disabled"] = use_computed(_is_disabled)
    elif bool(disabled_raw):
        textarea_attrs["disabled"] = True
    if props.get("placeholder") is not None:
        textarea_attrs["placeholder"] = use_computed(lambda: str(_unwrap(props.get("placeholder"), "") or ""))
    if props.get("aria_label") is not None:
        textarea_attrs["aria-label"] = use_computed(lambda: str(_unwrap(props.get("aria_label"), "") or ""))
    textarea_el = create_element("textarea", textarea_attrs, use_computed(_current_value))
    textarea_ref[0] = textarea_el

    streaming_case = use_computed(_is_streaming)
    actions_el = create_element(
        "div",
        {"class": cls_attr(_ACTIONS_CLASS, props.get("cls_actions", None))},
        switch({"case": streaming_case, "generator": _make_stop}, default=_make_submit),
    )
    root_attrs: dict[str, Any] = {
        "class": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "data-streaming": use_computed(lambda: "true" if _is_streaming() else "false"),
    }
    return create_element("div", root_attrs, textarea_el, actions_el)
