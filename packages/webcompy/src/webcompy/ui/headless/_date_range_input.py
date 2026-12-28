"""Headless DateRangeInput control binding two native date inputs to a date range."""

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

__all__ = ["DateRangeInput", "DateRangeInputProps"]


class DateRangeInputProps(TypedDict, total=False):
    """Props accepted by the headless ``DateRangeInput`` component."""

    field: Field[Any]
    value: tuple[str | None, str | None] | list[str | None] | SignalBase[Any] | None
    on_change: Callable[[Any], None]
    min: str | SignalBase[Any] | None
    max: str | SignalBase[Any] | None
    aria_label: str
    name: str
    disabled: bool
    required: bool
    cls: ClassValue
    cls_start: ClassValue
    cls_end: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-date-range-input"
_START_CLASS = "webcompy-headless-date-range-input-start"
_END_CLASS = "webcompy-headless-date-range-input-end"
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


def _endpoint_text(value: Any) -> str | None:
    """Normalize one committed range endpoint to text or ``None``.

    Args:
        value: Committed endpoint value.

    Returns:
        The endpoint ISO text, or ``None`` when cleared.

    """
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        text = value.date().isoformat()
    elif isinstance(value, datetime.date):
        text = value.isoformat()
    else:
        text = str(value)
    return text if text else None


@define_component(custom_element_name="headless-date-range-input")
def DateRangeInput(context: ComponentContext[DateRangeInputProps]) -> Any:
    """Render start and end native date inputs bound to an ISO date range.

    The inputs bind to either a forms-module ``Field`` (``field`` prop)
    or a raw range value (``value`` plus optional ``on_change``);
    supplying both is an error. The range value is a ``(start, end)``
    pair of ISO ``YYYY-MM-DD`` strings, where either endpoint may be
    ``None`` when cleared. A ``start`` equal to ``end`` is valid, while
    an inverted range (``start`` after ``end``), an impossible calendar
    date, or an endpoint outside the optional ``min``/``max`` bounds is
    flagged invalid without committing, with the typed draft text
    retained in the edited input. Both date inputs carry distinct
    accessible names derived from ``aria_label`` or the FormField label
    with `` (start)`` / `` (end)`` suffixes (``Start date`` / ``End
    date`` by default) and the state attributes (``data-state``,
    ``aria-invalid``, ``aria-describedby``).
    In raw mode the invalid state is exposed directly via
    ``data-state="invalid"``; inside a ``FormField`` the field-mode
    invalid state follows the canonical touched-and-invalid gating, and
    blurring either endpoint touches the field.

    Args:
        context: Component context carrying the date-range props plus
            the ``cls``, ``cls_start``, and ``cls_end`` props.

    Returns:
        The rendered headless date-range-input element.

    Raises:
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    ctx = form_field_context()
    bind = resolve_bind_target(props, "DateRangeInput")
    on_change = props.get("on_change")
    if on_change is not None and bind.target is None:
        raise WebComPyException("DateRangeInput 'on_change' requires a bound 'field' or 'value'")

    field = bind.field
    signal = bind.signal
    disabled_raw = props.get("disabled", False)
    start_draft: Signal[str | None] = Signal(None)
    end_draft: Signal[str | None] = Signal(None)

    def _is_disabled() -> bool:
        if isinstance(disabled_raw, SignalBase):
            return bool(disabled_raw.value)
        return bool(disabled_raw)

    def _committed_pair() -> tuple[str | None, str | None]:
        if signal is None:
            return (None, None)
        current = signal.value
        if current is None:
            return (None, None)
        if isinstance(current, (list, tuple)):
            start_value = current[0] if len(current) > 0 else None
            end_value = current[1] if len(current) > 1 else None
            return (_endpoint_text(start_value), _endpoint_text(end_value))
        return (_endpoint_text(current), None)

    def _effective_pair() -> tuple[str | None, str | None]:
        committed_start, committed_end = _committed_pair()
        start_text = start_draft.value if start_draft.value is not None else committed_start
        end_text = end_draft.value if end_draft.value is not None else committed_end
        return (start_text, end_text)

    def _endpoint_is_invalid(text: str | None) -> bool:
        if text is None:
            return False
        parsed = _parse_date(text)
        if parsed is None:
            return True
        min_date = _bound_date(props.get("min"))
        max_date = _bound_date(props.get("max"))
        if min_date is not None and parsed < min_date:
            return True
        return bool(max_date is not None and parsed > max_date)

    def _is_start_invalid() -> bool:
        start_text, end_text = _effective_pair()
        if _endpoint_is_invalid(start_text):
            return True
        parsed_start = _parse_date(start_text) if start_text is not None else None
        parsed_end = _parse_date(end_text) if end_text is not None else None
        return bool(parsed_start is not None and parsed_end is not None and parsed_start > parsed_end)

    def _is_end_invalid() -> bool:
        start_text, end_text = _effective_pair()
        if _endpoint_is_invalid(end_text):
            return True
        parsed_start = _parse_date(start_text) if start_text is not None else None
        parsed_end = _parse_date(end_text) if end_text is not None else None
        return bool(parsed_start is not None and parsed_end is not None and parsed_start > parsed_end)

    def _handle_input(index: int, ev: Any) -> None:
        if _is_disabled():
            return
        raw = _event_value(ev)
        if _is_bad_input(ev):
            if index == 0:
                start_draft.value = raw
            else:
                end_draft.value = raw
            if field is not None:
                field.dirty.value = True
                with contextlib.suppress(Exception):
                    field._set_parse_error("Invalid date range")
            return
        effective_start, effective_end = _effective_pair()
        if index == 0:
            candidate_start: str | None = raw if raw else None
            candidate_end = effective_end
        else:
            candidate_start = effective_start
            candidate_end = raw if raw else None
        parsed_start = _parse_date(candidate_start) if candidate_start is not None else None
        parsed_end = _parse_date(candidate_end) if candidate_end is not None else None
        invalid = _endpoint_is_invalid(candidate_start) or _endpoint_is_invalid(candidate_end)
        if parsed_start is not None and parsed_end is not None and parsed_start > parsed_end:
            invalid = True
        if invalid:
            if index == 0:
                start_draft.value = raw
            else:
                end_draft.value = raw
            if field is not None:
                field.dirty.value = True
                with contextlib.suppress(Exception):
                    field._set_parse_error("Invalid date range")
            return
        committed: tuple[str | None, str | None] = (
            parsed_start.isoformat() if parsed_start is not None else None,
            parsed_end.isoformat() if parsed_end is not None else None,
        )
        if field is not None:
            field.dirty.value = True
            with contextlib.suppress(Exception):
                field._clear_parse_error()
        if signal is not None:
            signal.value = committed
        start_draft.value = None
        end_draft.value = None
        if on_change is not None:
            on_change(committed)

    def _on_blur(_ev: Any = None) -> None:
        if field is not None:
            field.touched.value = True

    def _start_display() -> str:
        if start_draft.value is not None:
            return start_draft.value
        committed_start, _committed_end = _committed_pair()
        return committed_start or ""

    def _end_display() -> str:
        if end_draft.value is not None:
            return end_draft.value
        _committed_start, committed_end = _committed_pair()
        return committed_end or ""

    canonical = control_state(field, ctx)
    if field is not None:
        start_state = canonical
        end_state = canonical
    else:
        start_state = ControlState(
            data_state=use_computed(lambda: "invalid" if _is_start_invalid() else "valid"),
            aria_invalid=use_computed(lambda: "true" if _is_start_invalid() else False),
            aria_describedby=use_computed(lambda: False),
        )
        end_state = ControlState(
            data_state=use_computed(lambda: "invalid" if _is_end_invalid() else "valid"),
            aria_invalid=use_computed(lambda: "true" if _is_end_invalid() else False),
            aria_describedby=use_computed(lambda: False),
        )

    start_id = compose_control_id(props, ctx)
    end_id = f"{start_id}-end" if start_id else ""
    base_label = props.get("aria_label") or (ctx.label if ctx is not None and ctx.label else "")
    start_label = f"{base_label} (start)" if base_label else "Start date"
    end_label = f"{base_label} (end)" if base_label else "End date"

    def _build_input(
        *,
        index: int,
        framework_class: str,
        user_cls: Any,
        state: ControlState,
        control_id_value: str,
        display: Any,
        handler: Any,
    ) -> Any:
        base: dict[str, Any] = {
            "type": "date",
            "value": display,
            **optional_text_attrs(props, ("name", "disabled", "required")),
        }
        for bound_attr in ("min", "max"):
            if props.get(bound_attr) is not None:
                base[bound_attr] = props[bound_attr]
        attrs = compose_attrs(
            base,
            framework_class=framework_class,
            props=props,
            state=state,
            control_id=control_id_value,
        )
        attrs["class"] = cls_attr(framework_class, user_cls)
        attrs["aria-label"] = start_label if index == 0 else end_label
        attrs["@input"] = handler
        attrs["@blur"] = _on_blur
        return create_element("input", attrs)

    start_el = _build_input(
        index=0,
        framework_class=_START_CLASS,
        user_cls=props.get("cls_start", None),
        state=start_state,
        control_id_value=start_id,
        display=use_computed(_start_display),
        handler=lambda ev: _handle_input(0, ev),
    )
    end_el = _build_input(
        index=1,
        framework_class=_END_CLASS,
        user_cls=props.get("cls_end", None),
        state=end_state,
        control_id_value=end_id,
        display=use_computed(_end_display),
        handler=lambda ev: _handle_input(1, ev),
    )

    return create_element(
        "div",
        {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))},
        start_el,
        end_el,
    )
