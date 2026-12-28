"""Shared component-context and DOM-node helpers for UI composables."""

from __future__ import annotations

from typing import Any

from webcompy.elements.types._refference import DomNodeRef


def _active_context() -> Any | None:
    """Return the active component context, or ``None`` outside setup.

    Returns:
        The active component context, or ``None`` when absent.

    """
    from webcompy.components._hooks import _active_component_context

    try:
        return _active_component_context.get()
    except LookupError:
        return None


def _resolve_node(ref: Any) -> Any | None:
    """Resolve a DOM node reference to the underlying node.

    Args:
        ref: Node reference to resolve.

    Returns:
        The resolved node, or ``None`` when the reference is ``None``.

    """
    if ref is None:
        return None
    if isinstance(ref, DomNodeRef):
        return ref._node
    current = getattr(ref, "current", None)
    if current is not None:
        return current
    element = getattr(ref, "element", None)
    if element is not None and not callable(element):
        return element
    return ref
