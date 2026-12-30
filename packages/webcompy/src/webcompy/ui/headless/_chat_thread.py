"""Headless ChatThread component rendering a scrolling conversational log."""

from __future__ import annotations

import contextlib
from typing import Any, TypedDict

import webcompy.utils._environment as _environment_module
from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained, on_after_rendering, on_mounted
from webcompy.di import inject
from webcompy.elements import ClassValue, switch
from webcompy.elements.raw import create_element, event
from webcompy.ports._keys import DOM_PORT_KEY, FFI_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._dom_id import component_dom_id

__all__ = ["ChatThread", "ChatThreadProps"]


class ChatThreadProps(TypedDict, total=False):
    """Props accepted by the headless ``ChatThread`` component."""

    bottom_threshold: int
    aria_label: str
    jump_label: str
    auto_scroll: bool
    scroll_trigger: SignalBase[Any] | None
    cls: ClassValue
    cls_list: ClassValue
    cls_jump_button: ClassValue


_ROOT_CLASS = "webcompy-headless-chat-thread"
_LIST_CLASS = "webcompy-headless-chat-thread-list"
_JUMP_BUTTON_CLASS = "webcompy-headless-chat-thread-jump-button"


def _unwrap(raw: Any, default: Any = None) -> Any:
    """Return the current value of ``raw``, unwrapping signals.

    Args:
        raw: Plain value or ``SignalBase`` to read.
        default: Value returned when the unwrapped value is ``None``.

    Returns:
        The unwrapped value, or ``default`` when it is ``None``.

    """
    value = raw.value if isinstance(raw, SignalBase) else raw
    return default if value is None else value


def _target_of(event_obj: Any) -> Any:
    """Return the event target element.

    Args:
        event_obj: DOM event or mapping carrying a target.

    Returns:
        The target element, or ``None`` when absent.

    """
    if isinstance(event_obj, dict):
        return event_obj.get("target")
    return getattr(event_obj, "target", None)


@define_component(custom_element_name="headless-chat-thread")
def ChatThread(context: ComponentContext[ChatThreadProps]) -> Any:
    """Render a scrolling log region holding conversational messages.

    A pinned log auto-scrolls on appended and in-place growth in a
    live client, scrolling up pauses it and reveals a jump-to-bottom
    button, and server rendering performs no scroll reads or observer
    registration. All observers, listeners, proxies, and consumers
    are torn down on destroy. Legacy ``class_name``/``class_*`` props
    raise ``TypeError``.

    Args:
        context: Component context carrying the chat thread props plus
            the ``cls``, ``cls_list``, and ``cls_jump_button`` props.

    Returns:
        The rendered headless chat thread element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    try:
        threshold = max(0.0, float(props.get("bottom_threshold", 32) or 0.0))
    except (TypeError, ValueError, OverflowError):
        threshold = 32.0
    aria_label_raw = props.get("aria_label")
    jump_label_raw = props.get("jump_label")
    auto_scroll_raw = props.get("auto_scroll", True)
    scroll_trigger = props.get("scroll_trigger")
    log_id = component_dom_id("chat-thread-list", context)
    live_at_setup = bool(_environment_module.is_live_client())

    is_pinned = use_state(lambda: True)
    destroyed: list[bool] = [False]
    setup_done: list[bool] = [False]
    pending_retry: list[bool] = [False]
    observers: list[Any] = []
    proxies: list[Any] = []
    consumers: list[Any] = []
    window_removers: list[Any] = []
    log_ref: list[Any] = [None]
    proxy_ffi: list[Any] = [None]

    try:
        setup_dom = inject(DOM_PORT_KEY, default=None)
    except Exception:
        setup_dom = None
    try:
        setup_host = inject(HOST_PORT_KEY, default=None)
    except Exception:
        setup_host = None
    try:
        setup_ffi = inject(FFI_PORT_KEY, default=None)
    except Exception:
        setup_ffi = None

    def _resolve_port(key: Any, fallback: Any) -> Any:
        """Resolve a port from the active scope or setup capture.

        Args:
            key: DI port key to resolve.
            fallback: Port captured during setup.

        Returns:
            The resolved port, or ``None`` when unavailable.

        """
        if fallback is not None:
            return fallback
        try:
            found = inject(key, default=None)
        except Exception:
            found = None
        return found

    def _get_dom() -> Any:
        """Return the resolved DOM port.

        Returns:
            The DOM port, or ``None`` when unavailable.

        """
        return _resolve_port(DOM_PORT_KEY, setup_dom)

    def _get_host() -> Any:
        """Return the resolved host port.

        Returns:
            The host port, or ``None`` when unavailable.

        """
        return _resolve_port(HOST_PORT_KEY, setup_host)

    def _get_ffi() -> Any:
        """Return the resolved FFI port.

        Returns:
            The FFI port, or ``None`` when unavailable.

        """
        return _resolve_port(FFI_PORT_KEY, setup_ffi)

    def _auto_scroll() -> bool:
        """Return whether auto-scroll is enabled.

        Returns:
            The effective auto-scroll flag, defaulting to ``True``.

        """
        value = _unwrap(auto_scroll_raw, True)
        return True if value is None else bool(value)

    def _aria_label_value() -> str:
        """Return the log aria-label text.

        Returns:
            The aria-label string, defaulting to ``"Chat messages"``.

        """
        value = _unwrap(aria_label_raw, None)
        text = "" if value is None else str(value)
        return text or "Chat messages"

    def _jump_label_value() -> str:
        """Return the jump-to-bottom button label.

        Returns:
            The label string, defaulting to ``"Jump to latest"``.

        """
        value = _unwrap(jump_label_raw, None)
        text = "" if value is None else str(value)
        return text or "Jump to latest"

    def _pinned_text() -> str:
        """Return the pinned flag as an attribute string.

        Returns:
            ``"true"`` when pinned, otherwise ``"false"``.

        """
        return "true" if bool(is_pinned.value) else "false"

    def _resolve_log_node() -> Any:
        """Resolve the mounted log DOM node without virtual fallback.

        Returns:
            The mounted DOM node, or ``None`` when not yet mounted.

        """
        dom = _get_dom()
        if dom is not None:
            try:
                node = dom.get_element_by_id(log_id)
            except Exception:
                node = None
            if node is not None:
                return node
        ref = log_ref[0]
        getter = getattr(ref, "_get_node", None)
        if callable(getter):
            try:
                node = getter()
            except Exception:
                node = None
            if node is not None:
                return node
        return None

    def _resolve_log() -> Any:
        """Resolve the rendered log DOM node.

        Returns:
            The log node, the virtual log element, or ``None``.

        """
        node = _resolve_log_node()
        if node is not None:
            return node
        return log_ref[0]

    def _read_metric(node: Any, name: str) -> float | None:
        """Read a numeric scroll metric from ``node``.

        Args:
            node: Element carrying the metric.
            name: Metric attribute name.

        Returns:
            The metric value, or ``None`` when unavailable.

        """
        if node is None:
            return None
        try:
            raw = getattr(node, name, None)
        except Exception:
            return None
        if raw is None or isinstance(raw, bool):
            return None
        try:
            return float(raw)  # type: ignore[arg-type]
        except (TypeError, ValueError, OverflowError):
            return None

    def _scroll_to_bottom(node: Any = None) -> None:
        """Scroll the log element to its bottom when possible.

        Args:
            node: Log node to scroll, resolved when omitted.

        """
        target = node if node is not None else _resolve_log()
        if target is None:
            return
        try:
            bottom = getattr(target, "scrollHeight", None)
        except Exception:
            bottom = None
        if bottom is None or isinstance(bottom, bool):
            return
        with contextlib.suppress(Exception):
            target.scrollTop = bottom

    def _on_growth(*_args: Any) -> None:
        """Auto-scroll to the bottom when pinned and growth is seen.

        Args:
            *_args: Observer or event arguments, ignored.

        """
        del _args
        if destroyed[0] or not _environment_module.is_live_client() or not _auto_scroll():
            return
        if not bool(is_pinned.value):
            return
        _scroll_to_bottom()

    def _on_scroll(event_obj: Any = None) -> None:
        """Update the pinned flag from log scroll metrics.

        Args:
            event_obj: DOM scroll event.

        """
        if destroyed[0] or not _environment_module.is_live_client():
            return
        target = _target_of(event_obj)
        if target is None or not hasattr(target, "scrollHeight"):
            target = _resolve_log()
        scroll_height = _read_metric(target, "scrollHeight")
        scroll_top = _read_metric(target, "scrollTop")
        client_height = _read_metric(target, "clientHeight")
        if scroll_height is None or scroll_top is None or client_height is None:
            return
        is_pinned.value = (scroll_height - scroll_top - client_height) <= threshold

    def _on_jump_click(_event_obj: Any = None) -> None:
        """Repin the log and scroll to the bottom.

        Args:
            _event_obj: DOM click event.

        """
        is_pinned.value = True
        if _environment_module.is_live_client():
            _scroll_to_bottom()

    def _instantiate(ctor: Any, callback: Any) -> Any:
        """Instantiate an observer constructor compatibly.

        Args:
            ctor: Observer constructor from JS or Python.
            callback: Growth callback passed to the constructor.

        Returns:
            The constructed observer instance.

        """
        if hasattr(ctor, "new"):
            try:
                return ctor.new(callback)
            except Exception:
                return ctor(callback)
        return ctor(callback)

    def _setup_observers(remaining: int = 5) -> None:
        """Register growth observers and the window resize listener.

        Args:
            remaining: Remaining macrotask retry attempts when the log
                DOM node has not yet mounted.

        """
        pending_retry[0] = False
        if destroyed[0] or setup_done[0] or not _environment_module.is_live_client():
            return
        host = _get_host()
        if host is None:
            return
        target = _resolve_log_node()
        if target is None:
            if remaining > 0:
                pending_retry[0] = True
                try:
                    host.schedule_macro_task(lambda: _setup_observers(remaining - 1))
                except Exception:
                    pending_retry[0] = False
            return
        setup_done[0] = True
        ffi = _get_ffi()
        growth_callback: Any = _on_growth
        if ffi is not None:
            try:
                proxy = ffi.create_proxy(_on_growth)
            except Exception:
                proxy = None
            if proxy is not None:
                proxies.append(proxy)
                proxy_ffi[0] = ffi
                growth_callback = proxy
        for kind, options in (
            ("MutationObserver", {"childList": True, "subtree": True, "characterData": True}),
            ("ResizeObserver", None),
        ):
            try:
                getter = host.create_js_global_getter(kind)
                ctor = getter()
            except Exception:
                ctor = None
            if ctor is None:
                continue
            try:
                observer = _instantiate(ctor, growth_callback)
            except Exception:
                continue
            if observer is None:
                continue
            observers.append(observer)
            converted_options = options
            if options is not None and ffi is not None:
                try:
                    converted_options = ffi.to_js(options)
                except Exception:
                    converted_options = options
            observe = getattr(observer, "observe", None)
            if not callable(observe):
                continue
            try:
                if converted_options is not None:
                    observe(target, converted_options)
                else:
                    observe(target)
            except TypeError:
                with contextlib.suppress(Exception):
                    observe(target)
            except Exception:
                pass
        add_listener = getattr(host, "add_window_event_listener", None)
        if callable(add_listener):
            try:
                remover = add_listener("resize", _on_growth)
            except Exception:
                remover = None
            if callable(remover):
                window_removers.append(remover)

    if isinstance(scroll_trigger, SignalBase) and live_at_setup:
        with contextlib.suppress(Exception):
            consumers.append(scroll_trigger.on_after_updating(lambda _v=None: _on_growth()))

    def _schedule_observers() -> None:
        """Schedule observer registration once the log element is rendered."""
        if destroyed[0] or setup_done[0] or pending_retry[0] or not _environment_module.is_live_client():
            return
        host_port = _get_host()
        scheduled = False
        if host_port is not None:
            pending_retry[0] = True
            try:
                host_port.schedule_macro_task(_setup_observers)
                scheduled = True
            except Exception:
                pending_retry[0] = False
        if not scheduled:
            _setup_observers(0)

    if live_at_setup:
        on_after_rendering(_schedule_observers)
        on_mounted(_schedule_observers)

    def _on_destroy() -> None:
        """Tear down observers, listeners, proxies, and consumers."""
        destroyed[0] = True
        pending_retry[0] = False
        for observer in observers:
            disconnect = getattr(observer, "disconnect", None)
            if callable(disconnect):
                with contextlib.suppress(Exception):
                    disconnect()
        observers.clear()
        for remover in window_removers:
            with contextlib.suppress(Exception):
                remover()
        window_removers.clear()
        ffi = proxy_ffi[0] if proxy_ffi[0] is not None else (_get_ffi() if proxies else None)
        if ffi is not None:
            for proxy in proxies:
                with contextlib.suppress(Exception):
                    ffi.destroy_proxy(proxy)
        proxies.clear()
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)
        consumers.clear()

    _register_before_destroy_chained(_on_destroy)

    slot_content = context.slots("default", fallback=lambda: None)
    log_children: list[Any] = []
    if slot_content is not None:
        log_children = list(slot_content) if isinstance(slot_content, (list, tuple)) else [slot_content]

    def _make_jump_button() -> Any:
        """Build the jump-to-bottom button element.

        Returns:
            The rendered jump button element.

        """
        return create_element(
            "button",
            {
                "type": "button",
                "class": cls_attr(_JUMP_BUTTON_CLASS, props.get("cls_jump_button", None)),
                event("click"): _on_jump_click,
            },
            use_computed(_jump_label_value),
        )

    log_el = create_element(
        "div",
        {
            "id": log_id,
            "role": "log",
            "aria-label": use_computed(_aria_label_value),
            "aria-live": "polite",
            "data-pinned": use_computed(_pinned_text),
            "class": cls_attr(_LIST_CLASS, props.get("cls_list", None)),
            event("scroll"): _on_scroll,
        },
        *log_children,
    )
    log_ref[0] = log_el
    jump_case = use_computed(lambda: not bool(is_pinned.value))
    root_attrs: dict[str, Any] = {
        "class": cls_attr(_ROOT_CLASS, props.get("cls", None)),
        "data-pinned": use_computed(_pinned_text),
    }
    return create_element(
        "div",
        root_attrs,
        log_el,
        switch({"case": jump_case, "generator": _make_jump_button}),
    )
