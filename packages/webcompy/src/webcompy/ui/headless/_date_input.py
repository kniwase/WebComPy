"""Headless DateInput control binding a native date input to a Field or string signal."""

from __future__ import annotations

import contextlib
import datetime
import re
from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal import Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._form_utils import (
    ControlState,
    compose_attrs,
    compose_control_id,
    control_state,
    form_field_context,
    optional_text_attrs,
    resolve_bind_target,
)

__all__ = ["DateInput", "DateInputProps"]


class DateInputProps(TypedDict, total=False):
    """Props accepted by the headless ``DateInput`` component."""

    field: Field[Any]
    value: str | SignalBase[Any] | None
    on_change: Callable[[Any], None]
    min: str | SignalBase[Any] | None
    max: str | SignalBase[Any] | None
    id: str
    aria_label: str
    name: str
    disabled: bool
    required: bool
    cls: ClassValue
    cls_input: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-date-input"
_INPUT_CLASS = "webcompy-headless-date-input-input"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_date(value: Any) -> datetime.date | None:
    """Parse a strict ``YYYY-MM-DD`` string into a real calendar date.

    Args:
        value: Candidate date value to parse.

    Returns:
        The parsed date, or ``None`` when the text is not a real
        ``YYYY-MM-DD`` calendar date.

    """
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        text = value.date().isoformat()
    elif isinstance(value, datetime.date):
        text = value.isoformat()
    elif isinstance(value, str):
        text = value
    else:
        text = str(value)
    if not _DATE_RE.match(text):
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def _unwrap(raw: Any) -> Any:
    """Return a signal's current value, or the raw value when not a signal.

    Args:
        raw: Raw prop value that may wrap a signal.

    Returns:
        The unwrapped current value.

    """
    if isinstance(raw, SignalBase):
        return raw.value
    return raw


def _bound_date(raw: Any) -> datetime.date | None:
    """Resolve a ``min``/``max`` prop to a date bound.

    Args:
        raw: Bound prop value, possibly wrapped in a signal.

    Returns:
        The parsed bound date, or ``None`` when unbounded or unparseable.

    """
    value = _unwrap(raw)
    if value is None or value == "":
        return None
    return _parse_date(value)


def _event_target(ev: Any) -> Any:
    """Return the input target carried by an event, or ``None``.

    Args:
        ev: DOM event or event mapping carrying the input target.

    Returns:
        The event target, or ``None`` when absent.

    """
    return ev.get("target") if isinstance(ev, dict) else getattr(ev, "target", None)


def _event_value(ev: Any) -> str:
    """Read the typed text from an input event target.

    Args:
        ev: DOM event or event mapping carrying the input target.

    Returns:
        The target's current value as text, or an empty string.

    """
    target = _event_target(ev)
    if target is None:
        return ""
    raw = getattr(target, "value", None)
    if raw is None:
        getter = getattr(target, "getAttribute", None)
        if callable(getter):
            with contextlib.suppress(Exception):
                raw = getter("value")
    return "" if raw is None else str(raw)


def _is_bad_input(ev: Any) -> bool:
    """Return whether the event target reports bad input.

    Mirrors the ``:bind`` number handling: browsers sanitize unparseable
    date text to an empty value while reporting
    ``validity.badInput``, which must not be treated as a genuine clear.

    Args:
        ev: DOM event or event mapping carrying the input target.

    Returns:
        ``True`` when the target's validity reports bad input.

    """
    target = _event_target(ev)
    return bool(getattr(getattr(target, "validity", None), "badInput", False))


@define_component(custom_element_name="headless-date-input")
def DateInput(context: ComponentContext[DateInputProps]) -> Any:
    """Render a native date input bound to an ISO date string value.

    The input binds to either a forms-module ``Field`` (``field`` prop)
    or a raw ISO ``YYYY-MM-DD`` string value (``value`` plus optional
    ``on_change``); supplying both is an error. Only real calendar
    dates within the optional ``min``/``max`` bounds are committed:
    impossible dates such as ``"2026-02-30"`` and out-of-bounds dates
    leave the bound value unchanged and are flagged invalid, with the
    typed draft text retained in the input. Clearing the input commits
    ``None``. In raw mode the invalid state is exposed directly via
    ``data-state="invalid"``; inside a ``FormField`` the field-mode
    invalid state follows the canonical touched-and-invalid gating
    (``aria-invalid``, ``aria-describedby``, ``data-state="invalid"``)
    until the input is blurred.

    Args:
        context: Component context carrying the date-input props plus
            the ``cls`` and ``cls_input`` props.

    Returns:
        The rendered headless date-input element.

    Raises:
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    ctx = form_field_context()
    bind = resolve_bind_target(props, "DateInput")
    on_change = props.get("on_change")
    if on_change is not None and bind.target is None:
        raise WebComPyException("DateInput 'on_change' requires a bound 'field' or 'value'")

    field = bind.field
    signal = bind.signal
    disabled_raw = props.get("disabled", False)
    draft_text: Signal[str | None] = Signal(None)

    def _is_disabled() -> bool:
        if isinstance(disabled_raw, SignalBase):
            return bool(disabled_raw.value)
        return bool(disabled_raw)

    def _apply_valid(value: str | None) -> None:
        if field is not None:
            field.dirty.value = True
            with contextlib.suppress(Exception):
                field._clear_parse_error()
        if signal is not None:
            signal.value = value
        draft_text.value = None
        if on_change is not None:
            on_change(value)

    def _mark_invalid(raw: str) -> None:
        draft_text.value = raw
        if field is not None:
            field.dirty.value = True
            with contextlib.suppress(Exception):
                field._set_parse_error("Invalid date")

    def _on_input(ev: Any) -> None:
        if _is_disabled():
            return
        raw = _event_value(ev)
        if _is_bad_input(ev):
            _mark_invalid(raw)
            return
        if raw == "":
            _apply_valid(None)
            return
        parsed = _parse_date(raw)
        if parsed is None:
            _mark_invalid(raw)
            return
        min_date = _bound_date(props.get("min"))
        max_date = _bound_date(props.get("max"))
        if (min_date is not None and parsed < min_date) or (max_date is not None and parsed > max_date):
            _mark_invalid(raw)
            return
        _apply_valid(parsed.isoformat())

    def _on_blur(_ev: Any = None) -> None:
        if field is not None:
            field.touched.value = True

    def _display() -> str:
        if draft_text.value is not None:
            return draft_text.value
        if signal is None:
            return ""
        current = signal.value
        if current is None:
            return ""
        if isinstance(current, datetime.datetime):
            return current.date().isoformat()
        if isinstance(current, datetime.date):
            return current.isoformat()
        return str(current)

    canonical = control_state(field, ctx)
    if field is not None:
        state = canonical
    else:
        state = ControlState(
            data_state=use_computed(lambda: "invalid" if draft_text.value is not None else "valid"),
            aria_invalid=use_computed(lambda: "true" if draft_text.value is not None else False),
            aria_describedby=use_computed(lambda: False),
        )

    base: dict[str, Any] = {
        "type": "date",
        "value": use_computed(_display),
        **optional_text_attrs(props, ("name", "disabled", "required")),
    }
    for bound_attr in ("min", "max"):
        if props.get(bound_attr) is not None:
            base[bound_attr] = props[bound_attr]
    attrs = compose_attrs(
        base,
        framework_class=_INPUT_CLASS,
        props=props,
        state=state,
        control_id=compose_control_id(props, ctx),
    )
    attrs["class"] = cls_attr(_INPUT_CLASS, props.get("cls_input", None))
    attrs["@input"] = _on_input
    attrs["@blur"] = _on_blur
    input_el = create_element("input", attrs)

    return create_element(
        "div",
        {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))},
        input_el,
    )
