"""Deterministic identifier composable derived from the component transfer id."""

from __future__ import annotations

from typing import Any


def _active_context() -> Any | None:
    from webcompy.components._hooks import _active_component_context

    try:
        return _active_component_context.get()
    except LookupError:
        return None


def use_id(prefix: str = "wc") -> str:
    """Return a hydration-stable identifier for the calling component.

    The identifier is derived from the active component context's
    transfer id and a per-component call ordinal stored on that
    context, so repeated calls inside one component produce distinct
    ids while the same setup sequence produces the same ids on the
    server and during hydration.

    Args:
        prefix: Prefix prepended to the generated identifier.

    Returns:
        A deterministic identifier derived from the component transfer id
        and the call ordinal within the component.

    """
    context = _active_context()
    if context is None:
        return f"{prefix}-0"
    ordinal = int(getattr(context, "_use_id_ordinal", 0) or 0)
    try:
        context._use_id_ordinal = ordinal + 1
    except Exception:
        ordinal = 0
    transfer_id = getattr(context, "transfer_id", "") or getattr(context, "_transfer_id", "") or ""
    safe_transfer_id = str(transfer_id).replace("#", "-")
    if safe_transfer_id:
        return f"{prefix}-{safe_transfer_id}-{ordinal}"
    component_name = str(getattr(context, "_component_name", "component") or "component")
    safe_name = component_name.replace("#", "-")
    return f"{prefix}-{safe_name}-{ordinal}"


__all__ = ["use_id"]
