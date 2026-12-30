"""Shared strict temporal parsing and validation helpers for temporal inputs."""

from __future__ import annotations

import contextlib
import datetime
import re
from typing import Any

from webcompy.forms._field import Field
from webcompy.signal import use_computed
from webcompy.signal._base import SignalBase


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


def _validate_time_value(value: Any) -> str | None:
    """Validate a naive local ISO time value, preserving seconds precision.

    Args:
        value: Candidate time value to validate.

    Returns:
        The validated ``HH:MM`` or ``HH:MM:SS`` string, or ``None``.

    Raises:
        TypeError: When the value is neither ``str`` nor ``None``.
        ValueError: When the string is not a strict ASCII naive local
            ISO time.

    """
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"time value must be a str or None (got {type(value).__name__})")
    if re.fullmatch(r"\d{2}:\d{2}(:\d{2})?", value, re.ASCII) is None:
        raise ValueError(f"invalid naive local ISO time value {value!r}")
    try:
        parsed = datetime.time.fromisoformat(value)
    except ValueError:
        raise ValueError(f"invalid naive local ISO time value {value!r}") from None
    if parsed.tzinfo is not None:
        raise ValueError(f"invalid naive local ISO time value {value!r}")
    return value


def _validate_datetime_value(value: Any) -> str | None:
    """Validate a naive local ISO datetime value, preserving seconds precision.

    Args:
        value: Candidate datetime value to validate.

    Returns:
        The validated ``YYYY-MM-DDTHH:MM`` or
        ``YYYY-MM-DDTHH:MM:SS`` string, or ``None``.

    Raises:
        TypeError: When the value is neither ``str`` nor ``None``.
        ValueError: When the string is not a strict ASCII naive local
            ISO datetime.

    """
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"datetime value must be a str or None (got {type(value).__name__})")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?", value, re.ASCII) is None:
        raise ValueError(f"invalid naive local ISO datetime value {value!r}")
    try:
        parsed = datetime.datetime.fromisoformat(value)
    except ValueError:
        raise ValueError(f"invalid naive local ISO datetime value {value!r}") from None
    if parsed.tzinfo is not None:
        raise ValueError(f"invalid naive local ISO datetime value {value!r}")
    return value


def _try_parse_time(raw: str) -> datetime.time | None:
    """Parse strict ASCII naive local ISO time text without raising.

    Args:
        raw: Candidate time text to parse.

    Returns:
        The parsed naive local time, or ``None`` when invalid.

    """
    if re.fullmatch(r"\d{2}:\d{2}(:\d{2})?", raw, re.ASCII) is None:
        return None
    try:
        parsed = datetime.time.fromisoformat(raw)
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        return None
    return parsed


def _try_parse_datetime(raw: str) -> datetime.datetime | None:
    """Parse strict ASCII naive local ISO datetime text without raising.

    Args:
        raw: Candidate datetime text to parse.

    Returns:
        The parsed naive local datetime, or ``None`` when invalid.

    """
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?", raw, re.ASCII) is None:
        return None
    try:
        parsed = datetime.datetime.fromisoformat(raw)
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        return None
    return parsed


def _bound_time(raw: Any) -> datetime.time | None:
    """Resolve a ``min``/``max`` prop to a naive local time bound.

    Args:
        raw: Bound prop value, possibly wrapped in a signal.

    Returns:
        The parsed bound time, or ``None`` when unbounded or invalid.

    """
    value = _unwrap(raw)
    if value is None or not isinstance(value, str):
        return None
    return _try_parse_time(value)


def _bound_datetime(raw: Any) -> datetime.datetime | None:
    """Resolve a ``min``/``max`` prop to a naive local datetime bound.

    Args:
        raw: Bound prop value, possibly wrapped in a signal.

    Returns:
        The parsed bound datetime, or ``None`` when unbounded or invalid.

    """
    value = _unwrap(raw)
    if value is None or not isinstance(value, str):
        return None
    return _try_parse_datetime(value)


def _bound_time_text(value: Any) -> str | bool:
    """Return a valid naive local time bound string, or ``False`` to omit it.

    Args:
        value: Unwrapped candidate bound value.

    Returns:
        The bound string when valid, else ``False``.

    """
    if not isinstance(value, str):
        return False
    return value if _try_parse_time(value) is not None else False


def _bound_datetime_text(value: Any) -> str | bool:
    """Return a valid naive local datetime bound string, or ``False``.

    Args:
        value: Unwrapped candidate bound value.

    Returns:
        The bound string when valid, else ``False``.

    """
    if not isinstance(value, str):
        return False
    return value if _try_parse_datetime(value) is not None else False


def _time_bound_attr(raw: Any) -> Any:
    """Build the DOM attribute value for a time ``min``/``max`` prop.

    Args:
        raw: Bound prop value, possibly wrapped in a signal.

    Returns:
        A reactive computed for signal values, else the validated
        bound string or ``False`` when the bound must be omitted.

    """
    if isinstance(raw, SignalBase):
        return use_computed(lambda: _bound_time_text(raw.value))
    return _bound_time_text(raw)


def _datetime_bound_attr(raw: Any) -> Any:
    """Build the DOM attribute value for a datetime ``min``/``max`` prop.

    Args:
        raw: Bound prop value, possibly wrapped in a signal.

    Returns:
        A reactive computed for signal values, else the validated
        bound string or ``False`` when the bound must be omitted.

    """
    if isinstance(raw, SignalBase):
        return use_computed(lambda: _bound_datetime_text(raw.value))
    return _bound_datetime_text(raw)


def _step_attr(raw: Any) -> Any:
    """Build the DOM attribute value for a ``step`` prop.

    Args:
        raw: Step prop value, possibly wrapped in a signal.

    Returns:
        A reactive computed mapping an unwrapped ``None`` to ``False``
        for signal values, else the raw step value.

    """
    if isinstance(raw, SignalBase):
        return use_computed(lambda: False if raw.value is None else raw.value)
    return raw


def _guarded_clear_parse_error(field: Field[Any] | None, guard: list[bool]) -> None:
    """Clear a field parse error without triggering its own observer.

    Args:
        field: The bound field, or ``None`` in raw mode.
        guard: Single-element mutable flag box suppressing the
            parse-error observer during the internal write.

    """
    if field is None:
        return
    guard[0] = True
    try:
        with contextlib.suppress(Exception):
            field._clear_parse_error()
    finally:
        guard[0] = False


def _guarded_set_parse_error(field: Field[Any] | None, guard: list[bool], message: str) -> None:
    """Set a field parse error without triggering its own observer.

    Args:
        field: The bound field, or ``None`` in raw mode.
        guard: Single-element mutable flag box suppressing the
            parse-error observer during the internal write.
        message: Parse error message to record on the field.

    """
    if field is None:
        return
    guard[0] = True
    try:
        with contextlib.suppress(Exception):
            field._set_parse_error(message)
    finally:
        guard[0] = False
