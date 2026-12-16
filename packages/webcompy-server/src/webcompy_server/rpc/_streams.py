"""WebSocket streaming RPC hub."""

from __future__ import annotations

import asyncio
import contextlib
import itertools
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from webcompy.di._scope import DIScope
from webcompy.rpc._binary_codec import _FrameBuilder
from webcompy.rpc._context import RpcRequestContext, RpcResponseMeta
from webcompy.rpc._dispatch import _StreamCall, run_stream_call
from webcompy.rpc._registry import ProcedureRegistry
from webcompy.rpc._stream import STREAM_CANCEL_METHOD, STREAM_DONE_METHOD, STREAM_ERROR_METHOD
from webcompy_server._plugin import ServerRpcCall, ServerRpcMiddleware, run_server_rpc_middlewares
from webcompy_server.rpc._subscriptions import EVENT_METHOD, _Connection

DEFAULT_MAX_PENDING_STREAM_FRAMES = 16


def _stream_event_frame(stream_id: str, data: Any, meta: dict[str, str] | None) -> dict[str, Any]:
    params: dict[str, Any] = {"stream_id": stream_id, "data": data}
    if meta:
        params["meta"] = meta
    return {"jsonrpc": "2.0", "method": EVENT_METHOD, "params": params}


class StreamCallHub:
    """Run per-call streaming procedures over a shared WebSocket connection.

    Each flagged call spawns its own generator task on the caller's
    ``_Connection``. Streams are never shared, replayed, or given an idle
    grace period; cancellation (via ``_webcompy.stream_cancel`` or socket
    close) stops the generator immediately.
    """

    def __init__(
        self,
        registry: ProcedureRegistry,
        *,
        middlewares: Sequence[ServerRpcMiddleware] = (),
        max_pending_frames: int = DEFAULT_MAX_PENDING_STREAM_FRAMES,
    ) -> None:
        self.registry = registry
        self._middlewares = tuple(middlewares)
        self._max_pending_frames = max(1, max_pending_frames)
        self._stream_counter = itertools.count(1)

    def start_call(
        self,
        conn: _Connection,
        call: _StreamCall,
        *,
        middlewares: Sequence[ServerRpcMiddleware] | None = None,
    ) -> None:
        stream_id = f"st{next(self._stream_counter)}"
        conn.send({"jsonrpc": "2.0", "result": {"stream_id": stream_id}, "id": call.req_id})
        active_mws = tuple(middlewares) if middlewares is not None else self._middlewares
        task = asyncio.create_task(self._run(conn, stream_id, call, active_mws))
        conn.stream_tasks[stream_id] = task
        task.add_done_callback(lambda _t, c=conn, sid=stream_id: c.stream_tasks.pop(sid, None))

    def handle_cancel(self, conn: _Connection, payload: dict[str, Any]) -> None:
        params = payload.get("params")
        if not isinstance(params, dict):
            return
        stream_id = params.get("stream_id")
        if not isinstance(stream_id, str):
            return
        task = conn.stream_tasks.pop(stream_id, None)
        if task is not None:
            task.cancel()

    async def _run(
        self,
        conn: _Connection,
        stream_id: str,
        call: _StreamCall,
        middlewares: Sequence[ServerRpcMiddleware],
    ) -> None:
        sem = asyncio.Semaphore(self._max_pending_frames)
        pending_builders: list[_FrameBuilder] = []

        def _item_encoder(value: Any, type_handlers: Any) -> tuple[Any, dict[str, str] | None]:
            builder = _FrameBuilder()
            pending_builders[:] = [builder]
            return builder.encode_value(value, type_handlers)

        async def _on_item(json_data: Any, meta: dict[str, str] | None) -> None:
            await sem.acquire()
            builder = pending_builders.pop() if pending_builders else None
            try:
                sent = conn.send(
                    _stream_event_frame(stream_id, json_data, meta),
                    builder=builder,
                    on_sent=sem.release,
                )
            except BaseException:
                sem.release()
                raise
            if not sent:
                raise RuntimeError("Failed to serialize WebSocket stream item")

        def _on_done() -> None:
            conn.send({"jsonrpc": "2.0", "method": STREAM_DONE_METHOD, "params": {"stream_id": stream_id}})

        def _on_error(code: int, message: str, data: Any, is_rpc_error: bool) -> None:
            params: dict[str, Any] = {"stream_id": stream_id, "code": code, "message": message}
            err_builder: _FrameBuilder | None = None
            if is_rpc_error:
                if data is not None:
                    try:
                        err_builder = _FrameBuilder()
                        enc_data, err_meta = err_builder.encode_value(data, self.registry.meta_encoders)
                        params["data"] = enc_data
                        if err_meta:
                            params["meta"] = err_meta
                    except Exception:
                        err_builder = None
                        params["data"] = None
                        params.pop("meta", None)
                else:
                    params["data"] = None
            if not conn.send({"jsonrpc": "2.0", "method": STREAM_ERROR_METHOD, "params": params}, builder=err_builder):
                params["data"] = None
                params.pop("meta", None)
                conn.send({"jsonrpc": "2.0", "method": STREAM_ERROR_METHOD, "params": params})

        req_ctx = conn.request_context or RpcRequestContext(transport="ws")
        res_meta = conn.response_meta or RpcResponseMeta("ws")
        stream_scope = conn.conn_scope.create_child() if conn.conn_scope is not None else DIScope()
        if conn.conn_scope is None:
            stream_scope.provide(RpcRequestContext, req_ctx)
            stream_scope.provide(RpcResponseMeta, res_meta)
        stack = contextlib.AsyncExitStack()
        stream_scope.provide(contextlib.AsyncExitStack, stack)

        async def _stream_executor(
            stream_call: _StreamCall,
            iterate: Callable[[dict[str, Any]], Awaitable[None]],
        ) -> None:
            param_name = stream_call.info.param_order[0] if stream_call.info.param_order else None
            param_val = (
                stream_call.kwargs[param_name] if param_name is not None and param_name in stream_call.kwargs else None
            )
            rpc_call = ServerRpcCall(
                method=stream_call.info.name,
                params=param_val,
                kind="stream",
                request_context=req_ctx,
                response_meta=res_meta,
            )

            async def _terminal(current_call: ServerRpcCall) -> None:
                call_kwargs = {param_name: current_call.params} if param_name is not None else {}
                await iterate(call_kwargs)

            await run_server_rpc_middlewares(middlewares, rpc_call, _terminal)

        try:
            with stream_scope:
                await run_stream_call(
                    call,
                    self.registry,
                    on_item=_on_item,
                    on_done=_on_done,
                    on_error=_on_error,
                    item_encoder=_item_encoder,
                    stream_executor=_stream_executor,
                )
        finally:
            try:
                with stream_scope:
                    await stack.aclose()
            finally:
                stream_scope.dispose()


__all__ = [
    "DEFAULT_MAX_PENDING_STREAM_FRAMES",
    "STREAM_CANCEL_METHOD",
    "STREAM_DONE_METHOD",
    "STREAM_ERROR_METHOD",
    "StreamCallHub",
]
