"""Shared numeric helpers for headless slider and number-input controls."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from math import isfinite
from typing import Any

from webcompy.signal._base import SignalBase
from webcompy.ui.headless._form_utils import BindSpec, bound_value


def _unwrap(raw: Any, default: Any = None) -> Any:
    """Return a signal's current value, or the raw value when not a signal."""
    if isinstance(raw, SignalBase):
        return raw.value
    return default if raw is None else raw


def _to_decimal(value: Any, name: str) -> Decimal:
    """Convert a numeric prop value to ``Decimal``."""
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name} must be a number") from exc
    if not result.is_finite():
        raise ValueError(f"{name} must be a number")
    return result


def _dispatch_on_change(bind: BindSpec, ev: Any, on_change: Callable[[Any], None]) -> bool:
    """Invoke ``on_change`` only when a numeric input event carries a valid value.

    Invalid intermediate input leaves the bound signal unchanged, so
    dispatching the still-current bound value would report a spurious
    change. An active field parse error, a missing event target, bad
    input reported by the target's validity, an empty raw value, or raw
    text that does not parse as a finite number matching the signal's
    numeric kind therefore suppresses the dispatch. Valid re-entry after
    an external signal change is not suppressed: validity is judged from
    the current event and parse-error state only.

    Args:
        bind: The control's resolved binding.
        ev: DOM event or event mapping carrying the input target.
        on_change: Callback invoked with the bound value on valid input.

    Returns:
        ``True`` when ``on_change`` was invoked, ``False`` otherwise.

    """
    if bind.field is not None:
        parse_error = getattr(bind.field, "_parse_error", None)
        if parse_error is not None and getattr(parse_error, "value", parse_error) is not None:
            return False
    target = ev.get("target") if isinstance(ev, dict) else getattr(ev, "target", None)
    if target is None:
        return False
    if bool(getattr(getattr(target, "validity", None), "badInput", False)):
        return False
    raw = getattr(target, "value", None)
    if raw is None or raw == "":
        return False
    if bind.signal is None:
        return False
    current = bind.signal.value
    if isinstance(current, bool) or not isinstance(current, (int, float)):
        return False
    text = raw if isinstance(raw, str) else str(raw)
    try:
        parsed: int | float = int(text) if isinstance(current, int) else float(text)
    except (TypeError, ValueError):
        return False
    if isinstance(parsed, float) and not isfinite(parsed):
        return False
    on_change(bound_value(bind, 0))
    return True
