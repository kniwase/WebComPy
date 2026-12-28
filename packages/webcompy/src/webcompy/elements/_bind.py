"""Two-way ``:bind`` attribute expansion for form controls."""

from __future__ import annotations

from collections.abc import Callable
from inspect import iscoroutinefunction
from math import isfinite
from typing import TYPE_CHECKING, Any, cast

from webcompy.elements._dom_objs import DOMEvent
from webcompy.elements.typealias._element_property import AttrValue, ElementChildren, EventHandler
from webcompy.exception import WebComPyException
from webcompy.signal import Signal, SignalBase
from webcompy.signal._computed import _OwnedComputed
from webcompy.signal._graph import set_active_consumer

if TYPE_CHECKING:
    from webcompy.forms._field import Field

_TEXT_TYPES = {"text", "email", "password", "search", "tel", "url"}
_SUPPORTED_ELEMENTS = "input[type=text|email|password|search|tel|url|number|range|checkbox|radio], textarea, and select"


def is_bind_target(value: Any) -> bool:
    """Return True only for a plain writable Signal instance (not subclasses)."""
    return type(value) is Signal


def _peek_signal_value(signal: Signal[Any]) -> Any:
    prev = set_active_consumer(None)
    try:
        return signal.value
    finally:
        set_active_consumer(prev)


def _chain_handlers(binding_handler: EventHandler, user_handler: EventHandler) -> EventHandler:
    if iscoroutinefunction(user_handler):

        async def chained_async(ev: DOMEvent) -> None:
            binding_handler(ev)
            await user_handler(ev)

        return chained_async

    def chained(ev: DOMEvent) -> None:
        binding_handler(ev)
        user_handler(ev)

    return chained


def _register_write_back(
    events: dict[str, EventHandler],
    event_name: str,
    handler: EventHandler,
) -> None:
    existing = events.get(event_name)
    if existing is None:
        events[event_name] = handler
    else:
        events[event_name] = _chain_handlers(handler, existing)


def _register_field_touched(
    events: dict[str, EventHandler],
    field: Field[Any] | None,
) -> None:
    if field is None:
        return

    def mark_touched(ev: DOMEvent) -> None:
        field.touched.value = True

    _register_write_back(events, "blur", mark_touched)


def _expand_text_bind(
    signal: Signal[Any],
    attrs: dict[str, AttrValue],
    events: dict[str, EventHandler],
    dirty: Signal[bool] | None = None,
) -> None:
    current = _peek_signal_value(signal)
    if not isinstance(current, str):
        raise WebComPyException(
            f":bind on a text input or textarea requires a str-valued Signal (got {type(current).__name__})"
        )
    if "value" in attrs:
        raise WebComPyException("':bind' conflicts with explicit 'value' attribute")
    attrs["value"] = signal

    def write_back(ev: DOMEvent) -> None:
        if (target := ev.target) is not None:
            if dirty is not None:
                dirty.value = True
            signal.value = target.value

    _register_write_back(events, "input", write_back)


def _expand_textarea_bind(
    signal: Signal[Any],
    attrs: dict[str, AttrValue],
    events: dict[str, EventHandler],
    children: list[ElementChildren],
    dirty: Signal[bool] | None = None,
) -> None:
    current = _peek_signal_value(signal)
    if not isinstance(current, str):
        raise WebComPyException(
            f":bind on a text input or textarea requires a str-valued Signal (got {type(current).__name__})"
        )
    if "value" in attrs:
        raise WebComPyException("':bind' conflicts with explicit 'value' attribute")
    if children:
        raise WebComPyException("':bind' conflicts with explicit text content")
    children.append(signal)

    def write_back(ev: DOMEvent) -> None:
        if (target := ev.target) is not None:
            if dirty is not None:
                dirty.value = True
            signal.value = target.value

    _register_write_back(events, "input", write_back)


def _expand_number_bind(
    signal: Signal[Any],
    attrs: dict[str, AttrValue],
    events: dict[str, EventHandler],
    field: Field[Any] | None = None,
    input_type: str = "number",
) -> None:
    current = _peek_signal_value(signal)
    if not isinstance(current, (int, float)) or isinstance(current, bool):
        raise WebComPyException(
            f":bind on input[type={input_type}] requires an int or float-valued Signal (got {type(current).__name__})"
        )
    if "value" in attrs:
        raise WebComPyException("':bind' conflicts with explicit 'value' attribute")
    attrs["value"] = signal

    def write_back(ev: DOMEvent) -> None:
        target = ev.target
        if target is None:
            return
        if field is not None:
            field.dirty.value = True
        raw = getattr(target, "value", None)
        bad_input = bool(getattr(getattr(target, "validity", None), "badInput", False))
        if bad_input or raw is None or raw == "":
            if field is not None:
                field._set_parse_error("Invalid number")
            return
        text = raw if isinstance(raw, str) else str(raw)
        current_value = _peek_signal_value(signal)
        try:
            if isinstance(current_value, int) and not isinstance(current_value, bool):
                parsed: int | float = int(text)
            else:
                parsed = float(text)
        except (TypeError, ValueError):
            if field is not None:
                field._set_parse_error("Invalid number")
            return
        if isinstance(parsed, float) and not isfinite(parsed):
            if field is not None:
                field._set_parse_error("Invalid number")
            return
        if field is not None:
            field._clear_parse_error()
        signal.value = parsed

    _register_write_back(events, "input", write_back)


def _expand_checkbox_bind(
    signal: Signal[Any],
    attrs: dict[str, AttrValue],
    events: dict[str, EventHandler],
    dirty: Signal[bool] | None = None,
) -> None:
    current = _peek_signal_value(signal)
    if not isinstance(current, bool):
        raise WebComPyException(f":bind on a checkbox requires a bool-valued Signal (got {type(current).__name__})")
    if "checked" in attrs:
        raise WebComPyException("':bind' conflicts with explicit 'checked' attribute")
    attrs["checked"] = signal

    def write_back(ev: DOMEvent) -> None:
        if (target := ev.target) is not None:
            if dirty is not None:
                dirty.value = True
            signal.value = bool(target.checked)

    _register_write_back(events, "change", write_back)


def _expand_radio_bind(
    signal: Signal[Any],
    attrs: dict[str, AttrValue],
    events: dict[str, EventHandler],
    dirty: Signal[bool] | None = None,
    deferred_computed_attrs: dict[str, Callable[[], Any]] | None = None,
) -> None:
    radio_value = attrs.get("value")
    if radio_value is None or isinstance(radio_value, SignalBase):
        raise WebComPyException("radio :bind requires a static value attribute")
    if "checked" in attrs:
        raise WebComPyException("':bind' conflicts with explicit 'checked' attribute")
    if deferred_computed_attrs is not None:
        deferred_computed_attrs["checked"] = lambda: _OwnedComputed(lambda: signal.value == radio_value)
    else:
        checked = _OwnedComputed(lambda: signal.value == radio_value)
        attrs["checked"] = checked

    def write_back(ev: DOMEvent) -> None:
        if (target := ev.target) is not None and target.checked:
            if dirty is not None:
                dirty.value = True
            signal.value = radio_value

    _register_write_back(events, "change", write_back)


def _expand_select_bind(
    signal: Signal[Any],
    attrs: dict[str, AttrValue],
    events: dict[str, EventHandler],
    dirty: Signal[bool] | None = None,
) -> None:
    current = _peek_signal_value(signal)
    if not isinstance(current, str):
        raise WebComPyException(f":bind on a select requires a str-valued Signal (got {type(current).__name__})")
    if "value" in attrs:
        raise WebComPyException("':bind' conflicts with explicit 'value' attribute")
    attrs["value"] = signal

    def write_back(ev: DOMEvent) -> None:
        if (target := ev.target) is not None:
            if dirty is not None:
                dirty.value = True
            signal.value = target.value

    _register_write_back(events, "change", write_back)


def expand_bind_attr(
    tag_name: str,
    attrs: dict[str, Any],
    events: dict[str, Any],
    children: list[ElementChildren] | None = None,
    *,
    deferred_computed_attrs: dict[str, Callable[[], Any]] | None = None,
) -> tuple[set[str], list[tuple[SignalBase, str]]]:
    """Pop ':bind' from attrs and expand it into a bound attr + write-back handler.

    Returns ``(property_attrs, extra_property_callbacks)``:

    - ``property_attrs``: attr names whose reactive attribute updater SHALL also
      update the live DOM property (``value``/``checked``), so Signal→DOM changes
      affect the control even after the user has edited it. Used for input,
      checkbox, and radio (their signal lives in ``attrs`` and the attribute
      updater is the single callback — avoiding a second callback on a Computed,
      which the reactive graph would skip).
    - ``extra_property_callbacks``: ``(signal, property_name)`` pairs to register
      as separate property-only callbacks (used by textarea, whose signal lives
      in the children list, not attrs).

    Raises WebComPyException for: unsupported tag, non-Signal value, read-only
    signal kind, type-discipline violation, bound-attr conflict, dynamic type
    attr, and ``:bind`` on a multiple select.
    """
    bind_value = attrs.pop(":bind")
    field: Field[Any] | None
    if is_bind_target(bind_value):
        field = None
        signal = cast("Signal[Any]", bind_value)
    else:
        from webcompy.forms._field import Field

        if isinstance(bind_value, Field):
            field = bind_value
            signal = field.value
        else:
            raise WebComPyException(f":bind requires a writable Signal (got {type(bind_value).__name__})")
    dirty = field.dirty if field is not None else None

    type_attr = attrs.get("type")
    if isinstance(type_attr, SignalBase):
        raise WebComPyException(":bind requires a static 'type' attribute")
    input_type = type_attr if isinstance(type_attr, str) else None

    if tag_name == "textarea":
        if children is None:
            raise WebComPyException("textarea :bind requires the element children list")
        _expand_textarea_bind(signal, attrs, events, children, dirty)
        _register_field_touched(events, field)
        return set(), [(signal, "value")]
    if tag_name == "select":
        if attrs.get("multiple"):
            raise WebComPyException(":bind does not support multiple selects")
        _expand_select_bind(signal, attrs, events, dirty)
        _register_field_touched(events, field)
        return {"value"}, []
    if tag_name == "input" and (input_type is None or input_type in _TEXT_TYPES):
        _expand_text_bind(signal, attrs, events, dirty)
        _register_field_touched(events, field)
        return {"value"}, []
    if tag_name == "input" and input_type in ("number", "range"):
        _expand_number_bind(signal, attrs, events, field, input_type)
        _register_field_touched(events, field)
        return {"value"}, []
    if tag_name == "input" and input_type == "checkbox":
        _expand_checkbox_bind(signal, attrs, events, dirty)
        _register_field_touched(events, field)
        return {"checked"}, []
    if tag_name == "input" and input_type == "radio":
        _expand_radio_bind(signal, attrs, events, dirty, deferred_computed_attrs)
        _register_field_touched(events, field)
        return {"checked"}, []
    raise WebComPyException(f":bind is not supported on <{tag_name}> (supported: {_SUPPORTED_ELEMENTS})")
