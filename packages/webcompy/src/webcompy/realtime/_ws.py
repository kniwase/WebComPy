"""WebSocket composable and its connection handles."""

from __future__ import annotations

import dataclasses
import warnings
import weakref
from collections.abc import AsyncIterator, Callable
from typing import TYPE_CHECKING, Any, TypeVar, cast, overload

from webcompy.aio._stream import _StreamQueue
from webcompy.di._keys import _REALTIME_CONNECTION_REGISTRY_KEY
from webcompy.di._scope import _get_app_di_scope
from webcompy.ports._keys import WEBSOCKET_PORT_KEY
from webcompy.realtime._registry import (
    _STOP,
    CloseInfo,
    ConnectionState,
    _RealtimeRegistry,
    _ws_send,
)
from webcompy.signal import Signal
from webcompy.utils._environment import is_live_client

if TYPE_CHECKING:
    from webcompy.realtime._typed import TypedWebSocketHandle

T = TypeVar("T")

_SSR_MSG = "webcompy realtime: use_websocket called outside the browser; returning an empty closed handle"
_NO_SCOPE_MSG = "webcompy realtime: use_websocket called with no app DI scope; returning a private connection"
_NO_PORT_MSG = "webcompy realtime: use_websocket called with no WebSocketPort; returning an empty closed handle"
_CLOSED_SEND_MSG = "webcompy realtime: use_websocket.send called on a closed handle; discarding the message"


class WebSocketHandle:
    """Async iterator and connection handle for a WebSocket subscription.

    Iterating yields received text messages in arrival order. ``close()``
    detaches only this handle's subscription.

    Args:
        state: Signal exposing the shared connection state.
        last_close: Signal exposing the most recent close information.
        queue: Per-subscription queue of received messages.
        detach: Callback releasing this handle's subscription.
        send: Callback forwarding text messages to the shared connection.
        force_close: Optional callback forcing an abnormal close.

    Attributes:
        state: Signal exposing the :class:`ConnectionState` of the
            shared connection.
        last_close: Signal exposing the most recent close information,
            or ``None`` before the first close.

    """

    def __init__(
        self,
        state: Signal[ConnectionState],
        last_close: Signal[CloseInfo | None],
        queue: _StreamQueue[Any],
        detach: Callable[[], None],
        send: Callable[[str], None],
        force_close: Callable[[int, str], None] | None = None,
    ) -> None:
        self._state = state
        self._last_close = last_close
        self._queue = queue
        self._detach = detach
        self._send = send
        self._force_close = force_close
        self._closed = False
        self._finalizer = weakref.finalize(self, detach)

    @property
    def state(self) -> Signal[ConnectionState]:
        """The state of the underlying connection.

        Returns:
            A signal exposing :class:`ConnectionState`.

        """
        return self._state

    @property
    def last_close(self) -> Signal[CloseInfo | None]:
        """Information about the most recent close event.

        Returns:
            A signal holding a :class:`CloseInfo`, or ``None`` before the
            first close.

        """
        return self._last_close

    def send(self, data: str) -> None:
        """Send a text message over the shared connection.

        Args:
            data: The message to send.

        """
        if self._closed:
            warnings.warn(_CLOSED_SEND_MSG, UserWarning, stacklevel=2)
            return
        self._send(data)

    def force_close(self, code: int = 4000, reason: str = "") -> None:
        """Force an abnormal close so the reconnect loop engages.

        The underlying socket is closed with a non-normal close code (default
        ``4000``) while this subscription stays attached; the connection
        transitions to ``RECONNECTING`` and reconnects. No-op when this handle
        is already closed. A no-op (with a warning) outside the browser.

        Args:
            code: Close code to report. Defaults to ``4000``.
            reason: Close reason text.

        """
        if self._closed or self._force_close is None:
            return
        self._force_close(code, reason)

    def __aiter__(self) -> AsyncIterator[str]:
        return self

    async def __anext__(self) -> str:
        if self._closed:
            raise StopAsyncIteration
        item = await self._queue.get()
        if item is _STOP or self._closed:
            self._closed = True
            raise StopAsyncIteration
        return item

    def close(self) -> None:
        """Detach this subscription and stop iteration.

        Idempotent: closing an already closed handle is a no-op.
        """
        if self._closed:
            return
        self._closed = True
        self._detach()
        self._state.value = ConnectionState.CLOSED
        self._queue.put_nowait(_STOP)


class _BinaryWebSocketHandle(WebSocketHandle):
    def __init__(
        self,
        state: Signal[ConnectionState],
        last_close: Signal[CloseInfo | None],
        queue: _StreamQueue[Any],
        detach: Callable[[], None],
        send: Callable[[str | bytes], None],
        force_close: Callable[[int, str], None] | None = None,
    ) -> None:
        super().__init__(state, last_close, queue, detach, send, force_close)  # type: ignore[arg-type]
        self._binary_send = send

    def send(self, data: str | bytes) -> None:  # type: ignore[override]
        if self._closed:
            warnings.warn(_CLOSED_SEND_MSG, UserWarning, stacklevel=2)
            return
        self._binary_send(data)

    def __aiter__(self) -> AsyncIterator[Any]:
        return self

    async def __anext__(self) -> Any:
        return await super().__anext__()


def _get_or_create_registry() -> _RealtimeRegistry | None:
    scope = _get_app_di_scope()
    if scope is None:
        return None
    existing = scope.inject(_REALTIME_CONNECTION_REGISTRY_KEY, default=None)
    if existing is None:
        existing = _RealtimeRegistry()
        scope.provide(_REALTIME_CONNECTION_REGISTRY_KEY, existing)
    return existing


def _register_destroy_detach(detach: Callable[[], None]) -> None:
    from webcompy.components._hooks import _register_before_destroy_chained

    _register_before_destroy_chained(detach)


def _open_shared(
    registry: _RealtimeRegistry,
    url: str,
    protocols: tuple[str, ...],
    *,
    max_queue: int | None,
    port: Any,
    reconnect: bool,
    base_delay: float,
    max_delay: float,
    max_attempts: int | None,
    buffer_while_disconnected: bool,
    accept_binary: bool = False,
) -> WebSocketHandle:
    state: Signal[ConnectionState] = Signal(ConnectionState.CONNECTING)
    last_close: Signal[CloseInfo | None] = Signal(None)
    key_component = (url, tuple(sorted(protocols)))

    def _set_state(value: ConnectionState) -> None:
        state.value = value

    def _set_close_info(value: CloseInfo | None) -> None:
        last_close.value = value

    def _open_fn(**callbacks: Any) -> Any:
        return port.open(url, protocols=protocols, **callbacks)

    sub, conn = registry.subscribe_ws(
        "ws",
        key_component,
        max_queue=max_queue,
        on_state=_set_state,
        on_close_info=_set_close_info,
        open_fn=_open_fn,
        reconnect=reconnect,
        base_delay=base_delay,
        max_delay=max_delay,
        max_attempts=max_attempts,
        buffer_while_disconnected=buffer_while_disconnected,
        accept_binary=accept_binary,
    )

    def _detach() -> None:
        registry.unsubscribe_ws("ws", key_component, sub)

    handle_cls = _BinaryWebSocketHandle if accept_binary else WebSocketHandle
    handle = handle_cls(
        state,
        last_close,
        sub.queue,
        _detach,
        lambda data: _ws_send(conn, data),
        lambda code, reason: registry._ws_abort(conn, code, reason),
    )
    _register_destroy_detach(handle.close)
    return handle


def _validate_ws_options(
    *,
    protocols: tuple[str, ...] | None,
    max_queue: int | None,
    reconnect_base_delay: float,
    reconnect_max_delay: float,
    reconnect_max_attempts: int | None,
) -> tuple[str, ...]:
    if isinstance(protocols, str):
        raise TypeError("use_websocket: 'protocols' must be a tuple of strings, not a bare string")
    if protocols is not None and any(not isinstance(p, str) or not p for p in protocols):
        raise TypeError("use_websocket: 'protocols' must contain only non-empty strings")
    if max_queue is not None:
        if isinstance(max_queue, bool) or not isinstance(max_queue, int):
            raise TypeError("use_websocket: 'max_queue' must be an int greater than or equal to 1 or None")
        if max_queue < 1:
            raise ValueError("use_websocket: 'max_queue' must be an int greater than or equal to 1 or None")
    for name, value in (("reconnect_base_delay", reconnect_base_delay), ("reconnect_max_delay", reconnect_max_delay)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"use_websocket: '{name}' must be a number greater than 0")
        if value <= 0:
            raise ValueError(f"use_websocket: '{name}' must be a number greater than 0")
    if reconnect_max_attempts is not None and (
        isinstance(reconnect_max_attempts, bool) or not isinstance(reconnect_max_attempts, int)
    ):
        raise TypeError("use_websocket: 'reconnect_max_attempts' must be an int greater than or equal to 1 or None")
    if reconnect_max_attempts is not None and reconnect_max_attempts < 1:
        raise ValueError("use_websocket: 'reconnect_max_attempts' must be an int greater than or equal to 1 or None")
    return tuple(protocols or ())


def _build_ssr_handle(*, accept_binary: bool = False) -> WebSocketHandle:
    state: Signal[ConnectionState] = Signal(ConnectionState.CLOSED)
    last_close: Signal[CloseInfo | None] = Signal(None)
    queue: _StreamQueue[Any] = _StreamQueue(None)
    queue.put_nowait(_STOP)

    def _detach() -> None:
        pass

    def _send(data: str | bytes) -> None:
        warnings.warn(_CLOSED_SEND_MSG, UserWarning, stacklevel=2)

    def _force_close(code: int, reason: str) -> None:
        warnings.warn(_CLOSED_SEND_MSG, UserWarning, stacklevel=2)

    if accept_binary:
        return _BinaryWebSocketHandle(state, last_close, queue, _detach, _send, _force_close)
    return WebSocketHandle(state, last_close, queue, _detach, _send, _force_close)


def _open_websocket(
    url: str,
    *,
    protocols: tuple[str, ...] | None = None,
    max_queue: int | None = None,
    reconnect: bool = True,
    reconnect_base_delay: float = 1.0,
    reconnect_max_delay: float = 30.0,
    reconnect_max_attempts: int | None = None,
    buffer_while_disconnected: bool = False,
    accept_binary: bool = False,
    warn_on_noop: bool = True,
) -> WebSocketHandle:
    from webcompy.di import inject

    protocol_tuple = _validate_ws_options(
        protocols=protocols,
        max_queue=max_queue,
        reconnect_base_delay=reconnect_base_delay,
        reconnect_max_delay=reconnect_max_delay,
        reconnect_max_attempts=reconnect_max_attempts,
    )
    port = inject(WEBSOCKET_PORT_KEY, default=None)
    if port is None:
        if warn_on_noop:
            warnings.warn(_NO_PORT_MSG, UserWarning, stacklevel=3)
        return _build_ssr_handle(accept_binary=accept_binary)
    if not is_live_client() and getattr(port, "noop", False):
        if warn_on_noop:
            warnings.warn(_SSR_MSG, UserWarning, stacklevel=3)
        return _build_ssr_handle(accept_binary=accept_binary)
    registry = _get_or_create_registry()
    if registry is None:
        if warn_on_noop:
            warnings.warn(_NO_SCOPE_MSG, UserWarning, stacklevel=3)
        registry = _RealtimeRegistry()
    return _open_shared(
        registry,
        url,
        protocol_tuple,
        max_queue=max_queue,
        port=port,
        reconnect=reconnect,
        base_delay=reconnect_base_delay,
        max_delay=reconnect_max_delay,
        max_attempts=reconnect_max_attempts,
        buffer_while_disconnected=buffer_while_disconnected,
        accept_binary=accept_binary,
    )


def _use_websocket_binary(
    url: str,
    *,
    protocols: tuple[str, ...] | None = None,
    max_queue: int | None = None,
    reconnect: bool = True,
    reconnect_base_delay: float = 1.0,
    reconnect_max_delay: float = 30.0,
    reconnect_max_attempts: int | None = None,
    buffer_while_disconnected: bool = False,
) -> _BinaryWebSocketHandle:
    return cast(
        "_BinaryWebSocketHandle",
        _open_websocket(
            url,
            protocols=protocols,
            max_queue=max_queue,
            reconnect=reconnect,
            reconnect_base_delay=reconnect_base_delay,
            reconnect_max_delay=reconnect_max_delay,
            reconnect_max_attempts=reconnect_max_attempts,
            buffer_while_disconnected=buffer_while_disconnected,
            accept_binary=True,
            warn_on_noop=False,
        ),
    )


@overload
def use_websocket(
    url: str,
    *,
    protocols: tuple[str, ...] | None = None,
    max_queue: int | None = None,
    reconnect: bool = True,
    reconnect_base_delay: float = 1.0,
    reconnect_max_delay: float = 30.0,
    reconnect_max_attempts: int | None = None,
    buffer_while_disconnected: bool = False,
    message_type: None = None,
    strict: bool = True,
) -> WebSocketHandle: ...


@overload
def use_websocket(
    url: str,
    *,
    protocols: tuple[str, ...] | None = None,
    max_queue: int | None = None,
    reconnect: bool = True,
    reconnect_base_delay: float = 1.0,
    reconnect_max_delay: float = 30.0,
    reconnect_max_attempts: int | None = None,
    buffer_while_disconnected: bool = False,
    message_type: type[T],
    strict: bool = True,
) -> TypedWebSocketHandle[T]: ...


def use_websocket(
    url: str,
    *,
    protocols: tuple[str, ...] | None = None,
    max_queue: int | None = None,
    reconnect: bool = True,
    reconnect_base_delay: float = 1.0,
    reconnect_max_delay: float = 30.0,
    reconnect_max_attempts: int | None = None,
    buffer_while_disconnected: bool = False,
    message_type: type[T] | None = None,
    strict: bool = True,
) -> WebSocketHandle | TypedWebSocketHandle[T]:
    """Open a WebSocket connection and return its connection handle.

    The handle is an ``AsyncIterator[str]`` yielding every received text
    message in arrival order (occurrence semantics). ``.state`` is a signal
    exposing ``ConnectionState`` (including ``RECONNECTING`` while a dropped
    connection is being re-established); ``.last_close`` is a signal holding
    a ``CloseInfo`` for the most recent close event. ``.send(data)`` sends one
    text frame; while disconnected it warns and discards by default, or
    buffers FIFO (flushed on reopen) when ``buffer_while_disconnected=True``.
    ``.close()`` detaches only the caller's own subscription.

    Subscriptions with the same URL and subprotocols inside one app DI scope
    share a single underlying connection. The first subscriber's reconnection
    parameters apply to the shared connection.

    Outside live-client contexts, a connection is opened only when the resolved
    ``WebSocketPort`` is a real implementation (e.g., a testing fake); with
    the server no-op port (or no port at all) an immediately-finished empty
    handle with ``state == CLOSED`` is returned and a warning is emitted.

    When ``message_type`` is a dataclass type, the handle becomes an
    ``AsyncIterator[T]`` and ``.send()`` accepts instances of ``T``: each text
    frame is a JSON object carrying the payload fields plus the
    ``__webcompy_transfer_meta__`` member (typed-response body wire mode), and
    metadata-typed fields are restored on receive. Frames that fail JSON
    parsing, type-tag validation, or schema reconstruction are skipped and
    surfaced on ``.last_error`` (a ``Signal[Exception | None]``) with a
    warning; the subscription and connection survive. Reconstruction uses
    ``strict=True`` by default (rejecting unknown or missing fields), or
    ``strict=False`` for lenient coercion. Custom types can be registered via
    ``register_realtime_type_handler`` within the app DI scope.

    Args:
        url: Endpoint URL of the WebSocket.
        protocols: Optional subprotocols offered during the handshake.
        max_queue: Optional bound on the per-subscription message queue.
        reconnect: When ``True`` (default), reconnect after a drop.
        reconnect_base_delay: Base delay in seconds before reconnecting.
            Defaults to 1.
        reconnect_max_delay: Maximum delay in seconds before reconnecting.
            Defaults to 30.
        reconnect_max_attempts: Optional bound on reconnection attempts.
        buffer_while_disconnected: When ``True``, buffer sends while
            disconnected and flush them on reopening.
        message_type: When a dataclass type is given, exchange typed messages
            of that type instead of raw text.
        strict: For typed messaging, reject unknown or missing fields when
            ``True`` (default).

    Returns:
        A :class:`WebSocketHandle`, or a typed ``TypedWebSocketHandle[T]``
        when ``message_type`` is given.

    Raises:
        TypeError: If ``message_type`` is not a dataclass type, or another
            parameter has an invalid type.
        ValueError: If a numeric reconnection parameter is not positive.

    """
    from webcompy.realtime._typed import TypedWebSocketHandle, _get_or_create_type_registry

    def _wrap(handle: WebSocketHandle) -> WebSocketHandle | TypedWebSocketHandle[T]:
        if message_type is None:
            return handle
        return TypedWebSocketHandle(handle, message_type, strict=strict, registry=_get_or_create_type_registry())

    try:
        _validate_ws_options(
            protocols=protocols,
            max_queue=max_queue,
            reconnect_base_delay=reconnect_base_delay,
            reconnect_max_delay=reconnect_max_delay,
            reconnect_max_attempts=reconnect_max_attempts,
        )
    except ValueError as err:
        raise ValueError(str(err)) from err
    if message_type is not None and (not isinstance(message_type, type) or not dataclasses.is_dataclass(message_type)):
        raise TypeError(
            "use_websocket: 'message_type' must be a dataclass type, got "
            f"{getattr(message_type, '__name__', message_type)!r}; typed realtime messages require "
            "a top-level JSON object (typed-response body wire mode)"
        )
    if not isinstance(strict, bool):
        raise TypeError("use_websocket: 'strict' must be a bool")

    return _wrap(
        _open_websocket(
            url,
            protocols=protocols,
            max_queue=max_queue,
            reconnect=reconnect,
            reconnect_base_delay=reconnect_base_delay,
            reconnect_max_delay=reconnect_max_delay,
            reconnect_max_attempts=reconnect_max_attempts,
            buffer_while_disconnected=buffer_while_disconnected,
            accept_binary=False,
            warn_on_noop=True,
        )
    )
