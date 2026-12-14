"""Worker-side remote host port for timers, window events, clipboard, and downloads."""

from __future__ import annotations

import asyncio
import itertools
import sys
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, TypeVar, overload

from webcompy.exception import WebComPyException
from webcompy.ports._host import HostPort
from webcompy.ports._remote._protocol import make_clipboard_write_message, make_download_message

if TYPE_CHECKING:
    from webcompy.ports._remote._dom import RemoteDOMPort
    from webcompy.ports._remote._transport import RemoteTransport

T_co = TypeVar("T_co", covariant=True)


class _RemoteClipboardProxy:
    def __init__(self, host: RemoteHostPort) -> None:
        self._host = host

    def writeText(self, text: str) -> Awaitable[None]:
        return self._host._write_clipboard_text(text)


class _RemoteNavigatorProxy:
    def __init__(self, host: RemoteHostPort) -> None:
        self.clipboard = _RemoteClipboardProxy(host)


class _RemoteDocumentProxy:
    def __init__(self, dom_port: RemoteDOMPort) -> None:
        self._dom_port = dom_port

    @property
    def activeElement(self) -> Any:
        return self._dom_port.active_element


async def _noop_async() -> None:
    return None


class RemoteHostPort(HostPort):
    """Worker-side ``HostPort`` bridging timers, window events, clipboard, and downloads.

    Args:
        dom_port: Owning :class:`RemoteDOMPort` used to register window event
            listeners onto the ``"__win__"`` remote target.
        transport: Optional control transport; defaults to
            ``dom_port._transport`` when omitted.

    """

    def __init__(
        self,
        dom_port: RemoteDOMPort,
        transport: RemoteTransport | None = None,
    ) -> None:
        self._dom_port = dom_port
        self._transport: RemoteTransport | None = (
            transport if transport is not None else getattr(dom_port, "_transport", None)
        )
        self._timer_seq = itertools.count(1)
        self._timeouts: dict[int, asyncio.TimerHandle] = {}
        self._intervals: set[int] = set()
        self._interval_handles: dict[int, asyncio.TimerHandle] = {}
        self._clipboard_seq = itertools.count(1)
        self._pending_clipboard: dict[int, asyncio.Future[None]] = {}
        self._navigator_proxy: _RemoteNavigatorProxy | None = None
        self._document_proxy: _RemoteDocumentProxy | None = None
        self._disposed = False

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

    def set_timeout(self, callback: Callable[..., Any], delay_ms: float) -> int:
        """Schedule a one-shot worker timer executing ``callback`` after ``delay_ms``.

        Args:
            callback: Callback invoked when the timeout expires.
            delay_ms: Delay in milliseconds before execution.

        Returns:
            Timer identifier that can be passed to :meth:`clear_timeout`.

        """
        timer_id = next(self._timer_seq)
        if self._disposed:
            return timer_id
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return timer_id
        delay_s = max(0.0, float(delay_ms)) / 1000.0

        def _fire() -> None:
            self._timeouts.pop(timer_id, None)
            if not self._disposed:
                callback()

        self._timeouts[timer_id] = loop.call_later(delay_s, _fire)
        return timer_id

    def clear_timeout(self, timer_id: int) -> None:
        """Cancel a timer scheduled via :meth:`set_timeout`.

        Args:
            timer_id: Identifier returned by :meth:`set_timeout`.

        """
        handle = self._timeouts.pop(timer_id, None)
        if handle is not None:
            handle.cancel()

    def set_interval(self, callback: Callable[..., Any], interval_ms: float) -> int:
        """Schedule a repeating worker timer executing ``callback`` every ``interval_ms``.

        Args:
            callback: Callback invoked on each interval tick.
            interval_ms: Interval period in milliseconds.

        Returns:
            Interval identifier that can be passed to :meth:`clear_interval`.

        """
        timer_id = next(self._timer_seq)
        if self._disposed:
            return timer_id
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return timer_id
        delay_s = max(0.001, float(interval_ms) / 1000.0)
        self._intervals.add(timer_id)

        def _tick() -> None:
            if self._disposed or timer_id not in self._intervals:
                self._interval_handles.pop(timer_id, None)
                return
            self._interval_handles[timer_id] = loop.call_later(delay_s, _tick)
            callback()

        self._interval_handles[timer_id] = loop.call_later(delay_s, _tick)
        return timer_id

    def clear_interval(self, timer_id: int) -> None:
        """Cancel a repeating timer scheduled via :meth:`set_interval`.

        Args:
            timer_id: Identifier returned by :meth:`set_interval`.

        """
        self._intervals.discard(timer_id)
        handle = self._interval_handles.pop(timer_id, None)
        if handle is not None:
            handle.cancel()

    def add_window_event_listener(self, event_type: str, handler: Any) -> Callable[[], None]:
        """Register a window listener over the remote ``"__win__"`` target.

        Args:
            event_type: Window event name (e.g. ``"resize"``, ``"scroll"``).
            handler: Callback invoked when the host forwards the event.

        Returns:
            Cleanup callable emitting ``off`` for the window listener.

        """
        return self._dom_port._add_window_event_listener(event_type, handler)

    def _write_clipboard_text(self, text: str) -> Awaitable[None]:
        if self._transport is None:
            return _noop_async()
        req_id = next(self._clipboard_seq)
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            self._transport.send_control(make_clipboard_write_message(req_id, str(text)))
            return _noop_async()
        fut: asyncio.Future[None] = loop.create_future()
        self._pending_clipboard[req_id] = fut
        fut.add_done_callback(lambda _f, _id=req_id: self._pending_clipboard.pop(_id, None))
        try:
            self._transport.send_control(make_clipboard_write_message(req_id, str(text)))
        except BaseException:
            self._pending_clipboard.pop(req_id, None)
            raise
        return fut

    def resolve_clipboard_ack(self, req_id: int, ok: bool, error: str | None = None) -> None:
        """Complete an in-flight ``clipboard_write`` request from ``clipboard_ack``.

        Args:
            req_id: Request identifier matching the outbound ``clipboard_write``.
            ok: Whether the host clipboard write succeeded.
            error: Optional error description when ``ok`` is ``False``.

        """
        fut = self._pending_clipboard.pop(req_id, None)
        if fut is None or fut.done():
            return
        if ok:
            fut.set_result(None)
        else:
            fut.set_exception(WebComPyException(error or "Clipboard write failed"))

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
        """Return a proxy getter for supported worker globals such as ``navigator`` and ``document``.

        For ``"navigator"``, returns a proxy exposing ``clipboard.writeText``
        bridged across the control channel; for ``"document"``, returns a proxy
        exposing ``activeElement`` tracked by :class:`RemoteDOMPort`; other
        unsupported globals return ``wrapper(None)`` or ``default``.

        Args:
            name: Global property name.
            wrapper: Optional transform invoked with the resolved value.
            default: Fallback value returned when the global is unsupported.

        Returns:
            Zero-argument callable returning the bridged global or fallback.

        """
        if name == "navigator":
            if self._navigator_proxy is None:
                self._navigator_proxy = _RemoteNavigatorProxy(self)
            nav = self._navigator_proxy
            return lambda: wrapper(nav) if wrapper is not None else nav
        if name == "document":
            if self._document_proxy is None:
                self._document_proxy = _RemoteDocumentProxy(self._dom_port)
            doc_proxy = self._document_proxy
            return lambda: wrapper(doc_proxy) if wrapper is not None else doc_proxy

        def _getter() -> Any:
            if wrapper is not None:
                return wrapper(None)
            return default

        return _getter

    def trigger_download(
        self,
        data: bytes | memoryview,
        filename: str,
        mime_type: str = "application/octet-stream",
    ) -> None:
        """Transfer binary bytes to the main thread to trigger a file download.

        Args:
            data: Binary file content as ``bytes`` or ``memoryview``.
            filename: Suggested download filename passed to ``<a download>``.
            mime_type: MIME type for the constructed host ``Blob``.

        Raises:
            WebComPyException: When no control transport is attached to this port.

        """
        if self._transport is None:
            raise WebComPyException("RemoteHostPort requires a RemoteTransport to trigger downloads")
        raw_bytes = bytes(data)
        buf: Any = raw_bytes
        if sys.platform == "emscripten":
            from pyodide.ffi import to_js  # type: ignore[import-not-found]

            js_u8 = to_js(raw_bytes)
            if js_u8.byteOffset == 0 and js_u8.byteLength == js_u8.buffer.byteLength:
                buf = js_u8.buffer
            else:
                buf = js_u8.slice().buffer
        self._transport.send_control(
            make_download_message(filename, mime_type, buf),
            transfer=[buf],
        )

    def dispose(self) -> None:
        """Cancel all worker timers and reject pending clipboard requests."""
        self._disposed = True
        for handle in list(self._timeouts.values()):
            handle.cancel()
        self._timeouts.clear()
        self._intervals.clear()
        for handle in list(self._interval_handles.values()):
            handle.cancel()
        self._interval_handles.clear()
        for fut in list(self._pending_clipboard.values()):
            if not fut.done():
                fut.cancel()
        self._pending_clipboard.clear()


WorkerHostPort = RemoteHostPort
