"""RPC subscription hub for WebSocket connections."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import itertools
import json
import logging
from collections import deque
from collections.abc import Callable, Sequence
from typing import Any

from webcompy.di._scope import DIScope
from webcompy.hydration._transfer_meta import _escape_token, encode_with_meta
from webcompy.rpc._binary_codec import _encode_wcpb_with_builder, _FrameBuilder
from webcompy.rpc._context import RpcRequestContext, RpcResponseMeta
from webcompy.rpc._dispatch import _decode_params, _error_body, _ParamError
from webcompy.rpc._errors import (
    INTERNAL_ERROR,
    INVALID_PARAMS,
    INVALID_REQUEST,
    METHOD_NOT_FOUND,
    SERVER_ERROR,
    RpcError,
)
from webcompy.rpc._registry import ProcedureRegistry, SubscriptionInfo
from webcompy_server._plugin import ServerRpcCall, ServerRpcMiddleware, run_server_rpc_middlewares

_logger = logging.getLogger(__name__)

EVENT_METHOD = "_webcompy.event"

_STREAM_IDLE_TIMEOUT = 60.0

_sub_counter = itertools.count(1)
_conn_counter = itertools.count(1)


def _normalize_binary_params(value: Any, path: str, bin_meta: dict[str, str]) -> Any:
    if isinstance(value, bytes):
        bin_meta[path] = "bytes"
        return base64.b64encode(value).decode("ascii")
    if isinstance(value, bytearray):
        bin_meta[path] = "bytearray"
        return base64.b64encode(bytes(value)).decode("ascii")
    if isinstance(value, dict):
        return {k: _normalize_binary_params(v, f"{path}/{_escape_token(str(k))}", bin_meta) for k, v in value.items()}
    if isinstance(value, list):
        return [_normalize_binary_params(v, f"{path}/{i}", bin_meta) for i, v in enumerate(value)]
    return value


def _canonical_params_key(raw_params: Any, meta: dict[str, Any] | None) -> str:
    binary_meta: dict[str, str] = {}
    normalized_params = _normalize_binary_params(raw_params, "", binary_meta)
    canonical_params, extra_meta = encode_with_meta(normalized_params)
    merged_meta: dict[str, Any] = {}
    if meta:
        merged_meta.update(meta)
    if extra_meta:
        merged_meta.update(extra_meta)
    if binary_meta:
        merged_meta.update(binary_meta)
    if not merged_meta:
        return json.dumps(canonical_params, sort_keys=True)
    encoded = json.dumps([canonical_params, merged_meta], sort_keys=True, separators=(",", ":")).encode("utf-8")
    return f"meta:{hashlib.sha256(encoded).hexdigest()}"


def _event_frame(sub_id: str, cursor: int, data: Any, meta: dict[str, str] | None) -> dict[str, Any]:
    params: dict[str, Any] = {"subscription_id": sub_id, "cursor": cursor, "data": data}
    if meta:
        params["meta"] = meta
    return {"jsonrpc": "2.0", "method": EVENT_METHOD, "params": params}


class _Stream:
    def __init__(
        self,
        hub: SubscriptionHub,
        info: SubscriptionInfo,
        params_key: str,
        kwargs: dict[str, Any],
        *,
        partition_token: str = "__shared__",
        stream_scope: DIScope | None = None,
        stream_stack: contextlib.AsyncExitStack | None = None,
    ) -> None:
        self.hub = hub
        self.info = info
        self.params_key = params_key
        self.partition_token = partition_token
        self.kwargs = kwargs
        self.cursor = 0
        self.buffer: deque[tuple[int, Any, dict[str, str] | None]] = deque(maxlen=info.replay_size)
        self._builders: dict[int, _FrameBuilder] = {}
        self.subscribers: dict[str, asyncio.Queue[tuple[str | bytes, Callable[[], None] | None]]] = {}
        self.source_task: asyncio.Task | None = None
        self.idle_task: asyncio.Task | None = None
        self._stream_scope = stream_scope
        self._stream_stack = stream_stack
        self._run_entered = False
        self._unstarted_cleanup_task: asyncio.Task[None] | None = None

    async def _close_unstarted_scope(self) -> None:
        scope = self._stream_scope
        stack = self._stream_stack
        self._stream_scope = None
        self._stream_stack = None
        if scope is None:
            return
        try:
            if stack is not None:
                with scope:
                    await stack.aclose()
        finally:
            scope.dispose()

    def cleanup_if_unstarted(self) -> asyncio.Task[None] | None:
        if self._run_entered or self._stream_scope is None:
            return self._unstarted_cleanup_task
        if self._stream_stack is None or not getattr(self._stream_stack, "_exit_callbacks", None):
            scope = self._stream_scope
            self._stream_scope = None
            self._stream_stack = None
            scope.dispose()
            return None
        if self._unstarted_cleanup_task is None:
            self._unstarted_cleanup_task = asyncio.create_task(self._close_unstarted_scope())
        return self._unstarted_cleanup_task

    def start_source(self) -> None:
        encoders = self.hub.registry.meta_encoders

        async def _run() -> None:
            self._run_entered = True
            if self._stream_scope is not None:
                stream_scope = self._stream_scope
                stack = self._stream_stack if self._stream_stack is not None else contextlib.AsyncExitStack()
                if self._stream_stack is None:
                    stream_scope.provide(contextlib.AsyncExitStack, stack)
            else:
                parent = self.hub._parent_scope
                stream_scope = parent.create_child() if parent is not None else DIScope()
                stack = contextlib.AsyncExitStack()
                stream_scope.provide(contextlib.AsyncExitStack, stack)

            agen: Any = None
            try:
                with stream_scope:
                    agen = self.info.func(**self.kwargs)
                    async for event in agen:
                        builder = _FrameBuilder()
                        json_data, meta = builder.encode_value(event, encoders)
                        active_builder = builder if builder.buffers else None
                        self.cursor += 1
                        if len(self.buffer) == self.buffer.maxlen and self.buffer:
                            evicted_cursor = self.buffer[0][0]
                            self._builders.pop(evicted_cursor, None)
                        self.buffer.append((self.cursor, json_data, meta or None))
                        if active_builder is not None:
                            self._builders[self.cursor] = active_builder
                        for sub_id, queue in list(self.subscribers.items()):
                            frame = _event_frame(sub_id, self.cursor, json_data, meta or None)
                            wire: str | bytes = (
                                _encode_wcpb_with_builder(frame, active_builder)
                                if active_builder is not None
                                else json.dumps(frame)
                            )
                            queue.put_nowait((wire, None))
            except asyncio.CancelledError:
                raise
            except Exception:
                _logger.exception("RPC subscription %r failed", self.info.name)
            finally:
                self._stream_scope = None
                self._stream_stack = None
                try:
                    with stream_scope:
                        if agen is not None and hasattr(agen, "aclose"):
                            try:
                                await agen.aclose()
                            except Exception:
                                _logger.exception("RPC subscription %r failed while closing generator", self.info.name)
                        await stack.aclose()
                finally:
                    stream_scope.dispose()
            if not self.subscribers:
                if self.info.scope == "connection":
                    self.hub.reap(self)
                else:
                    self.schedule_idle()

        self.source_task = asyncio.create_task(_run())

    def check_rejoin(self, last_cursor: int) -> tuple[list[tuple[int, Any, dict[str, str] | None]], bool]:
        if last_cursor == self.cursor:
            return [], False
        if last_cursor > self.cursor or not self.buffer:
            return [], True
        oldest = self.buffer[0][0]
        if last_cursor < oldest - 1:
            return [], True
        return [(c, d, m) for c, d, m in self.buffer if c > last_cursor], False

    def attach(self, sub_id: str, queue: asyncio.Queue) -> None:
        if self.idle_task is not None:
            self.idle_task.cancel()
            self.idle_task = None
        self.subscribers[sub_id] = queue

    def detach(self, sub_id: str) -> None:
        self.subscribers.pop(sub_id, None)
        if not self.subscribers and self.source_task is not None:
            if self.info.scope == "connection":
                self.hub.reap(self)
            else:
                self.schedule_idle()

    def schedule_idle(self) -> None:
        if self.idle_task is not None:
            return

        async def _idle() -> None:
            await asyncio.sleep(_STREAM_IDLE_TIMEOUT)
            if not self.subscribers:
                self.hub.reap(self)

        self.idle_task = asyncio.create_task(_idle())


class SubscriptionHub:
    """Manages active WebSocket RPC subscription streams and replay buffers."""

    def __init__(
        self,
        registry: ProcedureRegistry,
        *,
        parent_scope: DIScope | None = None,
        middlewares: Sequence[ServerRpcMiddleware] = (),
    ) -> None:
        self.registry = registry
        self._parent_scope = parent_scope
        self._middlewares = tuple(middlewares)
        self._streams: dict[tuple[str, str, str], _Stream] = {}

    def attach(
        self,
        websocket: Any,
        *,
        conn_scope: DIScope | None = None,
        request_context: RpcRequestContext | None = None,
        response_meta: RpcResponseMeta | None = None,
    ) -> _Connection:
        conn = _Connection(
            self,
            websocket,
            conn_scope=conn_scope,
            request_context=request_context,
            response_meta=response_meta,
        )
        conn.start_sender()
        return conn

    async def handle_subscribe(self, conn: Any, payload: dict[str, Any]) -> None:
        req_id = payload.get("id")
        if req_id is None:
            return
        params = payload.get("params")
        if not isinstance(params, dict):
            conn.send(_error_body(req_id, INVALID_REQUEST, "Invalid params"))
            return
        method = params.get("method")
        if not isinstance(method, str):
            conn.send(_error_body(req_id, INVALID_REQUEST, "Invalid params"))
            return
        info = self.registry.get_subscription(method)
        if info is None:
            conn.send(_error_body(req_id, METHOD_NOT_FOUND, "Method not found"))
            return
        raw_params = params.get("params")
        meta = params.get("meta")
        if meta is not None and not isinstance(meta, dict):
            conn.send(_error_body(req_id, INVALID_PARAMS, "Invalid params"))
            return
        try:
            kwargs = _decode_params(info, raw_params, meta, self.registry)
        except _ParamError as err:
            conn.send(_error_body(req_id, INVALID_PARAMS, "Invalid params", str(err)))
            return
        last_cursor = params.get("last_cursor")
        if last_cursor is not None and (isinstance(last_cursor, bool) or not isinstance(last_cursor, int)):
            conn.send(_error_body(req_id, INVALID_PARAMS, "Invalid params"))
            return

        conn_scope: DIScope | None = getattr(conn, "conn_scope", None)
        req_ctx: RpcRequestContext = getattr(conn, "request_context", None) or RpcRequestContext(transport="ws")
        res_meta: RpcResponseMeta = getattr(conn, "response_meta", None) or RpcResponseMeta("ws")
        conn_id: str = getattr(conn, "conn_id", None) or f"c{id(conn)}"

        if conn_scope is not None:
            sub_check_scope = conn_scope.create_child()
        elif self._parent_scope is not None:
            sub_check_scope = self._parent_scope.create_child()
            sub_check_scope.provide(RpcRequestContext, req_ctx)
            sub_check_scope.provide(RpcResponseMeta, res_meta)
        else:
            sub_check_scope = DIScope()
            sub_check_scope.provide(RpcRequestContext, req_ctx)
            sub_check_scope.provide(RpcResponseMeta, res_meta)
        stack = contextlib.AsyncExitStack()
        sub_check_scope.provide(contextlib.AsyncExitStack, stack)

        param_name = info.param_order[0] if info.param_order else None
        param_val = kwargs[param_name] if param_name is not None and param_name in kwargs else None
        rpc_call = ServerRpcCall(
            method=method,
            params=param_val,
            kind="subscribe",
            request_context=req_ctx,
            response_meta=res_meta,
        )

        async def _resolve_subscribe(current_call: ServerRpcCall) -> tuple[dict[str, Any], str]:
            resolved_kwargs = {param_name: current_call.params} if param_name is not None else {}
            if info.scope == "connection":
                return resolved_kwargs, f"conn:{conn_id}"
            if info.partition_key is None:
                return resolved_kwargs, "__shared__"
            key_val = info.partition_key()
            if not isinstance(key_val, str) or not key_val:
                raise RpcError(SERVER_ERROR, "Subscription rejected: missing partition key")
            return resolved_kwargs, f"part:{key_val}"

        transfer_scope_to_stream = False
        try:
            with sub_check_scope:
                try:
                    resolved_kwargs, partition_token = await run_server_rpc_middlewares(
                        self._middlewares,
                        rpc_call,
                        _resolve_subscribe,
                    )
                except RpcError as err:
                    conn.send(_error_body(req_id, err.code, err.message, err.data))
                    return
                except Exception:
                    _logger.exception("RPC subscribe %r failed", method)
                    conn.send(_error_body(req_id, INTERNAL_ERROR, "Internal error"))
                    return

            params_key = _canonical_params_key(raw_params, meta)
            stream_key = (method, params_key, partition_token)
            stream = self._streams.get(stream_key)
            if stream is not None and stream.source_task is not None and stream.source_task.done():
                self.reap(stream)
                stream = None
            if stream is None:
                if last_cursor is not None and last_cursor != 0:
                    conn.send(
                        {
                            "jsonrpc": "2.0",
                            "result": {"subscription_id": None, "resync_required": True},
                            "id": req_id,
                        }
                    )
                    return
                if info.scope == "connection":
                    stream = _Stream(
                        self,
                        info,
                        params_key,
                        resolved_kwargs,
                        partition_token=partition_token,
                        stream_scope=sub_check_scope,
                        stream_stack=stack,
                    )
                    transfer_scope_to_stream = True
                else:
                    stream = _Stream(
                        self,
                        info,
                        params_key,
                        resolved_kwargs,
                        partition_token=partition_token,
                    )
                self._streams[stream_key] = stream
                stream.start_source()
            if last_cursor is not None:
                replay, resync = stream.check_rejoin(last_cursor)
                if resync:
                    conn.send(
                        {
                            "jsonrpc": "2.0",
                            "result": {"subscription_id": None, "resync_required": True},
                            "id": req_id,
                        }
                    )
                    if not stream.subscribers:
                        self.reap(stream)
                    return
            else:
                replay = []
            sub_id = f"s{next(_sub_counter)}"
            conn.send({"jsonrpc": "2.0", "result": {"subscription_id": sub_id, "resync_required": False}, "id": req_id})
            for cursor, data, event_meta in replay:
                conn.send(_event_frame(sub_id, cursor, data, event_meta), builder=stream._builders.get(cursor))
            stream.attach(sub_id, conn.queue)
            conn.subscriptions[sub_id] = stream
        finally:
            if not transfer_scope_to_stream:
                try:
                    with sub_check_scope:
                        await stack.aclose()
                finally:
                    sub_check_scope.dispose()

    def handle_unsubscribe(self, conn: Any, payload: dict[str, Any]) -> None:
        params = payload.get("params")
        if not isinstance(params, dict):
            return
        sub_id = params.get("subscription_id")
        if not isinstance(sub_id, str):
            return
        stream = conn.subscriptions.pop(sub_id, None)
        if stream is not None:
            stream.detach(sub_id)

    def reap(self, stream: _Stream) -> None:
        if stream.subscribers:
            return
        key = (stream.info.name, stream.params_key, stream.partition_token)
        if self._streams.get(key) is not stream:
            return
        self._streams.pop(key, None)
        if stream.source_task is not None:
            stream.source_task.cancel()
        if stream.idle_task is not None:
            stream.idle_task.cancel()
        stream.cleanup_if_unstarted()


class _Connection:
    def __init__(
        self,
        hub: SubscriptionHub,
        websocket: Any,
        *,
        conn_scope: DIScope | None = None,
        request_context: RpcRequestContext | None = None,
        response_meta: RpcResponseMeta | None = None,
    ) -> None:
        self.hub = hub
        self.websocket = websocket
        self.conn_id: str = f"c{next(_conn_counter)}"
        self.conn_scope = conn_scope
        self.request_context = request_context
        self.response_meta = response_meta
        self.queue: asyncio.Queue[tuple[str | bytes, Callable[[], None] | None]] = asyncio.Queue()
        self.subscriptions: dict[str, _Stream] = {}
        self.stream_tasks: dict[str, asyncio.Task] = {}
        self.sender_task: asyncio.Task | None = None

    def start_sender(self) -> None:
        websocket = self.websocket

        async def _drain() -> None:
            try:
                while True:
                    wire, on_sent = await self.queue.get()
                    try:
                        if isinstance(wire, (bytes, bytearray)):
                            await websocket.send_bytes(bytes(wire))
                        else:
                            await websocket.send_text(wire)
                    finally:
                        if on_sent is not None:
                            on_sent()
            except asyncio.CancelledError:
                raise
            except Exception:
                _logger.exception("RPC WebSocket sender failed")
            finally:
                while not self.queue.empty():
                    with contextlib.suppress(asyncio.QueueEmpty):
                        _wire, on_sent = self.queue.get_nowait()
                        if on_sent is not None:
                            on_sent()

        self.sender_task = asyncio.create_task(_drain())

    def send(
        self,
        frame: Any,
        *,
        builder: _FrameBuilder | None = None,
        on_sent: Callable[[], None] | None = None,
    ) -> bool:
        try:
            wire: str | bytes = (
                _encode_wcpb_with_builder(frame, builder)
                if builder is not None and builder.buffers
                else json.dumps(frame)
            )
        except Exception:
            _logger.exception("Failed to serialize WebSocket RPC frame")
            if isinstance(frame, dict) and "id" in frame:
                fallback = _error_body(frame.get("id"), INTERNAL_ERROR, "Internal error")
                self.queue.put_nowait((json.dumps(fallback), on_sent))
                return True
            if isinstance(frame, list):
                fallback_batch = [
                    _error_body(entry.get("id"), INTERNAL_ERROR, "Internal error")
                    for entry in frame
                    if isinstance(entry, dict) and "id" in entry
                ]
                if fallback_batch:
                    self.queue.put_nowait((json.dumps(fallback_batch), on_sent))
                    return True
                if on_sent is not None:
                    on_sent()
                return False
            if on_sent is not None:
                on_sent()
            return False
        self.queue.put_nowait((wire, on_sent))
        return True

    async def close(self) -> None:
        stream_tasks = list(self.stream_tasks.values())
        self.stream_tasks.clear()
        for task in stream_tasks:
            task.cancel()
        if stream_tasks:
            await asyncio.gather(*stream_tasks, return_exceptions=True)
        connection_source_tasks: list[asyncio.Task] = []
        for sub_id in list(self.subscriptions):
            stream = self.subscriptions.pop(sub_id, None)
            if stream is not None:
                is_conn_scoped = stream.info.scope == "connection"
                source_task = stream.source_task
                stream.detach(sub_id)
                if is_conn_scoped:
                    if source_task is not None:
                        connection_source_tasks.append(source_task)
                    cleanup_task = stream.cleanup_if_unstarted()
                    if cleanup_task is not None:
                        connection_source_tasks.append(cleanup_task)
        if connection_source_tasks:
            await asyncio.gather(*connection_source_tasks, return_exceptions=True)
        if self.sender_task is not None:
            self.sender_task.cancel()


__all__ = ["SubscriptionHub"]
