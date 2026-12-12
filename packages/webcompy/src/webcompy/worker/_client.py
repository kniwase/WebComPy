"""Worker RPC client transport and connection multiplexing session."""

from __future__ import annotations

import asyncio
import contextlib
import itertools
import weakref
from collections.abc import Awaitable, Callable, Sequence
from typing import Any, TypeVar, cast

from webcompy.ports._worker import WorkerConnection, WorkerDescriptor, WorkerPort
from webcompy.rpc._contracts import RpcCall
from webcompy.rpc._envelope import _resolve_single
from webcompy.rpc._errors import INTERNAL_ERROR, SERVER_ERROR, RpcError
from webcompy.rpc._registry import ProcedureRegistry
from webcompy.rpc._stream import (
    STREAM_CANCEL_METHOD,
    STREAM_DONE_METHOD,
    STREAM_ERROR_METHOD,
    RpcStream,
    _decode_stream_item,
)
from webcompy.worker._codec import _FrameBuilder, pack_frame, unpack_frame

T = TypeVar("T")

STREAM_ITEM_METHOD = "_webcompy.stream_item"


class _WorkerRpcStream(RpcStream[T]):
    """Lazy-starting ``RpcStream`` that awaits initial worker spawn on first iteration."""

    def __init__(
        self,
        *,
        cancel: Callable[[], None] | None = None,
        decode: Callable[[Any, Any], T] | None = None,
        closed: bool = False,
        starter: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        super().__init__(cancel=cancel, decode=decode, closed=closed)
        self._starter = starter
        self._started = starter is None

    async def __anext__(self) -> T:
        if self._starter is not None and not self._started and not self._finished and not self._done:
            starter, self._starter = self._starter, None
            self._started = True
            await starter()
        return await super().__anext__()

    def close(self) -> None:
        self._starter = None
        super().close()


class _WorkerSession:
    """Shared multiplexed session over a single ``WorkerConnection``."""

    def __init__(
        self,
        *,
        connection: WorkerConnection | None = None,
        port: WorkerPort | None = None,
        worker: WorkerDescriptor | None = None,
        dedicated: bool = False,
        on_connected: Callable[[WorkerConnection], None] | None = None,
        on_closed: Callable[[WorkerConnection], None] | None = None,
    ) -> None:
        self._conn = connection
        self._port = port
        self._worker = worker
        self._dedicated = dedicated
        self._on_connected_cb = on_connected
        self._on_closed_cb = on_closed
        self._connect_lock = asyncio.Lock()
        self._id_counter = itertools.count(1)
        self._in_flight: dict[int, tuple[WorkerClient, asyncio.Future[Any]]] = {}
        self._streams: dict[int, tuple[WorkerClient, RpcStream[Any]]] = {}
        self._leases: weakref.WeakSet[WorkerClient] = weakref.WeakSet()
        self._closed = False
        if connection is not None:
            connection.on_message(self._on_message)
            connection.on_error(self._on_error)
            if on_connected is not None:
                on_connected(connection)

    @property
    def is_closed(self) -> bool:
        return self._closed

    @property
    def connection(self) -> WorkerConnection | None:
        return self._conn

    def register_lease(self, client: WorkerClient) -> None:
        self._leases.add(client)

    def unregister_lease(self, client: WorkerClient) -> None:
        self._leases.discard(client)

    def next_id(self) -> int:
        return next(self._id_counter)

    async def ensure_connected(self) -> WorkerConnection:
        if self._closed:
            raise RpcError(SERVER_ERROR, "WorkerClient connection is closed")
        if self._conn is not None:
            if not self._conn.ready:
                raise RpcError(SERVER_ERROR, "WorkerClient connection is closed")
            return self._conn
        if self._port is None or self._worker is None:
            raise RpcError(SERVER_ERROR, "WorkerClient has no WorkerPort or descriptor to spawn")
        async with self._connect_lock:
            if self._closed:
                raise RpcError(SERVER_ERROR, "WorkerClient connection is closed")
            if self._conn is not None:
                if not self._conn.ready:
                    raise RpcError(SERVER_ERROR, "WorkerClient connection is closed")
                return self._conn
            try:
                if self._dedicated:
                    dedicated_spawn = getattr(self._port, "_spawn_dedicated", None)
                    if callable(dedicated_spawn):
                        conn = await cast("Callable[[WorkerDescriptor], Awaitable[WorkerConnection]]", dedicated_spawn)(
                            self._worker
                        )
                    else:
                        conn = await self._port.spawn(self._worker)
                else:
                    conn = await self._port.spawn(self._worker)
            except RpcError as err:
                self._closed = True
                self._fail_all(err)
                raise
            except Exception as err:
                rpc_err = RpcError(SERVER_ERROR, str(err))
                self._closed = True
                self._fail_all(rpc_err)
                raise rpc_err from err
            if self._closed:
                with contextlib.suppress(Exception):
                    await conn.close()
                raise RpcError(SERVER_ERROR, "WorkerClient connection was closed during startup")
            self._conn = conn
            conn.on_message(self._on_message)
            conn.on_error(self._on_error)
            if self._on_connected_cb is not None:
                self._on_connected_cb(conn)
            return conn

    def _on_message(self, raw_frame: str, buffers: tuple[bytes, ...]) -> None:
        if self._closed:
            return
        try:
            payload = unpack_frame(raw_frame, buffers)
        except Exception as err:
            self._on_error(RpcError(SERVER_ERROR, f"Malformed worker RPC frame: {err}"))
            return
        if isinstance(payload, list):
            for entry in payload:
                self._dispatch_inbound_entry(entry)
            return
        self._dispatch_inbound_entry(payload)

    def _dispatch_inbound_entry(self, entry: Any) -> None:
        if not isinstance(entry, dict):
            return
        method = entry.get("method")
        if isinstance(method, str):
            params = entry.get("params")
            if not isinstance(params, dict):
                return
            req_id = params.get("id")
            if isinstance(req_id, bool) or not isinstance(req_id, int):
                return
            if method == STREAM_ITEM_METHOD:
                target = self._streams.get(req_id)
                if target is not None:
                    _, stream = target
                    stream._deliver_raw(params.get("data"), params.get("meta"))
                return
            if method == STREAM_DONE_METHOD:
                target = self._streams.pop(req_id, None)
                if target is not None:
                    _, stream = target
                    stream._finish()
                return
            if method == STREAM_ERROR_METHOD:
                target = self._streams.pop(req_id, None)
                if target is not None:
                    _, stream = target
                    code = params.get("code", INTERNAL_ERROR)
                    message = params.get("message", "Unknown worker error")
                    err = RpcError(
                        code if isinstance(code, int) and not isinstance(code, bool) else INTERNAL_ERROR,
                        message if isinstance(message, str) else "Unknown worker error",
                        params.get("data"),
                    )
                    stream._fail(err)
                return

        if "id" in entry:
            req_id = entry.get("id")
            if isinstance(req_id, bool) or not isinstance(req_id, int):
                return
            in_flight = self._in_flight.pop(req_id, None)
            if in_flight is not None:
                _, fut = in_flight
                if not fut.done():
                    fut.set_result(entry)
                return
            if "error" in entry:
                stream_target = self._streams.pop(req_id, None)
                if stream_target is not None:
                    _, stream = stream_target
                    err_obj = entry.get("error")
                    if (
                        isinstance(err_obj, dict)
                        and isinstance(err_obj.get("code"), int)
                        and not isinstance(err_obj.get("code"), bool)
                        and isinstance(err_obj.get("message"), str)
                    ):
                        err = RpcError(err_obj["code"], err_obj["message"], err_obj.get("data"))
                    else:
                        err = RpcError(SERVER_ERROR, "Malformed worker stream error response")
                    stream._fail(err)

    def _on_error(self, error: Exception) -> None:
        rpc_err = error if isinstance(error, RpcError) else RpcError(SERVER_ERROR, str(error))
        self._fail_all(rpc_err)
        self.close_sync()

    def _fail_all(self, error: RpcError) -> None:
        pending = list(self._in_flight.items())
        self._in_flight.clear()
        for _, (_client, fut) in pending:
            if not fut.done():
                fut.set_exception(error)

        streams = list(self._streams.items())
        self._streams.clear()
        for _, (_client, stream) in streams:
            stream._fail(error)

    def cancel_lease(self, client: WorkerClient) -> None:
        self._leases.discard(client)
        to_fail = [(req_id, fut) for req_id, (owner, fut) in self._in_flight.items() if owner is client]
        for req_id, fut in to_fail:
            self._in_flight.pop(req_id, None)
            if not fut.done():
                fut.set_exception(RpcError(SERVER_ERROR, "WorkerClient lease closed"))

        to_close = [(req_id, stream) for req_id, (owner, stream) in self._streams.items() if owner is client]
        for req_id, stream in to_close:
            self._streams.pop(req_id, None)
            if not stream._finished:
                stream.close()

    def send_stream_cancel(self, req_id: int) -> None:
        self._streams.pop(req_id, None)
        if self._closed or self._conn is None or not self._conn.ready:
            return
        raw, bufs = pack_frame(
            {
                "jsonrpc": "2.0",
                "method": STREAM_CANCEL_METHOD,
                "params": {"id": req_id},
            }
        )
        with contextlib.suppress(Exception):
            self._conn.send(raw, bufs)

    def close_sync(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._fail_all(RpcError(SERVER_ERROR, "WorkerClient connection closed"))
        for lease in list(self._leases):
            lease._closed = True
        self._leases.clear()
        conn, self._conn = self._conn, None
        on_closed, self._on_closed_cb = self._on_closed_cb, None
        if conn is not None:
            with contextlib.suppress(Exception):
                conn._close_sync()
            if on_closed is not None:
                with contextlib.suppress(Exception):
                    on_closed(conn)

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._fail_all(RpcError(SERVER_ERROR, "WorkerClient connection closed"))
        for lease in list(self._leases):
            lease._closed = True
        self._leases.clear()
        conn, self._conn = self._conn, None
        on_closed, self._on_closed_cb = self._on_closed_cb, None
        if conn is not None:
            with contextlib.suppress(Exception):
                await conn.close()
            if on_closed is not None:
                with contextlib.suppress(Exception):
                    on_closed(conn)


class WorkerClient:
    """Typed JSON-RPC transport backed by a :class:`WorkerConnection`.

    Supports unary :class:`Procedure` calls, :class:`StreamingProcedure` streams
    (including early cancellation), :func:`batch`, and :func:`notify` calls
    with automatic zero-copy transferable offloading for binary leaves.
    Calling :meth:`subscribe` raises :class:`RpcError`.

    Args:
        connection: Active :class:`WorkerConnection` communicating with a worker.
        registry: Optional :class:`ProcedureRegistry` supplying custom metadata
            type encoders/decoders.

    Attributes:
        closed: Whether this client handle has been closed or represents an SSR
            no-op placeholder.

    """

    def __init__(
        self,
        connection: WorkerConnection,
        *,
        registry: ProcedureRegistry | None = None,
    ) -> None:
        self._registry = registry or ProcedureRegistry()
        self._session = _WorkerSession(connection=connection)
        self._session.register_lease(self)
        self._release_sync: Callable[[], None] | None = None
        self._release_async: Callable[[], Awaitable[None]] | None = None
        self._closed = False
        self._ssr = False

    @classmethod
    def _from_session(
        cls,
        session: _WorkerSession,
        registry: ProcedureRegistry,
        *,
        release_sync: Callable[[], None] | None = None,
        release_async: Callable[[], Awaitable[None]] | None = None,
    ) -> WorkerClient:
        obj = cls.__new__(cls)
        obj._registry = registry
        obj._session = session
        session.register_lease(obj)
        obj._release_sync = release_sync
        obj._release_async = release_async
        obj._closed = False
        obj._ssr = False
        return obj

    @classmethod
    def _ssr_handle(cls, registry: ProcedureRegistry | None = None) -> WorkerClient:
        obj = cls.__new__(cls)
        obj._registry = registry or ProcedureRegistry()
        obj._session = _WorkerSession()
        obj._session._closed = True
        obj._release_sync = None
        obj._release_async = None
        obj._closed = True
        obj._ssr = True
        return obj

    @property
    def closed(self) -> bool:
        """Whether this client handle is closed or in SSR no-op mode."""
        conn = self._session.connection
        return self._closed or self._ssr or self._session.is_closed or (conn is not None and not conn.ready)

    async def connect(self) -> None:
        """Ensure the underlying worker connection is spawned and ready.

        Raises:
            RpcError: If this client is closed, running in SSR no-op mode, or
                worker spawning fails.

        """
        try:
            self._check_usable()
            await self._session.ensure_connected()
            self._check_usable()
        except RpcError:
            raise

    def _check_usable(self) -> None:
        if self._ssr:
            raise RpcError(SERVER_ERROR, "WorkerClient is not available during SSR")
        if self._closed or self._session.is_closed:
            raise RpcError(SERVER_ERROR, "WorkerClient is closed")
        conn = self._session.connection
        if conn is not None and not conn.ready:
            raise RpcError(SERVER_ERROR, "WorkerClient connection is closed")

    def _encode_request(
        self,
        method: str,
        params: Any,
        *,
        req_id: int | None = None,
        stream: bool = False,
        builder: _FrameBuilder | None = None,
    ) -> tuple[dict[str, Any], _FrameBuilder]:
        active = builder if builder is not None else _FrameBuilder()
        envelope: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if req_id is not None:
            envelope["id"] = req_id
        if stream:
            envelope["stream"] = True
        if params is not None:
            json_params, meta = active.encode_value(params, self._registry.meta_encoders)
            envelope["params"] = json_params
            if meta:
                envelope["meta"] = meta
        return envelope, active

    async def call(self, method: str, params: Any = None, *, result_type: Any = None) -> Any:
        """Execute a unary request/response JSON-RPC call in the worker.

        Args:
            method: RPC method name.
            params: Parameters dataclass or mapping for the procedure.
            result_type: Optional target type used to deserialize the result.

        Returns:
            Decoded RPC response value.

        Raises:
            RpcError: If the client is closed, the worker fails, or decoding fails.

        """
        self._check_usable()
        conn = await self._session.ensure_connected()
        self._check_usable()
        req_id = self._session.next_id()
        envelope, builder = self._encode_request(method, params, req_id=req_id)
        raw, bufs = builder.finalize(envelope)

        loop = asyncio.get_running_loop()
        future: asyncio.Future[Any] = loop.create_future()
        self._session._in_flight[req_id] = (self, future)
        try:
            conn.send(raw, bufs)
            data = await future
        except RpcError:
            raise
        except Exception as err:
            raise RpcError(SERVER_ERROR, str(err)) from err
        finally:
            self._session._in_flight.pop(req_id, None)
        return _resolve_single(data, result_type, self._registry)

    async def notify(self, method: str, params: Any = None) -> None:
        """Send a fire-and-forget notification frame to the worker.

        Args:
            method: RPC method name.
            params: Parameters dataclass or mapping for the procedure.

        Raises:
            RpcError: If the client is closed or sending fails.

        """
        self._check_usable()
        conn = await self._session.ensure_connected()
        self._check_usable()
        envelope, builder = self._encode_request(method, params)
        raw, bufs = builder.finalize(envelope)
        try:
            conn.send(raw, bufs)
        except Exception as err:
            raise RpcError(SERVER_ERROR, str(err)) from err

    def stream(self, method: str, params: Any = None, *, result_type: Any = None) -> RpcStream[Any]:
        """Invoke a streaming RPC procedure in the worker.

        Args:
            method: RPC method name.
            params: Parameters dataclass or mapping for the procedure.
            result_type: Optional element type used to decode yielded items.

        Returns:
            An :class:`RpcStream` yielding decoded items from the worker (already
            closed under SSR no-op mode).

        Raises:
            RpcError: If invoked on a closed non-SSR client handle.

        """
        if self._ssr:
            return RpcStream(closed=True)
        try:
            self._check_usable()
        except RpcError:
            raise
        req_id = self._session.next_id()
        envelope, builder = self._encode_request(method, params, req_id=req_id, stream=True)
        raw, bufs = builder.finalize(envelope)

        sent = False

        def _cancel() -> None:
            if sent:
                self._session.send_stream_cancel(req_id)
            else:
                self._session._streams.pop(req_id, None)

        conn = self._session.connection
        if conn is not None and conn.ready:
            stream_obj = _WorkerRpcStream(
                cancel=_cancel,
                decode=lambda data, meta: _decode_stream_item(data, meta, result_type, self._registry),
            )
            self._session._streams[req_id] = (self, stream_obj)
            sent = True
            try:
                conn.send(raw, bufs)
            except Exception as err:
                self._session._streams.pop(req_id, None)
                stream_obj._fail(RpcError(SERVER_ERROR, str(err)))
            return stream_obj

        async def _starter() -> None:
            nonlocal sent
            try:
                self._check_usable()
                active_conn = await self._session.ensure_connected()
                if stream_obj._finished or stream_obj._done:
                    return
                self._check_usable()
                sent = True
                active_conn.send(raw, bufs)
            except RpcError as err:
                self._session._streams.pop(req_id, None)
                stream_obj._fail(err)
            except asyncio.CancelledError:
                self._session._streams.pop(req_id, None)
                stream_obj._fail(RpcError(SERVER_ERROR, "Worker stream cancelled during startup"))
                raise
            except Exception as err:
                self._session._streams.pop(req_id, None)
                stream_obj._fail(RpcError(SERVER_ERROR, str(err)))

        stream_obj = _WorkerRpcStream(
            cancel=_cancel,
            decode=lambda data, meta: _decode_stream_item(data, meta, result_type, self._registry),
            starter=_starter,
        )
        self._session._streams[req_id] = (self, stream_obj)
        return stream_obj

    def subscribe(self, method: str, params: Any = None, *, event_type: Any = None) -> Any:
        """Reject subscription attempts cleanly with ``RpcError``.

        Args:
            method: Unused subscription method name.
            params: Unused subscription parameters.
            event_type: Unused event schema type.

        Returns:
            Never returns; always raises :class:`RpcError`.

        Raises:
            RpcError: Always raised because subscriptions are not supported
                over worker transports.

        """
        raise RpcError(SERVER_ERROR, "Subscriptions are not supported on WorkerClient")

    async def _dispatch_batch(
        self,
        calls: Sequence[RpcCall[Any, Any]],
        *,
        return_exceptions: bool = False,
    ) -> tuple[Any, ...]:
        self._check_usable()
        conn = await self._session.ensure_connected()
        self._check_usable()
        builder = _FrameBuilder()
        encoded: list[tuple[int, Any, dict[str, Any]]] = []
        for call in calls:
            req_id = self._session.next_id()
            envelope, _ = self._encode_request(call._name, call._params, req_id=req_id, builder=builder)
            encoded.append((req_id, call._result_type, envelope))

        raw, bufs = builder.finalize([envelope for _, _, envelope in encoded])
        loop = asyncio.get_running_loop()
        futures: list[tuple[int, Any, asyncio.Future[Any]]] = []
        results: list[Any] = []
        try:
            for req_id, result_type, _ in encoded:
                fut: asyncio.Future[Any] = loop.create_future()
                self._session._in_flight[req_id] = (self, fut)
                futures.append((req_id, result_type, fut))
            conn.send(raw, bufs)
            for _req_id, result_type, fut in futures:
                try:
                    data = await fut
                    results.append(_resolve_single(data, result_type, self._registry))
                except RpcError as err:
                    if return_exceptions:
                        results.append(err)
                    else:
                        raise
                except asyncio.CancelledError:
                    raise
                except Exception as err:
                    rpc_err = RpcError(SERVER_ERROR, str(err))
                    if return_exceptions:
                        results.append(rpc_err)
                    else:
                        raise rpc_err from err
        except RpcError:
            raise
        except asyncio.CancelledError:
            raise
        except Exception as err:
            raise RpcError(SERVER_ERROR, str(err)) from err
        finally:
            for req_id, _, fut in futures:
                self._session._in_flight.pop(req_id, None)
                if fut.done() and not fut.cancelled():
                    with contextlib.suppress(BaseException):
                        fut.exception()
        return tuple(results)

    async def _dispatch_notify(self, calls: Sequence[RpcCall[Any, Any]]) -> None:
        self._check_usable()
        conn = await self._session.ensure_connected()
        self._check_usable()
        builder = _FrameBuilder()
        envelopes = [self._encode_request(call._name, call._params, builder=builder)[0] for call in calls]
        raw, bufs = builder.finalize(envelopes)
        try:
            conn.send(raw, bufs)
        except Exception as err:
            raise RpcError(SERVER_ERROR, str(err)) from err

    def _close_lease(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._session.cancel_lease(self)
        if self._release_sync is not None:
            release, self._release_sync = self._release_sync, None
            self._release_async = None
            release()
        else:
            self._session.close_sync()

    async def close(self) -> None:
        """Close this client handle and release its underlying session lease."""
        if self._closed:
            return
        self._closed = True
        self._session.cancel_lease(self)
        if self._release_async is not None:
            release_async, self._release_async = self._release_async, None
            self._release_sync = None
            await release_async()
        elif self._release_sync is not None:
            release_sync, self._release_sync = self._release_sync, None
            release_sync()
        else:
            await self._session.close()
