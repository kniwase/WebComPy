"""Transport-agnostic DataSource abstraction, DI registry, and root shared=True worker pinning."""

from __future__ import annotations

import asyncio
import contextlib
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, TypeVar
from weakref import WeakSet

from webcompy.aio._aio import _aio_run_task
from webcompy.data.contracts import (
    INTERNAL_CONTROL_PREFIX,
    MutationContract,
    QueryContract,
    StreamingQueryContract,
)
from webcompy.di import DIScope, InjectKey, inject, provide
from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY, _WORKER_PEER_POOL_KEY
from webcompy.di._scope import _active_di_scope, _get_app_di_scope
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, WORKER_PORT_KEY
from webcompy.rpc import Procedure, RpcError, RpcHttpClient, RpcStream, RpcTransport, RpcWsClient
from webcompy.rpc._errors import METHOD_NOT_FOUND
from webcompy.worker import WebWorker, WorkerClient, inject_worker_peer
from webcompy.worker._composable import _WorkerClientPool
from webcompy.worker._peer import _PeerClientPool

if TYPE_CHECKING:
    from webcompy.app import WebComPyApp
    from webcompy.app._render_context import RenderContext

P = TypeVar("P")
R = TypeVar("R")
Chunk = TypeVar("Chunk")


@dataclass(frozen=True)
class _ControlEmptyParams:
    pass


@dataclass(frozen=True)
class _ControlAckResult:
    ok: bool = True


_FLUSH_PROCEDURE: Procedure[_ControlEmptyParams, _ControlAckResult] = Procedure(
    f"{INTERNAL_CONTROL_PREFIX}flush",
    _ControlEmptyParams,
    _ControlAckResult,
)


class DataSource(ABC):
    """Abstract transport adapter executing typed data contracts.

    Subclasses decouple UI components and hooks from whether a contract runs
    against a server RPC endpoint (:class:`ServerDataSource`), a local Web
    Worker (:class:`WorkerDataSource`), or an in-memory test fake.

    Args:
        name: Logical registration name for this data source (for example,
            ``"default"``, ``"server"``, or ``"local"``).

    Attributes:
        name: Logical registration name of this data source.

    Raises:
        ValueError: If ``name`` is not a non-empty string.

    """

    def __init__(self, *, name: str = "default") -> None:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("DataSource name must be a non-empty string")
        self._name = name

    @property
    def name(self) -> str:
        """Return the logical registration name of this data source."""
        return self._name

    @abstractmethod
    async def call_query(self, contract: QueryContract[P, R], params: P) -> R:
        """Execute a :class:`QueryContract` and return its decoded result.

        Args:
            contract: Query contract declaration to execute.
            params: Dataclass parameter instance matching ``contract.params_type``.

        Returns:
            The decoded query result matching ``contract.result_type``.

        """

    @abstractmethod
    async def call_mutation(self, contract: MutationContract[P, R], params: P) -> R:
        """Execute a :class:`MutationContract` and return its decoded result.

        Args:
            contract: Mutation contract declaration to execute.
            params: Dataclass parameter instance matching ``contract.params_type``.

        Returns:
            The decoded mutation result matching ``contract.result_type``.

        """

    @abstractmethod
    def stream_query(self, contract: StreamingQueryContract[P, Chunk], params: P) -> RpcStream[Chunk]:
        """Start a finite streaming query and return its :class:`~webcompy.rpc.RpcStream`.

        Args:
            contract: Streaming query contract declaration.
            params: Dataclass parameter instance matching ``contract.params_type``.

        Returns:
            An :class:`~webcompy.rpc.RpcStream` yielding decoded chunks.

        """

    async def flush(self) -> None:
        """Flush any buffered local durability state if supported by the transport."""
        return None

    async def close(self) -> None:
        """Release resources held by this data source in the active scope."""
        return None


class ServerDataSource(DataSource):
    """DataSource backed by a server JSON-RPC / WCPB v1 transport.

    Supports HTTP (:class:`~webcompy.rpc.RpcHttpClient`), WebSocket
    (:class:`~webcompy.rpc.RpcWsClient`), or any custom
    :class:`~webcompy.rpc.RpcTransport`.

    Args:
        name: Logical registration name. Defaults to ``"default"``.
        transport: Transport selector (``"http"`` or ``"ws"``) or an explicit
            :class:`~webcompy.rpc.RpcTransport` instance.
        ws_url: Optional WebSocket URL used when ``transport="ws"``.

    Attributes:
        name: Logical registration name of this data source.

    Raises:
        ValueError: If ``transport`` is an unsupported string value.

    """

    def __init__(
        self,
        *,
        name: str = "default",
        transport: Literal["http", "ws"] | RpcTransport = "http",
        ws_url: str | None = None,
    ) -> None:
        super().__init__(name=name)
        if isinstance(transport, str) and transport not in ("http", "ws"):
            raise ValueError(
                f"Unsupported ServerDataSource transport {transport!r}; expected 'http', 'ws', or RpcTransport"
            )
        self._transport_spec = transport
        self._ws_url = ws_url
        self._resolved_transport: RpcTransport | None = None if isinstance(transport, str) else transport

    def _get_transport(self) -> RpcTransport:
        if self._resolved_transport is None:
            if self._transport_spec == "http":
                self._resolved_transport = RpcHttpClient()
            elif self._transport_spec == "ws":
                self._resolved_transport = RpcWsClient(self._ws_url) if self._ws_url is not None else RpcWsClient()
            else:
                assert not isinstance(self._transport_spec, str)
                self._resolved_transport = self._transport_spec
        return self._resolved_transport

    async def call_query(self, contract: QueryContract[P, R], params: P) -> R:
        """Execute a query contract over the configured server RPC transport.

        Args:
            contract: Query contract declaration.
            params: Query parameters dataclass instance.

        Returns:
            Decoded query response.

        """
        return await contract.procedure(self._get_transport(), params)

    async def call_mutation(self, contract: MutationContract[P, R], params: P) -> R:
        """Execute a mutation contract over the configured server RPC transport.

        Args:
            contract: Mutation contract declaration.
            params: Mutation parameters dataclass instance.

        Returns:
            Decoded mutation response.

        """
        return await contract.procedure(self._get_transport(), params)

    def stream_query(self, contract: StreamingQueryContract[P, Chunk], params: P) -> RpcStream[Chunk]:
        """Start a streaming query over the configured server RPC transport.

        Args:
            contract: Streaming query contract declaration.
            params: Streaming query parameters dataclass instance.

        Returns:
            An :class:`~webcompy.rpc.RpcStream` yielding decoded chunks.

        """
        return contract.procedure(self._get_transport(), params)

    async def close(self) -> None:
        """Close the underlying WebSocket transport if one was created."""
        transport = self._resolved_transport
        if isinstance(transport, RpcWsClient):
            transport.close()


class _DataSourceRegistry:
    """Per-DIScope registry storing named DataSource instances and pinned worker leases."""

    def __init__(self, *, parent: _DataSourceRegistry | None = None) -> None:
        self._parent = parent
        self._sources: dict[str, DataSource] = {}
        self._pinned_leases: dict[str, tuple[WorkerClient, set[object]]] = {}

    def register(self, name: str, source: DataSource) -> None:
        self._sources[name] = source

    def get(self, name: str) -> DataSource | None:
        if name in self._sources:
            return self._sources[name]
        if self._parent is not None:
            return self._parent.get(name)
        return None

    def _root(self) -> _DataSourceRegistry:
        cur = self
        while cur._parent is not None:
            cur = cur._parent
        return cur

    def acquire_pinned_lease(
        self,
        worker_name: str,
        owner: object,
        factory: Callable[[], WorkerClient],
    ) -> tuple[WorkerClient, bool]:
        root = self._root()
        entry = root._pinned_leases.get(worker_name)
        if entry is not None and not entry[0]._closed:
            client, owners = entry
            owners.add(owner)
            return client, False
        client = factory()
        root._pinned_leases[worker_name] = (client, {owner})
        return client, True

    def release_pinned_lease(self, worker_name: str, owner: object) -> WorkerClient | None:
        root = self._root()
        entry = root._pinned_leases.get(worker_name)
        if entry is None:
            return None
        client, owners = entry
        owners.discard(owner)
        if not owners:
            root._pinned_leases.pop(worker_name, None)
            return client
        return None


_DATA_SOURCE_REGISTRY_KEY: InjectKey[_DataSourceRegistry] = InjectKey("webcompy-data-sources")


def _get_current_scope() -> DIScope:
    scope = _active_di_scope.get(None)
    if scope is not None:
        return scope
    app_scope = _get_app_di_scope()
    if app_scope is None:
        raise RuntimeError("No active DIScope is available")
    return app_scope


def _get_or_create_registry(scope: DIScope | None = None) -> _DataSourceRegistry:
    if scope is not None:
        local = scope._providers.get(_DATA_SOURCE_REGISTRY_KEY)
        if isinstance(local, _DataSourceRegistry):
            return local
        parent_reg = scope.inject(_DATA_SOURCE_REGISTRY_KEY, default=None)
        registry = _DataSourceRegistry(parent=parent_reg if isinstance(parent_reg, _DataSourceRegistry) else None)
        scope.provide(_DATA_SOURCE_REGISTRY_KEY, registry)
        return registry

    active = _get_current_scope()
    parent_reg = active.inject(_DATA_SOURCE_REGISTRY_KEY, default=None)
    local = active._providers.get(_DATA_SOURCE_REGISTRY_KEY)
    from webcompy.di import _pending_di_parent

    if isinstance(local, _DataSourceRegistry) and _pending_di_parent.get() is None:
        return local
    registry = _DataSourceRegistry(parent=parent_reg if isinstance(parent_reg, _DataSourceRegistry) else None)
    provide(_DATA_SOURCE_REGISTRY_KEY, registry)
    return registry


def _schedule_background_connect(client: WorkerClient, scope: DIScope) -> None:
    async def _warm() -> None:
        with contextlib.suppress(Exception):
            session = getattr(client, "_session", None)
            if session is not None:
                await session.ensure_connected()

    scheduler = scope.inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    if scheduler is not None:
        scheduler.schedule(_warm(), render=False)
        return
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return
    _aio_run_task(_warm())


class WorkerDataSource(DataSource):
    """DataSource backed by a Single-Writer :class:`~webcompy.worker.WebWorker`.

    Always acquires the target worker with ``shared=True`` to prevent split-writer
    races. When ``pin=True`` (default) and provided on a live-client
    ``RenderContext`` (or test scope with ``InProcessWorkerPort``), eagerly
    acquires a context-lifetime refcounted pinned ``shared=True`` lease on
    ``_WorkerClientPool`` and schedules background connection warming so
    ephemeral ``WorkerPoolExecutor`` slots cannot collaterally terminate the
    worker on idle reclamation, shutdown, or ``cancel(force=True)``. When
    ``pin=False``, registration does not eagerly acquire a lease or warm the
    worker; a refcounted ``shared=True`` lease is acquired lazily on first call.
    Inside another Web Worker or ``WorkerPoolExecutor`` task, routes
    automatically via ``inject_worker_peer(worker, shared=True)``.

    Args:
        worker: Target :class:`~webcompy.worker.WebWorker` descriptor.
        name: Logical registration name. Defaults to ``"default"``.
        pin: Whether to eagerly acquire a pinned shared worker lease and
            schedule background connection warming when provided on a
            live-client context. Defaults to ``True``.

    Attributes:
        name: Logical registration name of this data source.
        worker: Target :class:`~webcompy.worker.WebWorker` instance.
        pin: Whether eager worker pinning and background warming is enabled.

    Raises:
        TypeError: If ``worker`` is not a :class:`~webcompy.worker.WebWorker` or
            ``pin`` is not a ``bool``.

    """

    def __init__(self, worker: WebWorker, *, name: str = "default", pin: bool = True) -> None:
        super().__init__(name=name)
        if not isinstance(worker, WebWorker):
            raise TypeError(f"WorkerDataSource requires a WebWorker instance, got {type(worker).__name__}")
        if not isinstance(pin, bool):
            raise TypeError(f"WorkerDataSource pin must be a bool, got {pin!r}")
        self._worker = worker
        self._pin = pin
        self._lease_token: object = object()
        self._pinned_registries: WeakSet[_DataSourceRegistry] = WeakSet()

    @property
    def worker(self) -> WebWorker:
        """Return the target :class:`~webcompy.worker.WebWorker` descriptor."""
        return self._worker

    @property
    def pin(self) -> bool:
        """Return whether eager worker pinning and background warming is enabled."""
        return self._pin

    def _pin_on_scope(
        self,
        scope: DIScope,
        registry: _DataSourceRegistry,
        *,
        warm: bool | None = None,
    ) -> WorkerClient | None:
        peer_pool = scope.inject(_WORKER_PEER_POOL_KEY, default=None)
        if isinstance(peer_pool, _PeerClientPool):
            return None

        port = scope.inject(WORKER_PORT_KEY, default=None)
        if port is None or getattr(port, "noop", False):
            return None

        pool = scope.inject(_WORKER_CLIENT_POOL_KEY, default=None)
        if not isinstance(pool, _WorkerClientPool):
            return None

        client, created = registry.acquire_pinned_lease(
            self._worker.name,
            self._lease_token,
            lambda: pool.acquire_shared(self._worker, port),
        )
        self._pinned_registries.add(registry._root())
        should_warm = self._pin if warm is None else warm
        if created and should_warm:
            _schedule_background_connect(client, scope)
        return client

    def _resolve_client(self) -> WorkerClient:
        peer_pool = inject(_WORKER_PEER_POOL_KEY, default=None)
        if isinstance(peer_pool, _PeerClientPool):
            return inject_worker_peer(self._worker, shared=True)

        scope = _get_current_scope()
        registry = _get_or_create_registry(scope)
        client = self._pin_on_scope(scope, registry, warm=self._pin)
        if client is not None:
            return client
        raise RuntimeError(
            f"WorkerDataSource({self._worker.name!r}) requires a live Web Worker runtime or InProcessWorkerPort"
        )

    async def call_query(self, contract: QueryContract[P, R], params: P) -> R:
        """Execute a query contract against the shared worker.

        Args:
            contract: Query contract declaration.
            params: Query parameters dataclass instance.

        Returns:
            Decoded query response.

        """
        client = self._resolve_client()
        return await contract.procedure(client, params)

    async def call_mutation(self, contract: MutationContract[P, R], params: P) -> R:
        """Execute a mutation contract against the shared worker.

        Args:
            contract: Mutation contract declaration.
            params: Mutation parameters dataclass instance.

        Returns:
            Decoded mutation response.

        """
        client = self._resolve_client()
        return await contract.procedure(client, params)

    def stream_query(self, contract: StreamingQueryContract[P, Chunk], params: P) -> RpcStream[Chunk]:
        """Start a streaming query against the shared worker.

        Args:
            contract: Streaming query contract declaration.
            params: Streaming query parameters dataclass instance.

        Returns:
            An :class:`~webcompy.rpc.RpcStream` yielding decoded chunks.

        """
        client = self._resolve_client()
        return contract.procedure(client, params)

    async def flush(self) -> None:
        """Await the worker's internal durability flush barrier.

        When the worker does not expose the flush procedure (for example a
        plain :class:`~webcompy.worker.WebWorker` with manual handlers and no
        :class:`~webcompy.data.SqliteWorkerConnection` bound), this is a
        no-op, matching the base :meth:`DataSource.flush` contract of
        flushing only when supported by the transport. Any other RPC failure
        from the worker propagates to the caller.
        """
        client = self._resolve_client()
        try:
            await _FLUSH_PROCEDURE(client, _ControlEmptyParams())
        except RpcError as err:
            if err.code == METHOD_NOT_FOUND:
                return
            raise

    async def close(self) -> None:
        """Release any pinned shared worker lease held by this data source.

        Safe to call after the DI scope has exited and idempotent across
        repeated calls. When multiple :class:`WorkerDataSource` instances
        pin the same worker in a context, the underlying shared lease is
        closed only after the last owner closes.
        """
        roots: set[_DataSourceRegistry] = set(self._pinned_registries)
        self._pinned_registries.clear()
        try:
            scope = _get_current_scope()
        except RuntimeError:
            scope = None
        if scope is not None:
            active_reg = scope.inject(_DATA_SOURCE_REGISTRY_KEY, default=None)
            if isinstance(active_reg, _DataSourceRegistry):
                roots.add(active_reg._root())
        for root_reg in roots:
            lease = root_reg.release_pinned_lease(self._worker.name, self._lease_token)
            if lease is not None:
                await lease.close()


def provide_data_source(
    source: DataSource,
    *,
    name: str | None = None,
    app: WebComPyApp | None = None,
) -> DataSource:
    """Register a :class:`DataSource` in the active DI scope or on a :class:`WebComPyApp`.

    When ``app`` is supplied, registers a context-init hook so every new
    ``RenderContext`` receives its own per-context registry entry and pins any
    :class:`WorkerDataSource` with ``pin=True`` immediately on live-client
    startup. When ``app`` is omitted, registers ``source`` in the active
    ``DIScope`` (creating a child registry on component shadowing) and pins
    :class:`WorkerDataSource` with ``pin=True`` when a non-noop worker port is
    available.

    Registering under the same logical ``name`` in a subtree shadows the
    parent registration for new fetches in that subtree, but the
    ``ClientQueryCache`` keys entries by logical
    ``(source_name, contract.name, params_key)``, so identical queries under
    the same name still share L1/L2 cache entries and singleflight fetches
    across the shadow boundary. Use a distinct ``name`` for an independent
    cache namespace.

    Args:
        source: :class:`DataSource` instance to register.
        name: Optional logical name override. Defaults to ``source.name``.
        app: Optional :class:`~webcompy.app.WebComPyApp` for application-level
            registration before any ``RenderContext`` exists.

    Returns:
        The registered ``source`` instance.

    Raises:
        TypeError: If ``source`` is not a :class:`DataSource`.
        ValueError: If the resolved registration name is empty.

    """
    if not isinstance(source, DataSource):
        raise TypeError(f"Expected a DataSource instance, got {type(source).__name__}")
    reg_name = source.name if name is None else name
    if not isinstance(reg_name, str) or not reg_name.strip():
        raise ValueError("DataSource registration name must be a non-empty string")

    if app is not None:

        def _init_on_context(ctx: RenderContext) -> None:
            registry = _get_or_create_registry(ctx.di_scope)
            registry.register(reg_name, source)
            if isinstance(source, WorkerDataSource) and source.pin and ctx.is_live_client:
                source._pin_on_scope(ctx.di_scope, registry)

        app._add_context_init_hook(_init_on_context, key=("webcompy.data.data_source", reg_name))
        return source

    registry = _get_or_create_registry()
    registry.register(reg_name, source)
    if isinstance(source, WorkerDataSource) and source.pin:
        active_scope = _get_current_scope()
        source._pin_on_scope(active_scope, registry)
    return source


def inject_data_source(name: str = "default") -> DataSource:
    """Resolve a named :class:`DataSource` from the active DI scope chain.

    If ``name == "default"`` and no explicit data source has been provided,
    lazily creates and caches a ``ServerDataSource(name="default", transport="http")``
    on the active scope.

    Args:
        name: Logical registration name to resolve. Defaults to ``"default"``.

    Returns:
        The resolved :class:`DataSource`.

    Raises:
        LookupError: If a non-default ``name`` is not registered in the active
            scope chain.

    """
    scope = _get_current_scope()
    registry = scope.inject(_DATA_SOURCE_REGISTRY_KEY, default=None)
    if isinstance(registry, _DataSourceRegistry):
        found = registry.get(name)
        if found is not None:
            return found
    if name == "default":
        default_source = ServerDataSource(name="default", transport="http")
        _get_or_create_registry(scope).register("default", default_source)
        return default_source
    raise LookupError(f"No DataSource registered under name {name!r}")


__all__ = [
    "DataSource",
    "ServerDataSource",
    "WorkerDataSource",
    "inject_data_source",
    "provide_data_source",
]
