"""Shared date parsing and event helpers for headless date controls."""

from __future__ import annotations

import contextlib
import datetime
import re
from typing import Any

from webcompy.signal._base import SignalBase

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
