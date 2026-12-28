"""Focus-trap composable confining keyboard focus to a referenced element."""

from __future__ import annotations

import warnings
from contextlib import suppress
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


def _contains(ancestor: Any, node: Any) -> bool:
    current = node
    visited: set[int] = set()
    while current is not None:
        if current is ancestor:
            return True
        if id(current) in visited:
            return False
        visited.add(id(current))
        try:
            current = getattr(current, "parentNode", None)
        except Exception:
            return False
    return False


def _prevent(event: Any) -> None:
    with suppress(Exception):
        prevent_default = getattr(event, "preventDefault", None)
        if callable(prevent_default):
            prevent_default()


def use_focus_trap(ref: Any, *, enabled: bool = True) -> None:
    """Trap keyboard focus within a referenced element.

    Must be called inside component setup. Outside setup a
    ``UserWarning`` is emitted and no listener is registered. During
    server rendering no listener is registered either. In a live
    client a document keydown listener wraps ``Tab`` and
    ``Shift+Tab`` at the boundaries of the referenced element,
    recaptures focus to the first (``Tab``) or last (``Shift+Tab``)
    focusable element when the active element is outside the
    referenced element, and is removed when the component is
    destroyed, including when async setup fails or is cancelled.

    Args:
        ref: Reference to the element within which focus is trapped.
        enabled: Whether the trap is active.

    """
    if _active_context() is None:
        warnings.warn(
            "use_focus_trap() called outside component setup; no listeners registered",
            UserWarning,
            stacklevel=2,
        )
        return
    if not enabled:
        return
    from webcompy.components._hooks import _register_before_destroy_chained
    from webcompy.di import inject
    from webcompy.ports._keys import DOM_PORT_KEY
    from webcompy.ui.headless._overlay_utils import capture_active_element, get_focusable_elements

    try:
        dom = inject(DOM_PORT_KEY, default=None)
    except Exception:
        dom = None
    if dom is None or type(dom).__name__ == "ServerDOMPort":
        return

    def _on_keydown(event: Any) -> None:
        key = getattr(event, "key", None)
        if key is None and isinstance(event, dict):
            key = event.get("key")
        if key != "Tab":
            return
        root = _resolve_node(ref)
        if root is None:
            return
        focusable = get_focusable_elements(root)
        if not focusable:
            return
        shift = bool(getattr(event, "shiftKey", False) or (isinstance(event, dict) and event.get("shiftKey")))
        active = capture_active_element()
        first = focusable[0]
        last = focusable[-1]
        if active is None or active is root:
            target_node = last if shift else first
            with suppress(Exception):
                target_node.focus()
            _prevent(event)
            return
        if not shift and active is last:
            with suppress(Exception):
                first.focus()
            _prevent(event)
        elif shift and active is first:
            with suppress(Exception):
                last.focus()
            _prevent(event)
        elif active is not None and not _contains(root, active) and all(active is not item for item in focusable):
            target_node = last if shift else first
            with suppress(Exception):
                target_node.focus()
            _prevent(event)

    remove = dom.add_document_event_listener("keydown", _on_keydown)
    _register_before_destroy_chained(remove)


__all__ = ["use_focus_trap"]
