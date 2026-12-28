"""Outside-click composable listening for clicks outside a referenced element."""

from __future__ import annotations

import warnings
from collections.abc import Callable
from typing import Any

from webcompy.elements.types._refference import DomNodeRef


def _active_context() -> Any | None:
    from webcompy.components._hooks import _active_component_context

    try:
        return _active_component_context.get()
    except LookupError:
        return None


def _resolve_node(ref: Any) -> Any | None:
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


def _is_inside(ancestor: Any, event: Any) -> bool:
    if ancestor is None:
        return False
    composed_path = getattr(event, "composedPath", None)
    if callable(composed_path):
        try:
            path = composed_path()
        except Exception:
            path = None
        if path:
            try:
                if any(node is ancestor for node in path):
                    return True
            except Exception:
                pass
    contains = getattr(ancestor, "contains", None)
    target = getattr(event, "target", None)
    if target is None and isinstance(event, dict):
        target = event.get("target")
    if callable(contains) and target is not None:
        try:
            if contains(target):
                return True
        except Exception:
            pass
    node: Any = target
    visited: set[int] = set()
    while node is not None:
        if id(node) in visited:
            break
        visited.add(id(node))
        if node is ancestor:
            return True
        try:
            node = node.parentNode
        except Exception:
            return False
    return False


def use_outside_click(
    ref: Any,
    handler: Callable[[Any], Any],
    *,
    enabled: bool = True,
    capture: bool = True,
) -> None:
    """Register a handler for clicks outside a referenced element.

    Must be called inside component setup. Outside setup a
    ``UserWarning`` is emitted and no listener is registered. During
    server rendering no listener is registered either. In a live
    client a document click listener is registered with the requested
    capture phase and removed when the component is destroyed,
    including when async setup fails or is cancelled.

    Args:
        ref: Reference to the element treated as inside.
        handler: Callable invoked with the event on an outside click.
        enabled: Whether the listener is active.
        capture: Whether to register in the capture phase.

    """
    if _active_context() is None:
        warnings.warn(
            "use_outside_click() called outside component setup; no listeners registered",
            UserWarning,
            stacklevel=2,
        )
        return
    if not enabled:
        return
    from webcompy.components._hooks import _register_before_destroy_chained
    from webcompy.di import inject
    from webcompy.ports._keys import DOM_PORT_KEY

    try:
        dom = inject(DOM_PORT_KEY, default=None)
    except Exception:
        dom = None
    if dom is None or type(dom).__name__ == "ServerDOMPort":
        return

    def _on_click(event: Any) -> None:
        inside_node = _resolve_node(ref)
        if inside_node is None:
            return
        if _is_inside(inside_node, event):
            return
        handler(event)

    remove = dom.add_document_event_listener("click", _on_click, capture=capture)
    _register_before_destroy_chained(remove)


__all__ = ["use_outside_click"]
