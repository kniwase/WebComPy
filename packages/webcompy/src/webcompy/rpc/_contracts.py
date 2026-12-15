"""Declarative RPC contracts and transport-agnostic call helpers."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Literal, Protocol, overload

from webcompy.rpc._errors import SERVER_ERROR, RpcError
from webcompy.rpc._middleware import RpcBatchEntry, RpcContext, run_rpc_middlewares

if TYPE_CHECKING:
    from webcompy.rpc._stream import RpcStream
    from webcompy.rpc._ws_client import RpcSubscription


class RpcTransport(Protocol):
    """Transport-neutral JSON-RPC operations implemented by RPC clients.

    Contract classes invoke these methods to issue calls, notifications,
    streams, and subscriptions through whichever client they are bound to.
    """

    async def call(self, method: str, params: Any = None, *, result_type: Any = None) -> Any:
        """Perform a request/response JSON-RPC call.

        Args:
            method: Name of the RPC method.
            params: Parameters object for the method.
            result_type: When given, deserialize the result as this type.

        Returns:
            The method result.

        """
        ...

    async def notify(self, method: str, params: Any = None) -> None:
        """Send a JSON-RPC notification without waiting for a result.

        Args:
            method: Name of the RPC method.
            params: Parameters object for the method.

        """
        ...

    def stream(self, method: str, params: Any = None, *, result_type: Any = None) -> Any:
        """Start a finite streaming JSON-RPC call.

        Args:
            method: Name of the RPC method.
            params: Parameters object for the method.
            result_type: When given, deserialize each item as this type.

        Returns:
            A stream of items from the server.

        """
        ...

    def subscribe(self, method: str, params: Any = None, *, event_type: Any = None) -> Any:
        """Subscribe to a server-side event stream.

        Args:
            method: Name of the subscription method.
            params: Parameters object for the subscription.
            event_type: When given, deserialize each event as this type.

        Returns:
            A subscription yielding server events.

        """
        ...


def _validate_name(name: str) -> None:
    if not isinstance(name, str) or not name:
        raise TypeError("RPC contract name must be a non-empty str")
    if name.startswith("_webcompy."):
        raise ValueError(f"RPC method name {name!r} is reserved for the framework")


def _validate_type_arg(value: Any, label: str) -> None:
    if not isinstance(value, type):
        raise TypeError(f"{label} must be a type, got {value!r}")


def _validate_params_type(params_type: Any) -> None:
    if not dataclasses.is_dataclass(params_type):
        raise TypeError("params_type must be a dataclass")


class RpcCall[P, R]:
    """An awaitable describing one typed JSON-RPC call.

    Awaiting the instance issues the call through its transport and yields
    the typed result. Instances are single-use: awaiting one twice, or
    passing the same instance to a batch twice, raises ``RuntimeError``.

    Args:
        name: Name of the RPC method.
        params: Parameters object for the method.
        result_type: Type the result is deserialized as.
        transport: Transport executing the call.

    """

    def __init__(self, name: str, params: P, result_type: type[R], transport: RpcTransport) -> None:
        self._name = name
        self._params = params
        self._result_type: type[R] = result_type
        self._transport = transport
        self._awaited = False

    def __await__(self):  # type: ignore[no-untyped-def]
        if self._awaited:
            raise RuntimeError("RpcCall already awaited")
        self._awaited = True
        return (yield from self._transport.call(self._name, self._params, result_type=self._result_type).__await__())

    def __bool__(self) -> bool:
        raise TypeError("RpcCall has no truth value (did you forget 'await'? Use 'await call' or 'await batch(...)')")

    def __len__(self) -> int:
        raise TypeError("RpcCall has no len()")


class Procedure[P, R]:
    """Declaration of a request/response RPC method.

    Calling a procedure with a transport and parameters builds an awaitable
    :class:`RpcCall`.

    Args:
        name: Name of the RPC method.
        params_type: Dataclass type of the request parameters.
        result_type: Dataclass type of the response.

    Attributes:
        name: Name this declaration was created with.
        params_type: Dataclass type of the request parameters.
        result_type: Dataclass type of the response.

    """

    def __init__(self, name: str, params_type: type[P], result_type: type[R]) -> None:
        _validate_name(name)
        _validate_type_arg(params_type, "params_type")
        _validate_type_arg(result_type, "result_type")
        _validate_params_type(params_type)
        self._name = name
        self._params_type: type[P] = params_type
        self._result_type: type[R] = result_type

    @property
    def name(self) -> str:
        """The RPC method name.

        Returns:
            The name this declaration was created with.

        """
        return self._name

    @property
    def params_type(self) -> type[P]:
        """The dataclass type of the request parameters.

        Returns:
            The parameters dataclass type.

        """
        return self._params_type

    @property
    def result_type(self) -> type[R]:
        """The dataclass type of the response.

        Returns:
            The result dataclass type.

        """
        return self._result_type

    def __call__(self, transport: RpcTransport, params: P) -> RpcCall[P, R]:
        return RpcCall(self._name, params, self._result_type, transport)


class StreamingProcedure[P, T]:
    """Declaration of a finite streaming RPC method.

    Calling a streaming procedure with a transport and parameters starts a
    call-scoped :class:`RpcStream`.

    Args:
        name: Name of the RPC method.
        params_type: Dataclass type of the request parameters.
        result_type: Dataclass type of each stream item.

    Attributes:
        name: Name this declaration was created with.
        params_type: Dataclass type of the request parameters.
        result_type: Dataclass type of each stream item.

    """

    def __init__(self, name: str, params_type: type[P], result_type: type[T]) -> None:
        _validate_name(name)
        _validate_type_arg(params_type, "params_type")
        _validate_type_arg(result_type, "result_type")
        _validate_params_type(params_type)
        self._name = name
        self._params_type: type[P] = params_type
        self._result_type: type[T] = result_type

    @property
    def name(self) -> str:
        """The RPC method name.

        Returns:
            The name this declaration was created with.

        """
        return self._name

    @property
    def params_type(self) -> type[P]:
        """The dataclass type of the request parameters.

        Returns:
            The parameters dataclass type.

        """
        return self._params_type

    @property
    def result_type(self) -> type[T]:
        """The dataclass type of each stream item.

        Returns:
            The item dataclass type.

        """
        return self._result_type

    def __call__(self, transport: RpcTransport, params: P) -> RpcStream[T]:
        return transport.stream(self._name, params, result_type=self._result_type)


class Subscription[P, E]:
    """Declaration of a server-side event subscription.

    Calling a subscription with a transport and parameters starts an
    :class:`RpcSubscription` yielding typed events.

    Args:
        name: Name of the subscription method.
        params_type: Dataclass type of the request parameters.
        event_type: Dataclass type of each event.
        replay_size: Suggested number of events the server replays to a
            rejoining client. Defaults to 256.
        scope: Stream sharing scope (``"shared"`` or ``"connection"``).
            Defaults to ``"shared"``.
        partition_key: Optional zero-argument callable resolving a tenant or
            user partition token inside the subscribe DI scope. Cannot be
            combined with ``scope="connection"``.

    Raises:
        TypeError: If ``partition_key`` is neither ``None`` nor callable.
        ValueError: If ``replay_size`` is less than 1, ``scope`` is invalid,
            or ``scope="connection"`` is combined with ``partition_key``.

    Attributes:
        name: Name this declaration was created with.
        params_type: Dataclass type of the request parameters.
        event_type: Dataclass type of each event.
        replay_size: Suggested number of events the server replays to a
            rejoining client.
        scope: Configured stream sharing scope.
        partition_key: Optional zero-argument partition key resolver.

    """

    def __init__(
        self,
        name: str,
        params_type: type[P],
        event_type: type[E],
        replay_size: int = 256,
        *,
        scope: Literal["shared", "connection"] = "shared",
        partition_key: Callable[[], str | None] | None = None,
    ) -> None:
        _validate_name(name)
        _validate_type_arg(params_type, "params_type")
        _validate_type_arg(event_type, "event_type")
        _validate_params_type(params_type)
        if isinstance(replay_size, bool) or not isinstance(replay_size, int) or replay_size < 1:
            raise ValueError("replay_size must be an int greater than or equal to 1")
        if scope not in ("shared", "connection"):
            raise ValueError(f"scope must be 'shared' or 'connection', got {scope!r}")
        if partition_key is not None and not callable(partition_key):
            raise TypeError("partition_key must be None or a callable")
        if scope == "connection" and partition_key is not None:
            raise ValueError("partition_key cannot be combined with scope='connection'")
        self._name = name
        self._params_type: type[P] = params_type
        self._event_type: type[E] = event_type
        self._replay_size = replay_size
        self._scope: Literal["shared", "connection"] = scope
        self._partition_key: Callable[[], str | None] | None = partition_key

    @property
    def name(self) -> str:
        """The RPC method name.

        Returns:
            The name this declaration was created with.

        """
        return self._name

    @property
    def params_type(self) -> type[P]:
        """The dataclass type of the request parameters.

        Returns:
            The parameters dataclass type.

        """
        return self._params_type

    @property
    def event_type(self) -> type[E]:
        """The dataclass type of each event.

        Returns:
            The event dataclass type.

        """
        return self._event_type

    @property
    def replay_size(self) -> int:
        """The suggested event replay size for rejoin.

        Returns:
            The configured replay size.

        """
        return self._replay_size

    @property
    def scope(self) -> Literal["shared", "connection"]:
        """The stream sharing scope.

        Returns:
            Either ``"shared"`` or ``"connection"``.

        """
        return self._scope

    @property
    def partition_key(self) -> Callable[[], str | None] | None:
        """The optional zero-argument partition key resolver.

        Returns:
            The configured partition key callable, or ``None``.

        """
        return self._partition_key

    def __call__(self, transport: RpcTransport, params: P) -> RpcSubscription[E]:
        return transport.subscribe(self._name, params, event_type=self._event_type)


class RpcHttpClient:
    """JSON-RPC transport dispatching calls over HTTP.

    Uses content-negotiated ``application/json`` or ``WCPB`` v1 binary sidecar
    frames (``application/vnd.webcompy.rpc-frame+bin``) for calls,
    notifications, and batches. Streams are delivered over SSE
    (``text/event-stream``) or length-prefixed ``WCPB`` v1 binary chunks
    (``application/vnd.webcompy.rpc-stream+bin``); subscriptions are not
    supported and always raise :class:`RpcError`.
    """

    def __init__(self) -> None:
        pass

    async def call(self, method: str, params: Any = None, *, result_type: Any = None) -> Any:
        """Perform a request/response JSON-RPC call over HTTP.

        Args:
            method: Name of the RPC method.
            params: Parameters object for the method.
            result_type: When given, deserialize the result as this type.

        Returns:
            The method result.

        """
        from webcompy.rpc._client import _call_impl

        return await _call_impl(method, params, result_type=result_type)

    async def notify(self, method: str, params: Any = None) -> None:
        """Send a JSON-RPC notification over HTTP.

        Args:
            method: Name of the RPC method.
            params: Parameters object for the method.

        """
        from webcompy.rpc._client import _notify_impl

        await _notify_impl(method, params)

    def stream(self, method: str, params: Any = None, *, result_type: Any = None) -> RpcStream[Any]:
        """Start a finite streaming JSON-RPC call over HTTP.

        Args:
            method: Name of the RPC method.
            params: Parameters object for the method.
            result_type: When given, deserialize each item as this type.

        Returns:
            A :class:`RpcStream` of items from the server.

        """
        from webcompy.rpc._client import _stream_impl

        return _stream_impl(method, params, result_type=result_type)

    def subscribe(self, method: str, params: Any = None, *, event_type: Any = None) -> Any:
        """Unavailable on the HTTP transport.

        Args:
            method: Name of the subscription method.
            params: Parameters object for the subscription.
            event_type: Type of the expected events.

        Returns:
            Never; this method always raises.

        Raises:
            RpcError: Always, because subscriptions require a WebSocket.

        """
        raise RpcError(SERVER_ERROR, "subscriptions are WebSocket-only")


_SSR_STREAM_MSG = "webcompy rpc: rpc.stream called outside the browser; returning an empty closed stream"


@overload
async def batch() -> tuple[()]: ...


@overload
async def batch[R1](call1: RpcCall[Any, R1], *, return_exceptions: Literal[False] = False) -> tuple[R1]: ...


@overload
async def batch[R1, R2](
    call1: RpcCall[Any, R1], call2: RpcCall[Any, R2], *, return_exceptions: Literal[False] = False
) -> tuple[R1, R2]: ...


@overload
async def batch[R1, R2, R3](
    call1: RpcCall[Any, R1],
    call2: RpcCall[Any, R2],
    call3: RpcCall[Any, R3],
    *,
    return_exceptions: Literal[False] = False,
) -> tuple[R1, R2, R3]: ...


@overload
async def batch[R1, R2, R3, R4](
    call1: RpcCall[Any, R1],
    call2: RpcCall[Any, R2],
    call3: RpcCall[Any, R3],
    call4: RpcCall[Any, R4],
    *,
    return_exceptions: Literal[False] = False,
) -> tuple[R1, R2, R3, R4]: ...


@overload
async def batch[R1, R2, R3, R4, R5](
    call1: RpcCall[Any, R1],
    call2: RpcCall[Any, R2],
    call3: RpcCall[Any, R3],
    call4: RpcCall[Any, R4],
    call5: RpcCall[Any, R5],
    *,
    return_exceptions: Literal[False] = False,
) -> tuple[R1, R2, R3, R4, R5]: ...


@overload
async def batch[R1, R2, R3, R4, R5, R6](
    call1: RpcCall[Any, R1],
    call2: RpcCall[Any, R2],
    call3: RpcCall[Any, R3],
    call4: RpcCall[Any, R4],
    call5: RpcCall[Any, R5],
    call6: RpcCall[Any, R6],
    *,
    return_exceptions: Literal[False] = False,
) -> tuple[R1, R2, R3, R4, R5, R6]: ...


@overload
async def batch(*calls: RpcCall[Any, Any], return_exceptions: Literal[False] = False) -> tuple[Any, ...]: ...


@overload
async def batch[R1](call1: RpcCall[Any, R1], *, return_exceptions: Literal[True]) -> tuple[R1 | RpcError]: ...


@overload
async def batch[R1, R2](
    call1: RpcCall[Any, R1], call2: RpcCall[Any, R2], *, return_exceptions: Literal[True]
) -> tuple[R1 | RpcError, R2 | RpcError]: ...


@overload
async def batch[R1, R2, R3](
    call1: RpcCall[Any, R1],
    call2: RpcCall[Any, R2],
    call3: RpcCall[Any, R3],
    *,
    return_exceptions: Literal[True],
) -> tuple[R1 | RpcError, R2 | RpcError, R3 | RpcError]: ...


@overload
async def batch[R1, R2, R3, R4](
    call1: RpcCall[Any, R1],
    call2: RpcCall[Any, R2],
    call3: RpcCall[Any, R3],
    call4: RpcCall[Any, R4],
    *,
    return_exceptions: Literal[True],
) -> tuple[R1 | RpcError, R2 | RpcError, R3 | RpcError, R4 | RpcError]: ...


@overload
async def batch[R1, R2, R3, R4, R5](
    call1: RpcCall[Any, R1],
    call2: RpcCall[Any, R2],
    call3: RpcCall[Any, R3],
    call4: RpcCall[Any, R4],
    call5: RpcCall[Any, R5],
    *,
    return_exceptions: Literal[True],
) -> tuple[R1 | RpcError, R2 | RpcError, R3 | RpcError, R4 | RpcError, R5 | RpcError]: ...


@overload
async def batch[R1, R2, R3, R4, R5, R6](
    call1: RpcCall[Any, R1],
    call2: RpcCall[Any, R2],
    call3: RpcCall[Any, R3],
    call4: RpcCall[Any, R4],
    call5: RpcCall[Any, R5],
    call6: RpcCall[Any, R6],
    *,
    return_exceptions: Literal[True],
) -> tuple[R1 | RpcError, R2 | RpcError, R3 | RpcError, R4 | RpcError, R5 | RpcError, R6 | RpcError]: ...


@overload
async def batch(*calls: RpcCall[Any, Any], return_exceptions: Literal[True]) -> tuple[Any | RpcError, ...]: ...


async def batch(*calls: RpcCall[Any, Any], return_exceptions: bool = False) -> tuple[Any, ...]:  # pyright: ignore[reportInconsistentOverload]
    """Await several RPC calls issued through the same transport and return their results.

    ``return_exceptions=False`` (default) propagates the first failure; with
    ``True`` each failure is collected as an ``RpcError`` in the result
    tuple. Each occurrence of an ``RpcCall`` in the argument list is
    dispatched as its own request; reusing a call that was already awaited
    elsewhere raises ``RuntimeError``.

    Args:
        *calls: RPC calls created from the same transport instance.
        return_exceptions: When ``True``, collect failures as ``RpcError``
            entries instead of raising on the first one.

    Returns:
        A tuple holding each call's result in call order; entries are
        ``RpcError`` instances when ``return_exceptions`` is ``True``.

    Raises:
        RuntimeError: If any call was already awaited.
        RpcError: If the calls are invalid, use different transports,
            target an unsupported or non-open connection, or the batch
            response is malformed.

    """
    if not calls:
        return ()
    for c in calls:
        if not isinstance(c, RpcCall):
            raise RpcError(SERVER_ERROR, "batch only accepts RpcCall instances")
        if c._awaited:
            raise RuntimeError("RpcCall already awaited")
    transports = {c._transport for c in calls}
    if len(transports) != 1:
        raise RpcError(SERVER_ERROR, "batch requires all calls to share the same transport")
    for c in calls:
        c._awaited = True
    transport = next(iter(transports))
    if callable(getattr(transport, "_dispatch_batch", None)):
        hook_transport: Any = transport
        return await hook_transport._dispatch_batch(calls, return_exceptions=return_exceptions)
    from webcompy.rpc._client import _registry_or_error as _reg
    from webcompy.rpc._envelope import _encode_params as _http_encode
    from webcompy.rpc._envelope import _resolve_single as _resolve

    registry = _reg()
    if isinstance(transport, RpcHttpClient):
        from webcompy.rpc._client import _post_envelope as _post
        from webcompy.rpc._client import _rpc_middlewares as _mws

        middlewares = _mws()
        if not middlewares:
            return await _dispatch_http_batch(
                registry,
                [(c._name, c._params, c._result_type) for c in calls],
                {},
                return_exceptions,
                _http_encode,
                _post,
                _resolve,
            )

        entries = [RpcBatchEntry(method=c._name, params=c._params, result_type=c._result_type) for c in calls]
        context = RpcContext(is_batch=True, batch_entries=entries)

        async def terminal(context: RpcContext) -> tuple[Any, ...]:
            return await _dispatch_http_batch(
                registry,
                [(entry.method, entry.params, entry.result_type) for entry in (context.batch_entries or [])],
                context.headers,
                return_exceptions,
                _http_encode,
                _post,
                _resolve,
            )

        async def synthesize(fragments: Any, context: RpcContext) -> tuple[Any, ...]:
            batch_entries = context.batch_entries or []
            fragment_list = fragments if isinstance(fragments, list) else [fragments]
            results: list[Any] = []
            for index, entry in enumerate(batch_entries):
                if index < len(fragment_list):
                    fragment = fragment_list[index]
                else:
                    fragment = {"error": {"code": SERVER_ERROR, "message": "Missing batch synthesis entry"}}
                normalized = (
                    {"jsonrpc": "2.0", **fragment}
                    if isinstance(fragment, dict) and "jsonrpc" not in fragment
                    else fragment
                )
                try:
                    results.append(_resolve(normalized, entry.result_type, registry))
                except RpcError as err:
                    if return_exceptions:
                        results.append(err)
                    else:
                        raise
            return tuple(results)

        return await run_rpc_middlewares(middlewares, context, terminal, synthesize)
    from webcompy.rpc._ws_client import RpcWsClient as _Ws

    if isinstance(transport, _Ws):
        return await _ws_batch(transport, calls, return_exceptions)  # type: ignore[arg-type]
    raise RpcError(SERVER_ERROR, "unsupported transport for batch")


async def _ws_batch(transport: Any, calls: tuple[RpcCall[Any, Any], ...], return_exceptions: bool) -> tuple[Any, ...]:
    import asyncio

    from webcompy.rpc._binary_codec import _FrameBuilder
    from webcompy.rpc._envelope import _encode_params, _resolve_single

    registry = transport._registry
    handle = transport._check_usable()
    from webcompy.realtime import ConnectionState as _CS

    if handle.state.value != _CS.OPEN:
        raise RpcError(SERVER_ERROR, "RPC WebSocket connection is not open")
    builder = _FrameBuilder()
    envelopes: list[dict[str, Any]] = []
    futures: list[tuple[int, Any, asyncio.Future[Any]]] = []
    for c in calls:
        req_id = registry.next_id()
        envelope: dict[str, Any] = {"jsonrpc": "2.0", "method": c._name, "id": req_id}
        if c._params is not None:
            _encode_params(registry, envelope, c._params, builder=builder)
        envelopes.append(envelope)
        fut: asyncio.Future[Any] = asyncio.Future()
        transport._in_flight[req_id] = fut
        futures.append((req_id, c._result_type, fut))
    transport._send_ws_frame(handle, envelopes, builder)
    results: list[Any] = []
    try:
        for _req_id, result_type, fut in futures:
            try:
                data = await fut
                results.append(_resolve_single(data, result_type, registry))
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
    finally:
        for req_id, _, _ in futures:
            transport._in_flight.pop(req_id, None)
    return tuple(results)


@overload
async def notify() -> None: ...


@overload
async def notify(call1: RpcCall[Any, Any]) -> None: ...


@overload
async def notify(call1: RpcCall[Any, Any], call2: RpcCall[Any, Any], *calls: RpcCall[Any, Any]) -> None: ...


async def notify(*calls: RpcCall[Any, Any]) -> None:  # pyright: ignore[reportInconsistentOverload]
    """Send JSON-RPC notifications for the given calls without waiting.

    Args:
        *calls: RPC calls created from the same transport instance.

    Raises:
        RuntimeError: If any call was already awaited.
        RpcError: If the calls are invalid or use different transports.

    """
    if not calls:
        return None
    for c in calls:
        if not isinstance(c, RpcCall):
            raise RpcError(SERVER_ERROR, "notify only accepts RpcCall instances")
        if c._awaited:
            raise RuntimeError("RpcCall already awaited")
    transports = {c._transport for c in calls}
    if len(transports) != 1:
        raise RpcError(SERVER_ERROR, "notify requires all calls to share the same transport")
    for c in calls:
        c._awaited = True
    transport = next(iter(transports))
    if callable(getattr(transport, "_dispatch_notify", None)):
        hook_transport: Any = transport
        await hook_transport._dispatch_notify(calls)
        return None
    from webcompy.rpc._client import _registry_or_error as _reg
    from webcompy.rpc._envelope import _encode_params as _encode

    registry = _reg()
    if isinstance(transport, RpcHttpClient):
        from webcompy.rpc._binary_codec import _FrameBuilder
        from webcompy.rpc._client import _post_envelope as _post
        from webcompy.rpc._client import _rpc_middlewares as _mws

        middlewares = _mws()
        if not middlewares:
            builder = _FrameBuilder()
            envelopes: list[dict[str, Any]] = []
            for c in calls:
                envelope: dict[str, Any] = {"jsonrpc": "2.0", "method": c._name}
                if c._params is not None:
                    _encode(registry, envelope, c._params, builder=builder)
                envelopes.append(envelope)

            await _post(registry, envelopes, builder=builder)
            return None

        entries = [RpcBatchEntry(method=c._name, params=c._params, result_type=c._result_type) for c in calls]
        context = RpcContext(is_batch=True, batch_entries=entries)

        async def terminal(context: RpcContext) -> None:
            builder = _FrameBuilder()
            envelopes: list[dict[str, Any]] = []
            for entry in context.batch_entries or []:
                envelope: dict[str, Any] = {"jsonrpc": "2.0", "method": entry.method}
                if entry.params is not None:
                    _encode(registry, envelope, entry.params, builder=builder)
                envelopes.append(envelope)
            await _post(registry, envelopes, extra_headers=context.headers, builder=builder)

        async def synthesize(_fragments: Any, _context: RpcContext) -> None:
            return None

        await run_rpc_middlewares(middlewares, context, terminal, synthesize)
        return None
    from webcompy.rpc._ws_client import RpcWsClient as _Ws

    if isinstance(transport, _Ws):
        from webcompy.realtime import ConnectionState as _CS
        from webcompy.rpc._binary_codec import _FrameBuilder

        handle = transport._check_usable()
        if handle.state.value != _CS.OPEN:
            raise RpcError(SERVER_ERROR, "RPC WebSocket connection is not open")
        builder = _FrameBuilder()
        envelopes = []
        for c in calls:
            envelope = {"jsonrpc": "2.0", "method": c._name}
            if c._params is not None:
                _encode(registry, envelope, c._params, builder=builder)
            envelopes.append(envelope)
        transport._send_ws_frame(handle, envelopes, builder)
        return None
    raise RpcError(SERVER_ERROR, "unsupported transport for notify")


__all__ = [
    "Procedure",
    "RpcCall",
    "RpcHttpClient",
    "RpcTransport",
    "StreamingProcedure",
    "Subscription",
    "batch",
    "notify",
]


async def _dispatch_http_batch(
    registry: Any,
    entries: list[tuple[str, Any, Any]],
    extra_headers: dict[str, str],
    return_exceptions: bool,
    encode: Any,
    post: Any,
    resolve: Any,
) -> tuple[Any, ...]:
    """Encode, post, and per-entry resolve one HTTP JSON-RPC batch.

    Args:
        registry: Registry supplying ids and meta codecs.
        entries: ``(method, params, result_type)`` triples in call order.
        extra_headers: Headers merged onto the fixed transport headers.
        return_exceptions: Collect failures instead of raising.
        encode: ``_encode_params`` from the envelope module.
        post: ``_post_envelope`` from the client module.
        resolve: ``_resolve_single`` from the envelope module.

    Returns:
        Resolved results in call order; ``RpcError`` entries when
        ``return_exceptions`` is ``True``.

    Raises:
        RpcError: If the batch response is malformed, an entry response
            is missing, or per-entry validation fails and
            ``return_exceptions`` is ``False``.

    """
    from webcompy.rpc._binary_codec import _FrameBuilder

    builder = _FrameBuilder()
    envelopes: list[dict[str, Any]] = []
    pairs: list[tuple[int, Any]] = []
    for method, params, result_type in entries:
        request_id = registry.next_id()
        envelope: dict[str, Any] = {"jsonrpc": "2.0", "method": method, "id": request_id}
        if params is not None:
            encode(registry, envelope, params, builder=builder)
        envelopes.append(envelope)
        pairs.append((request_id, result_type))
    data = await post(registry, envelopes, extra_headers=extra_headers, builder=builder)
    if not isinstance(data, list):
        raise RpcError(SERVER_ERROR, "Malformed batch response")
    by_id: dict[Any, Any] = {}
    for response in data:
        if isinstance(response, dict) and "id" in response:
            by_id[response["id"]] = response
    results: list[Any] = []
    for request_id, result_type in pairs:
        response = by_id.get(request_id)
        if response is None:
            missing = f"Missing batch response for id {request_id}"
            if return_exceptions:
                results.append(RpcError(SERVER_ERROR, missing))
                continue
            raise RpcError(SERVER_ERROR, missing)
        try:
            results.append(resolve(response, result_type, registry))
        except RpcError as err:
            if return_exceptions:
                results.append(err)
            else:
                raise
    return tuple(results)
