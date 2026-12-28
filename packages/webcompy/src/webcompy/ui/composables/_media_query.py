"""Media-query composable exposing a port-backed read-only signal."""

from __future__ import annotations

import warnings
from typing import Any

from webcompy.signal import ReadonlySignal, Signal, readonly


def _active_context() -> Any | None:
    from webcompy.components._hooks import _active_component_context

    try:
        return _active_component_context.get()
    except LookupError:
        return None


def _is_server_media_port(port: Any) -> bool:
    return type(port).__name__ == "ServerMediaQueryPort"


def use_media_query(query: str, *, default: bool = False) -> ReadonlySignal[bool]:
    """Return a read-only signal tracking a media query.

    Must be called inside component setup. Outside setup a
    ``UserWarning`` is emitted and a read-only signal seeded with
    ``default`` is returned without subscribing. During server
    rendering the signal is seeded with ``default`` without
    subscribing. In a live client the signal is seeded from the
    resolved media query port and updated through its subscription,
    which is removed when the component is destroyed, including when
    async setup fails or is cancelled.

    Args:
        query: Media query string to observe.
        default: Value used on the server before any match is known.

    Returns:
        A read-only signal holding the current match state.

    """
    if _active_context() is None:
        warnings.warn(
            "use_media_query() called outside component setup; returning default without subscribing",
            UserWarning,
            stacklevel=2,
        )
        return readonly(Signal(bool(default)))

    from webcompy.components._hooks import _register_before_destroy_chained
    from webcompy.di import inject
    from webcompy.ports._keys import MEDIA_QUERY_PORT_KEY

    try:
        port = inject(MEDIA_QUERY_PORT_KEY, default=None)
    except Exception:
        port = None
    if port is None or _is_server_media_port(port):
        return readonly(Signal(bool(default)))

    inner: Signal[bool] = Signal(bool(port.matches(query)))

    def _on_change(value: bool) -> None:
        inner.value = bool(value)

    unsubscribe = port.subscribe(query, _on_change)
    _register_before_destroy_chained(unsubscribe)
    return readonly(inner)


__all__ = ["use_media_query"]
