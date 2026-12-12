"""Host port for App Workers delegating macrotasks, window events, and inert globals."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar, overload

from webcompy.ports._host import HostPort

if TYPE_CHECKING:
    from webcompy.ports._remote._dom import RemoteDOMPort

T_co = TypeVar("T_co", covariant=True)


class WorkerHostPort(HostPort):
    """``HostPort`` running inside an App Worker over ``RemoteDOMPort``.

    Args:
        dom_port: Owning :class:`RemoteDOMPort` used to bridge window event listeners
            onto the ``"__win__"`` remote target.

    """

    def __init__(self, dom_port: RemoteDOMPort) -> None:
        self._dom_port = dom_port

    def schedule_macro_task(self, callback: Callable[..., Any]) -> None:
        """Schedule ``callback`` on the active event loop or run immediately if none exists.

        Args:
            callback: Zero-argument callback to defer.

        """
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            callback()
            return
        loop.call_soon(callback)

    def add_window_event_listener(self, event_type: str, handler: Any) -> Callable[[], None]:
        """Register a window listener over the remote ``"__win__"`` target.

        Args:
            event_type: Window event name (e.g. ``"resize"``, ``"scroll"``).
            handler: Callback invoked when the host forwards the event.

        Returns:
            Cleanup callable emitting ``off`` for the window listener.

        """
        return self._dom_port._add_window_event_listener(event_type, handler)

    @overload
    def create_js_global_getter(self, name: str, *, wrapper: Callable[[Any | None], T_co]) -> Callable[[], T_co]: ...
    @overload
    def create_js_global_getter(self, name: str, *, default: T_co) -> Callable[[], Any | T_co]: ...
    @overload
    def create_js_global_getter(self, name: str) -> Callable[[], Any | None]: ...
    def create_js_global_getter(
        self,
        name: str,
        *,
        wrapper: Callable[[Any | None], Any] | None = None,
        default: Any = None,
    ) -> Callable[[], Any]:
        """Return an inert getter because App Workers do not expose ``window``.

        Args:
            name: Global property name.
            wrapper: Optional transform invoked with ``None``.
            default: Fallback value returned when ``wrapper`` is omitted.

        Returns:
            Zero-argument callable returning ``wrapper(None)`` or ``default``.

        """

        def _getter() -> Any:
            if wrapper is not None:
                return wrapper(None)
            return default

        return _getter
