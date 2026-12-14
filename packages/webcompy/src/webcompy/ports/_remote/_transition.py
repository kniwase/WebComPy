"""Worker-side remote transition port coordinating double-rAF and host computed styles."""

from __future__ import annotations

import asyncio
import itertools
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from webcompy.ports._dom import DOMNode
from webcompy.ports._remote._protocol import make_q_style_message, make_raf2_message
from webcompy.ports._transition import TransitionPort, TransitionStyle

if TYPE_CHECKING:
    from webcompy.ports._remote._dom import RemoteDOMPort
    from webcompy.ports._remote._transport import RemoteTransport


class _RemoteComputedTransitionStyle:
    def __init__(self, properties: Mapping[str, Any] | None = None) -> None:
        self._properties: dict[str, str] = {}
        if properties is not None:
            for k, v in properties.items():
                key = str(k)
                val = "" if v is None else str(v)
                self._properties[key] = val
                kebab = key.replace("_", "-")
                if kebab not in self._properties:
                    self._properties[kebab] = val

    def get_property_value(self, name: str) -> str:
        if name in self._properties:
            return self._properties[name]
        return self._properties.get(name.replace("-", "_"), "")


class RemoteTransitionPort(TransitionPort):
    """Worker-side ``TransitionPort`` bridging double-rAF frames and computed styles.

    Args:
        dom_port: Optional :class:`RemoteDOMPort` flushed before scheduling
            animation frames or querying computed styles. When omitted, operates
            as a disabled baseline stub for isolated unit checks.
        transport: Optional :class:`RemoteTransport` carrying ``raf2`` and
            ``q_style`` control messages. Defaults to ``dom_port._transport``
            when ``dom_port`` is provided.

    """

    requires_async_computed_style: bool = True

    def __init__(
        self,
        dom_port: RemoteDOMPort | None = None,
        transport: RemoteTransport | None = None,
    ) -> None:
        self._dom_port = dom_port
        self._transport: RemoteTransport | None = (
            transport
            if transport is not None
            else (getattr(dom_port, "_transport", None) if dom_port is not None else None)
        )
        self._req_seq = itertools.count(1)
        self._timer_seq = itertools.count(1)
        self._raf_callbacks: dict[int, Callable[[], Any]] = {}
        self._timeouts: dict[int, asyncio.TimerHandle] = {}
        self._style_queries: dict[int, asyncio.Future[TransitionStyle]] = {}
        self._disposed = False

    @property
    def enabled(self) -> bool:
        """Return whether transitions can animate over an attached host transport."""
        return self._dom_port is not None and self._transport is not None and not self._disposed

    def schedule_next_frame(self, callback: Callable[[], Any]) -> Callable[[], None]:
        """Flush DOM patches and request a host double-``requestAnimationFrame`` tick.

        Args:
            callback: Callable executed when ``raf2_done`` arrives.

        Returns:
            Idempotent cancel function suppressing execution if canceled first.

        """
        if not self.enabled or self._dom_port is None or self._transport is None:
            return lambda: None
        self._dom_port.flush()
        req_id = next(self._req_seq)
        self._raf_callbacks[req_id] = callback
        self._transport.send_control(make_raf2_message(req_id))

        def _cancel() -> None:
            self._raf_callbacks.pop(req_id, None)

        return _cancel

    def handle_raf2_done(self, req_id: int) -> None:
        """Invoke the callback registered for ``req_id`` upon host ``raf2_done``.

        Args:
            req_id: Request identifier echoed by the main thread.

        """
        cb = self._raf_callbacks.pop(req_id, None)
        if cb is not None and not self._disposed:
            try:
                cb()
            finally:
                if self._dom_port is not None:
                    self._dom_port.flush()

    def schedule_timeout(
        self,
        callback: Callable[[], Any],
        delay_ms: float,
    ) -> Callable[[], None]:
        """Schedule a fallback timeout on the worker asyncio event loop.

        Args:
            callback: Callable invoked when ``delay_ms`` elapses.
            delay_ms: Delay duration in milliseconds.

        Returns:
            Idempotent cancellation callable.

        """
        if not self.enabled:
            return lambda: None
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return lambda: None
        timer_id = next(self._timer_seq)
        delay_s = max(0.0, float(delay_ms)) / 1000.0

        def _fire() -> None:
            self._timeouts.pop(timer_id, None)
            if not self._disposed:
                callback()
                if self._dom_port is not None:
                    self._dom_port.flush()

        self._timeouts[timer_id] = loop.call_later(delay_s, _fire)

        def _cancel() -> None:
            handle = self._timeouts.pop(timer_id, None)
            if handle is not None:
                handle.cancel()

        return _cancel

    def get_computed_style(self, node: DOMNode) -> TransitionStyle:
        """Return an empty fallback style for synchronous callers."""
        return _RemoteComputedTransitionStyle()

    async def resolve_computed_style(self, node: DOMNode) -> TransitionStyle:
        """Flush pending DOM patches and query host computed styles via ``q_style``.

        Args:
            node: Target shadow DOM node whose computed CSS values are inspected.

        Returns:
            Resolved :class:`TransitionStyle` wrapper populated from ``q_style_res``.

        """
        if not self.enabled or self._dom_port is None or self._transport is None:
            return _RemoteComputedTransitionStyle()
        node_id = getattr(node, "_id", None)
        if not isinstance(node_id, str) or not node_id:
            return _RemoteComputedTransitionStyle()
        self._dom_port.flush()
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return _RemoteComputedTransitionStyle()
        req_id = next(self._req_seq)
        fut: asyncio.Future[TransitionStyle] = loop.create_future()
        self._style_queries[req_id] = fut
        try:
            self._transport.send_control(make_q_style_message(req_id, node_id))
            return await fut
        finally:
            self._style_queries.pop(req_id, None)

    def handle_q_style_res(self, req_id: int, style: Mapping[str, Any] | None) -> None:
        """Complete an in-flight computed-style query upon receiving ``q_style_res``.

        Args:
            req_id: Request identifier echoed by the host.
            style: Dictionary of CSS property strings reported by the host.

        """
        fut = self._style_queries.pop(req_id, None)
        if fut is not None and not fut.done():
            fut.set_result(_RemoteComputedTransitionStyle(style))

    def dispose(self) -> None:
        """Cancel pending animation frames, fallback timers, and style queries."""
        self._disposed = True
        self._raf_callbacks.clear()
        for handle in list(self._timeouts.values()):
            handle.cancel()
        self._timeouts.clear()
        for fut in list(self._style_queries.values()):
            if not fut.done():
                fut.cancel()
        self._style_queries.clear()
