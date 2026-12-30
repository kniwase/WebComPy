"""Shared overlay utilities for focus management and document listeners."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable, Mapping
from typing import Any

from webcompy.aio._aio import resolve_async
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.ports._dom import DOMNode, DOMPort
from webcompy.ports._host import HostPort
from webcompy.ports._keys import DOM_PORT_KEY, HOST_PORT_KEY
from webcompy.ui.headless._dom_id import component_dom_id


def overlay_dom_id(kind: str, context: Any) -> str:
    """Return a per-instance DOM id for an overlay element.

    Delegates to :func:`component_dom_id`, the shared hydration-stable
    id helper for all UI primitives.

    Args:
        kind: Element kind used as the id prefix (e.g. ``modal-panel``).
        context: Component context of the overlay instance.

    Returns:
        The generated DOM id string.

    """
    return component_dom_id(kind, context)


def _resolve_port(key: Any, fallback: Any) -> Any:
    try:
        found = inject(key, default=None)
    except Exception:
        found = None
    return found if found is not None else fallback


def _get_document_active_element(*, host: HostPort | None = None) -> DOMNode | None:
    """Return ``document.activeElement`` via the Host port or ``None`` on the server."""
    port: HostPort | None = _resolve_port(HOST_PORT_KEY, host)
    if port is None:
        return None
    try:

        def _wrapper(doc: Any | None) -> Any:
            if doc is not None:
                return getattr(doc, "activeElement", None)
            return None

        getter = port.create_js_global_getter(
            "document",
            wrapper=_wrapper,
        )
        active = getter()
        return active  # type: ignore[return-value]
    except Exception:
        return None


def capture_active_element(*, host: HostPort | None = None) -> DOMNode | None:
    """Capture the currently focused element for later restoration.

    Args:
        host: Optional fallback Host port when no DI scope is active.

    Returns:
        The active element, or ``None`` when not in a browser environment.

    """
    return _get_document_active_element(host=host)


def restore_focus(captured: DOMNode | None) -> None:
    """Restore focus to ``captured`` when it remains in the document.

    Args:
        captured: Element captured by :func:`capture_active_element`.

    """
    if captured is None:
        return
    try:
        is_connected = getattr(captured, "isConnected", True)
        if not is_connected:
            return
    except Exception:
        is_connected = True
    try:
        focus_fn = getattr(captured, "focus", None)
        if focus_fn is not None:
            focus_fn()
    except Exception:
        logging.warning("overlay focus restore failed", exc_info=True)


def _get_attr(node: DOMNode, name: str) -> str | None:
    raw = node.getAttribute(name)
    return raw if isinstance(raw, str) else None


def _node_is_focusable(node: DOMNode) -> bool:
    """Return whether ``node`` is focusable per the overlay trap definition."""
    tag = node.nodeName.upper()
    if tag == "BUTTON" and _get_attr(node, "disabled") is not None:
        return False
    if tag in ("INPUT", "SELECT", "TEXTAREA") and _get_attr(node, "disabled") is not None:
        return False
    tab_index_raw = _get_attr(node, "tabindex")
    if tab_index_raw is not None and tab_index_raw.strip() == "-1":
        return False
    if tag == "A" and _get_attr(node, "href") is not None:
        return True
    if tag in ("BUTTON", "SELECT", "TEXTAREA", "INPUT"):
        return True
    if tag in ("AUDIO", "VIDEO") and _get_attr(node, "controls") is not None:
        return True
    if _get_attr(node, "contenteditable") == "true":
        return True
    if tab_index_raw is not None:
        stripped = tab_index_raw.strip()
        try:
            if int(stripped) >= 0:
                return True
        except ValueError:
            return True
    return False


def get_focusable_elements(root: DOMNode | None, *, dom: DOMPort | None = None) -> list[DOMNode]:
    """Return focusable descendants of ``root`` in document order.

    Args:
        root: Overlay root node to search within.
        dom: Optional fallback DOM port when no DI scope is active.

    Returns:
        Focusable element nodes found inside ``root``.

    """
    if root is None:
        return []
    resolved_dom: DOMPort | None = _resolve_port(DOM_PORT_KEY, dom)
    if resolved_dom is None:
        return _collect_focusable_direct(root)
    try:
        candidates = resolved_dom.query_selector_all("*", root=root)
    except Exception:
        candidates = _collect_focusable_direct(root)
        return [n for n in candidates if _node_is_focusable(n)]
    focusable = [n for n in candidates if _node_is_focusable(n)]
    return focusable


def _collect_focusable_direct(root: DOMNode) -> list[DOMNode]:
    collected: list[DOMNode] = []
    stack: list[DOMNode] = [root]
    while stack:
        node = stack.pop()
        if node.nodeType == 1 and _node_is_focusable(node) and node is not root:
            collected.append(node)
        children = node.childNodes
        for idx in range(children.length - 1, -1, -1):
            stack.append(children[idx])
    collected.reverse()
    return collected


def focus_initial(root: DOMNode, *, dom: DOMPort | None = None) -> None:
    """Move focus into ``root``: first focusable element, or the panel itself.

    Args:
        root: Overlay panel node.
        dom: Optional fallback DOM port when no DI scope is active.

    """
    focusable = get_focusable_elements(root, dom=dom)
    if focusable:
        try:
            focusable[0].focus()
        except Exception:
            logging.warning("overlay focus initial failed", exc_info=True)
        return
    try:
        if _get_attr(root, "tabindex") is None:
            root.setAttribute("tabindex", "-1")
        root.focus()
    except Exception:
        logging.warning("overlay focus initial fallback failed", exc_info=True)


def _schedule_overlay_focus(
    panel_id: str,
    get_dom: Callable[[], DOMPort | None],
    get_host: Callable[[], HostPort | None],
    should_focus: Callable[[], bool],
    attempts: int = 5,
) -> None:
    if attempts <= 0 or not should_focus():
        return

    def _try_focus(remaining: int = attempts) -> None:
        if not should_focus():
            return
        try:
            dom = get_dom()
            panel = None
            if dom is not None:
                panel = dom.get_element_by_id(panel_id)
                if panel is None:
                    with contextlib.suppress(Exception):
                        panel = dom.query_selector(f"#{panel_id}")
            if panel is not None:
                focus_initial(panel, dom=dom)
                return
            if remaining > 1:
                next_host = get_host()
                if next_host is not None:
                    next_host.schedule_macro_task(lambda: _try_focus(remaining - 1))
        except Exception:
            logging.warning("overlay scheduled focus failed", exc_info=True)

    host = get_host()
    if host is not None:
        host.schedule_macro_task(_try_focus)
    else:
        _try_focus()


def trap_focus(root: DOMNode) -> Callable[[], None]:
    """Install a keydown handler on ``root`` that cycles Tab at boundaries.

    Args:
        root: Overlay panel node receiving the listener.

    Returns:
        Cleanup function removing the handler.

    """

    def _on_keydown(event: Any) -> None:
        key = getattr(event, "key", None)
        if key is None and isinstance(event, dict):
            key = event.get("key")
        if key != "Tab":
            return
        focusable = get_focusable_elements(root)
        if not focusable:
            return
        active = _get_document_active_element()
        shift = bool(getattr(event, "shiftKey", False) or (isinstance(event, dict) and event.get("shiftKey")))
        first = focusable[0]
        last = focusable[-1]
        if active is None or active is root:
            target_el = last if shift else first
            with contextlib.suppress(Exception):
                target_el.focus()
            _prevent(event)
            return
        if not shift and active is last:
            with contextlib.suppress(Exception):
                first.focus()
            _prevent(event)
        elif shift and active is first:
            with contextlib.suppress(Exception):
                last.focus()
            _prevent(event)

    from webcompy.di import inject
    from webcompy.ports._keys import FFI_PORT_KEY

    ffi_port = inject(FFI_PORT_KEY, default=None)
    proxy: Any = None
    listener: Any = _on_keydown
    if ffi_port is not None:
        with contextlib.suppress(Exception):
            proxy = ffi_port.create_proxy(_on_keydown)
            listener = proxy

    try:
        root.addEventListener("keydown", listener)
    except Exception:
        if proxy is not None and ffi_port is not None:
            with contextlib.suppress(Exception):
                ffi_port.destroy_proxy(proxy)
        logging.warning("overlay trap_focus addEventListener failed", exc_info=True)
        return lambda: None

    removed = False

    def _remove() -> None:
        nonlocal removed, proxy
        if removed:
            return
        removed = True
        with contextlib.suppress(Exception):
            root.removeEventListener("keydown", listener)
        if proxy is not None and ffi_port is not None:
            current = proxy
            proxy = None
            with contextlib.suppress(Exception):
                ffi_port.destroy_proxy(current)

    _register_before_destroy_chained(_remove)
    return _remove


def _prevent(event: Any) -> None:
    try:
        fn = getattr(event, "preventDefault", None)
        if fn is not None:
            fn()
    except Exception:
        pass


def use_document_escape(
    handler: Callable[[], None],
    *,
    enabled: bool = True,
) -> Callable[[], None]:
    """Register a document keydown listener for Escape when enabled.

    Args:
        handler: Called when Escape is pressed.
        enabled: Whether the listener is active.

    Returns:
        Cleanup function.

    """
    if not enabled:
        return lambda: None

    def _on_keydown(event: Any) -> None:
        key = getattr(event, "key", None)
        if key is None and isinstance(event, dict):
            key = event.get("key")
        if key == "Escape":
            handler()

    try:
        dom: DOMPort | None = inject(DOM_PORT_KEY, default=None)
    except Exception:
        dom = None
    if dom is None:
        return lambda: None
    remove = dom.add_document_event_listener("keydown", _on_keydown)
    _register_before_destroy_chained(remove)
    return remove


def use_document_outside_click(
    panel: DOMNode,
    trigger: DOMNode | None,
    handler: Callable[[], None],
    *,
    enabled: bool = True,
) -> Callable[[], None]:
    """Register a document click listener closing on outside click.

    Args:
        panel: Overlay root node treated as inside.
        trigger: Optional trigger element excluded from outside.
        handler: Called when an outside click is detected.
        enabled: Whether the listener is active.

    Returns:
        Cleanup function.

    """
    if not enabled:
        return lambda: None

    def _node_contains(ancestor: Any, target: Any | None) -> bool:
        if target is None or ancestor is None:
            return False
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

    def _on_click(event: Any) -> None:
        target = getattr(event, "target", None)
        if target is None and isinstance(event, dict):
            target = event.get("target")
        if _node_contains(panel, target):
            return
        if trigger is not None and _node_contains(trigger, target):
            return
        handler()

    try:
        dom: DOMPort | None = inject(DOM_PORT_KEY, default=None)
    except Exception:
        dom = None
    if dom is None:
        return lambda: None
    remove = dom.add_document_event_listener("click", _on_click)
    _register_before_destroy_chained(remove)
    return remove


def _rect_float(rect: Any, name: str) -> float:
    try:
        value = rect.get(name, 0.0) if isinstance(rect, Mapping) else getattr(rect, name, 0.0)
        if value is None:
            return 0.0
        return float(value)
    except Exception:
        return 0.0


def compute_anchor_style(rect: Any, *, placement: str = "bottom", align: str = "start") -> str:
    """Compute the inline anchor style pinning an overlay to its trigger.

    Args:
        rect: Trigger bounding rectangle, either a mapping or an object
            exposing ``top``/``bottom``/``left``/``right`` attributes.
            Missing coordinates default to ``0.0``.
        placement: Overlay placement relative to the trigger; one of
            ``"bottom"``, ``"top"``, ``"left"``, or ``"right"``.
        align: Edge alignment along the placement axis; ``"end"`` pins
            the overlay's end edge, anything else pins the start edge.

    Returns:
        The inline ``style`` attribute value positioning the overlay.

    """
    top = _rect_float(rect, "top")
    bottom = _rect_float(rect, "bottom")
    left = _rect_float(rect, "left")
    right = _rect_float(rect, "right")
    if placement == "top":
        if align == "end":
            return f"bottom: calc(100vh - {top}px); right: calc(100vw - {right}px); left: auto; top: auto;"
        return f"bottom: calc(100vh - {top}px); left: {left}px; right: auto; top: auto;"
    if placement == "left":
        if align == "end":
            return f"right: calc(100vw - {left}px); bottom: calc(100vh - {bottom}px); left: auto; top: auto;"
        return f"right: calc(100vw - {left}px); top: {top}px; left: auto; bottom: auto;"
    if placement == "right":
        if align == "end":
            return f"left: {right}px; bottom: calc(100vh - {bottom}px); right: auto; top: auto;"
        return f"left: {right}px; top: {top}px; right: auto; bottom: auto;"
    if align == "end":
        return f"top: {bottom}px; right: calc(100vw - {right}px); left: auto;"
    return f"top: {bottom}px; left: {left}px; right: auto;"


def _overlay_live_client() -> bool:
    try:
        from webcompy.elements.types._teleport import is_live_client as teleport_is_live_client

        return bool(teleport_is_live_client())
    except Exception:
        pass
    try:
        from webcompy.utils._environment import is_live_client as utils_is_live_client

        return bool(utils_is_live_client())
    except Exception:
        return False


def setup_overlay_anchor(
    *,
    trigger_id: str,
    target_id: str,
    placement: str = "bottom",
    align: str = "start",
    positioning: str = "anchor",
    is_open: Callable[[], bool],
    get_trigger: Callable[[], Any] | None = None,
    get_target: Callable[[], Any] | None = None,
    is_destroyed: Callable[[], bool] | None = None,
    dom: Any = None,
    host: Any = None,
) -> Callable[[], None]:
    """Anchor an overlay target to its trigger while open.

    Measures the trigger element (synchronously via
    ``getBoundingClientRect()`` when available, otherwise through the
    DOM port's asynchronous bounding-rect query) and writes the
    computed inline anchor style onto the target element.
    Re-measures on capture-phase document scroll, window resize, and
    a macro task scheduled after setup so the style lands once the
    target has mounted. Measuring is skipped while closed, after
    destruction, when ``positioning`` is not ``"anchor"``, or outside
    a live client render, so server-rendered output carries no inline
    anchor style.

    Args:
        trigger_id: DOM id of the trigger element to measure.
        target_id: DOM id of the overlay element receiving the style.
        placement: Placement of the target relative to the trigger.
        align: Edge alignment along the placement axis.
        positioning: ``"anchor"`` enables anchoring; any other value
            disables measuring and listener registration entirely.
        is_open: Callable reporting whether the overlay is open.
        get_trigger: Optional fallback trigger element resolver used
            when the DOM port cannot resolve ``trigger_id``.
        get_target: Optional fallback target element resolver used
            when the DOM port cannot resolve ``target_id``.
        is_destroyed: Optional callable reporting component teardown.
        dom: Optional fallback DOM port used when no DI scope is
            active at measure time.
        host: Optional fallback host port used when no DI scope is
            active at setup time.

    Returns:
        Cleanup function removing the scroll/resize listeners and
        invalidating any pending asynchronous measurement.

    """
    cleanups: list[Callable[[], None]] = []
    measure_seq: list[int] = [0]
    active: list[bool] = [True]

    def _is_destroyed() -> bool:
        if not active[0]:
            return True
        if is_destroyed is not None:
            try:
                return bool(is_destroyed())
            except Exception:
                return False
        return False

    def _resolve_dom() -> Any:
        return _resolve_port(DOM_PORT_KEY, dom)

    def _resolve_host() -> Any:
        return _resolve_port(HOST_PORT_KEY, host)

    def _resolve_element(dom_port: Any, element_id: str, getter: Callable[[], Any] | None) -> Any:
        element = None
        if dom_port is not None:
            try:
                element = dom_port.get_element_by_id(element_id)
            except Exception:
                element = None
        if element is None and getter is not None:
            try:
                element = getter()
            except Exception:
                element = None
        return element

    def _apply(dom_port: Any, rect: Any) -> bool:
        style = compute_anchor_style(rect, placement=placement, align=align)
        element = _resolve_element(dom_port, target_id, get_target)
        if element is not None and hasattr(element, "setAttribute"):
            with contextlib.suppress(Exception):
                element.setAttribute("style", style)
                return True
        return False

    def _schedule_retry(remaining: int) -> None:
        if remaining <= 0 or not active[0] or _is_destroyed():
            return
        host_port = _resolve_host()
        if host_port is not None:
            with contextlib.suppress(Exception):
                host_port.schedule_macro_task(lambda: _measure(remaining - 1))

    def _measure(remaining: int = 0) -> None:
        if positioning != "anchor" or not active[0] or _is_destroyed():
            return
        try:
            if not is_open():
                return
        except Exception:
            return
        if not _overlay_live_client():
            return
        dom_port = _resolve_dom()
        if dom_port is None:
            return
        trigger_el = _resolve_element(dom_port, trigger_id, get_trigger)
        if trigger_el is None:
            _schedule_retry(remaining)
            return
        if hasattr(trigger_el, "getBoundingClientRect"):
            try:
                rect = trigger_el.getBoundingClientRect()
            except Exception:
                return
            if not _apply(dom_port, rect):
                _schedule_retry(remaining)
            return
        if hasattr(dom_port, "query_bounding_client_rect"):
            try:
                asyncio.get_running_loop()
            except RuntimeError:
                return
            measure_seq[0] += 1
            seq = measure_seq[0]

            def _on_rect(rect: Any) -> None:
                if seq != measure_seq[0] or not active[0] or _is_destroyed() or rect is None:
                    return
                try:
                    if not is_open():
                        return
                except Exception:
                    return
                if not _apply(dom_port, rect):
                    _schedule_retry(remaining)
                if hasattr(dom_port, "flush"):
                    with contextlib.suppress(Exception):
                        dom_port.flush()

            resolve_async(dom_port.query_bounding_client_rect(trigger_el), on_done=_on_rect, on_error=lambda _e: None)

    if positioning == "anchor":
        _measure(0)
        host_port = _resolve_host()
        if host_port is not None:
            with contextlib.suppress(Exception):
                host_port.schedule_macro_task(lambda: _measure(5))
            add_window_listener = getattr(host_port, "add_window_event_listener", None)
            if add_window_listener is not None:
                with contextlib.suppress(Exception):
                    cleanups.append(add_window_listener("resize", lambda _ev: _measure(0)))
        dom_port = _resolve_dom()
        if dom_port is not None:
            with contextlib.suppress(Exception):
                cleanups.append(dom_port.add_document_event_listener("scroll", lambda _ev: _measure(0), capture=True))

    def _cleanup() -> None:
        if not active[0]:
            return
        active[0] = False
        measure_seq[0] += 1
        while cleanups:
            fn = cleanups.pop()
            with contextlib.suppress(Exception):
                fn()

    return _cleanup
