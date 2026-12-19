"""Server plugin lifecycle, DI provisioning, and credential-safe RPC error sanitization."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from pathlib import Path
from types import EllipsisType
from typing import Any, TypeVar

from webcompy.di._scope import DIScope
from webcompy.rpc._errors import INTERNAL_ERROR, RpcError
from webcompy.rpc._registry import ProcedureRegistry
from webcompy_data.contracts import MutationContract, QueryContract, StreamingQueryContract
from webcompy_data_server.cache import PrincipalResolver, ServerCacheBackend, ServerCacheStore
from webcompy_data_server.config import CacheScope, ConnectionsConfig, load_connections_config
from webcompy_data_server.connection import (
    DATA_CONNECTIONS_KEY,
    SERVER_CACHE_STORE_KEY,
    BaseConnection,
    DeclarativeBinding,
    bind_mutation,
    bind_query,
    bind_streaming_query,
    get_registry_bindings,
    inject_connection,
)
from webcompy_data_server.registry import ConnectorRegistry, get_default_registry
from webcompy_data_server.secrets import ConnectionConfigError, SecretValue, sanitize_error_message
from webcompy_server._plugin import NextServerRpcCall, ServerPlugin, ServerRpcCall, ServerRpcMiddleware

_logger = logging.getLogger(__name__)

P = TypeVar("P")
R = TypeVar("R")
Chunk = TypeVar("Chunk")


class _DataServerRpcMiddleware:
    def __init__(self, plugin: DataServerPlugin) -> None:
        self._plugin = plugin

    async def __call__(self, call: ServerRpcCall, next_call: NextServerRpcCall) -> Any:
        try:
            return await next_call(call)
        except RpcError:
            raise
        except asyncio.CancelledError:
            raise
        except Exception as err:
            secrets = self._plugin._collect_all_secrets()
            safe_detail = sanitize_error_message(str(err), secrets=secrets)
            _logger.error(
                "Data server RPC %r (%s) failed with %s: %s",
                call.method,
                call.kind,
                type(err).__name__,
                safe_detail,
            )
            raise RpcError(INTERNAL_ERROR, "Database operation failed") from None


class DataServerPlugin(ServerPlugin):
    """Server-only lifecycle plugin managing database connections, caching, and error sanitization.

    Loads ``connections.toml`` and environment overrides during ``on_startup``,
    instantiates configured :class:`BaseConnection` objects via
    :class:`ConnectorRegistry`, validates all declarative contract bindings,
    provisions connections and :class:`ServerCacheStore` into ``server_scope``,
    sanitizes non-``RpcError`` database exceptions through server RPC
    middleware, and closes all connections in reverse startup order on
    ``on_shutdown``.

    See https://webcompy.net/llms.txt for LLM-readable data-server docs.

    Args:
        connections: Optional mapping of logical connection name to either a
            pre-constructed :class:`BaseConnection` instance or an explicit
            option mapping overriding ``connections.toml`` / environment values.
        file_path: Explicit path to ``connections.toml``, ``None`` to disable
            file discovery, or ``...`` to auto-discover.
        base_dir: Base directory for TOML discovery and relative paths.
        load_env: Whether to read ``WEBCOMPY_CONNECTIONS_FILE`` and
            ``WEBCOMPY_CONN_*`` environment variables. Defaults to ``True``.
        environ: Optional environment mapping overriding ``os.environ``.
        registry: Optional :class:`ConnectorRegistry` override. Defaults to the
            default registry.
        rpc_registries: Optional sequence of :class:`~webcompy.rpc.ProcedureRegistry`
            instances whose declarative bindings are validated at startup.
        principal_resolver: Optional callable resolving an authenticated
            principal key from :class:`~webcompy.rpc.RpcRequestContext`.
        cache_backend: Optional custom :class:`ServerCacheBackend`.
        verify_on_startup: When ``True``, invokes ``await conn.healthcheck()``
            on every configured connection during ``on_startup``.

    Attributes:
        name: Human-readable plugin name (``"webcompy-data-server"``).
        config: Loaded :class:`ConnectionsConfig` after startup, or ``None``.
        cache_store: Active :class:`ServerCacheStore` instance.
        connections: Mapping of active :class:`BaseConnection` instances by name.

    Raises:
        ConnectionConfigError: If an entry in ``connections`` is neither a
            :class:`BaseConnection` nor a configuration mapping.

    """

    name: str = "webcompy-data-server"

    def __init__(
        self,
        *,
        connections: Mapping[str, BaseConnection[Any] | Mapping[str, Any]] | None = None,
        file_path: str | Path | EllipsisType | None = ...,
        base_dir: str | Path | None = None,
        load_env: bool = True,
        environ: Mapping[str, str] | None = None,
        registry: ConnectorRegistry | None = None,
        rpc_registries: Sequence[ProcedureRegistry] = (),
        principal_resolver: PrincipalResolver | None = None,
        cache_backend: ServerCacheBackend | None = None,
        verify_on_startup: bool = False,
    ) -> None:
        self._explicit_instances: dict[str, BaseConnection[Any]] = {}
        self._explicit_overrides: dict[str, Mapping[str, Any]] = {}
        if connections:
            for conn_name, spec in connections.items():
                if isinstance(spec, BaseConnection):
                    self._explicit_instances[conn_name] = spec
                elif isinstance(spec, Mapping):
                    self._explicit_overrides[conn_name] = dict(spec)
                else:
                    raise ConnectionConfigError(
                        f"Connection entry {conn_name!r} must be a BaseConnection or option mapping, "
                        f"got {type(spec).__name__}"
                    )

        self._file_path = file_path
        self._base_dir = base_dir
        self._load_env = load_env
        self._environ = environ
        self._registry: ConnectorRegistry = registry if registry is not None else get_default_registry()
        self._rpc_registries: list[ProcedureRegistry] = list(rpc_registries)
        self._verify_on_startup = verify_on_startup
        self.cache_store: ServerCacheStore = ServerCacheStore(
            backend=cache_backend,
            principal_resolver=principal_resolver,
        )
        self.config: ConnectionsConfig | None = None
        self._connections: dict[str, BaseConnection[Any]] = {}
        self._startup_order: list[BaseConnection[Any]] = []
        self._middleware = _DataServerRpcMiddleware(self)

    @property
    def connections(self) -> Mapping[str, BaseConnection[Any]]:
        """Return a read-only view of initialized connections by logical name."""
        return dict(self._connections)

    def _collect_all_secrets(self) -> tuple[SecretValue, ...]:
        secrets: list[SecretValue] = []
        for conn in self._connections.values():
            secrets.extend(conn.collect_secrets())
        if self.config is not None:
            for entry in self.config.connections.values():
                for val in entry.options.values():
                    if isinstance(val, SecretValue):
                        secrets.append(val)
        return tuple(secrets)

    def _collect_bindings(self) -> list[DeclarativeBinding]:
        bindings: list[DeclarativeBinding] = []
        seen_ids: set[int] = set()
        for reg in self._rpc_registries:
            reg_id = id(reg)
            if reg_id in seen_ids:
                continue
            seen_ids.add(reg_id)
            bindings.extend(get_registry_bindings(reg))
        return bindings

    def bind_query(
        self,
        registry: ProcedureRegistry,
        contract: QueryContract[P, R],
        handler_or_sql: str | Callable[[Any, P], R | Awaitable[R]] | None = None,
        *,
        connection: str = "default",
        ttl: float | None = None,
        cache_scope: CacheScope | None = None,
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
        **sql_kwargs: Any,
    ) -> Any:
        """Declaratively bind a :class:`~webcompy_data.QueryContract` validated by this plugin at startup.

        Args:
            registry: Target :class:`~webcompy.rpc.ProcedureRegistry`.
            contract: Query contract declaration.
            handler_or_sql: SQL string, callable ``(client, params) -> R``, or
                ``None`` to use as a decorator.
            connection: Logical connection name. Defaults to ``"default"``.
            ttl: Optional per-route cache TTL override in seconds.
            cache_scope: Optional per-route cache scope override.
            row_factory: Optional mapper for SQL string results.
            **sql_kwargs: Additional connector-specific SQL execution options.

        Returns:
            ``None`` when bound directly, or a decorator when ``handler_or_sql``
            is omitted.

        """
        if registry not in self._rpc_registries:
            self._rpc_registries.append(registry)
        return bind_query(
            registry,
            contract,
            handler_or_sql,
            connection=connection,
            ttl=ttl,
            cache_scope=cache_scope,
            row_factory=row_factory,
            **sql_kwargs,
        )

    def bind_mutation(
        self,
        registry: ProcedureRegistry,
        contract: MutationContract[P, R],
        handler_or_sql: str | Callable[[Any, P], R | Awaitable[R]] | None = None,
        *,
        connection: str = "default",
        invalidates_tags: Sequence[str] = (),
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
        **sql_kwargs: Any,
    ) -> Any:
        """Declaratively bind a :class:`~webcompy_data.MutationContract` validated by this plugin at startup.

        Args:
            registry: Target :class:`~webcompy.rpc.ProcedureRegistry`.
            contract: Mutation contract declaration.
            handler_or_sql: SQL string, callable ``(client, params) -> R``, or
                ``None`` to use as a decorator.
            connection: Logical connection name. Defaults to ``"default"``.
            invalidates_tags: Additional cache tags invalidated on success.
            row_factory: Optional mapper for SQL string results.
            **sql_kwargs: Additional connector-specific SQL execution options.

        Returns:
            ``None`` when bound directly, or a decorator when ``handler_or_sql``
            is omitted.

        """
        if registry not in self._rpc_registries:
            self._rpc_registries.append(registry)
        return bind_mutation(
            registry,
            contract,
            handler_or_sql,
            connection=connection,
            invalidates_tags=invalidates_tags,
            row_factory=row_factory,
            **sql_kwargs,
        )

    def bind_streaming_query(
        self,
        registry: ProcedureRegistry,
        contract: StreamingQueryContract[P, Chunk],
        handler_or_sql: str | Callable[[Any, P], AsyncIterator[Chunk]] | None = None,
        *,
        connection: str = "default",
        chunk_size: int | None = None,
        **sql_kwargs: Any,
    ) -> Any:
        """Declaratively bind a :class:`~webcompy_data.StreamingQueryContract` validated by this plugin at startup.

        Args:
            registry: Target :class:`~webcompy.rpc.ProcedureRegistry`.
            contract: Streaming query contract declaration.
            handler_or_sql: SQL string, async generator callable, or ``None``
                to use as a decorator.
            connection: Logical connection name. Defaults to ``"default"``.
            chunk_size: Optional maximum rows per streamed chunk.
            **sql_kwargs: Additional connector-specific SQL execution options.

        Returns:
            ``None`` when bound directly, or a decorator when ``handler_or_sql``
            is omitted.

        """
        if registry not in self._rpc_registries:
            self._rpc_registries.append(registry)
        return bind_streaming_query(
            registry,
            contract,
            handler_or_sql,
            connection=connection,
            chunk_size=chunk_size,
            **sql_kwargs,
        )

    async def _open_and_verify(self, built_connections: dict[str, BaseConnection[Any]]) -> list[BaseConnection[Any]]:
        opened: list[BaseConnection[Any]] = []
        try:
            for conn in built_connections.values():
                await conn.open()
                opened.append(conn)
                if self._verify_on_startup:
                    healthy = await conn.healthcheck()
                    if not healthy:
                        raise ConnectionConfigError(f"Startup healthcheck returned False for connection {conn.name!r}")
        except BaseException:
            for started_conn in reversed(opened):
                try:
                    await started_conn.close()
                except Exception:
                    _logger.exception(
                        "Failed closing connection %r during startup rollback",
                        started_conn.name,
                    )
            raise
        return opened

    async def on_startup(self, scope: DIScope) -> None:
        """Load config, instantiate and validate connections, open pools, and provision DI.

        Args:
            scope: Application-owned server :class:`~webcompy.di.DIScope`.

        Raises:
            ConnectionConfigError: If configuration loading, declarative binding
                validation, or startup healthchecks fail.

        """
        loaded_config = load_connections_config(
            file_path=self._file_path,
            base_dir=self._base_dir,
            load_env=self._load_env,
            environ=self._environ,
            overrides=self._explicit_overrides or None,
            registry=self._registry,
        )
        self.config = loaded_config

        built_connections: dict[str, BaseConnection[Any]] = {}
        for conn_name, entry in loaded_config.connections.items():
            if conn_name in self._explicit_instances:
                continue
            built_connections[conn_name] = self._registry.create(
                conn_name,
                entry.type,
                **dict(entry.options),
            )
        for conn_name, instance in self._explicit_instances.items():
            instance.name = conn_name
            instance.validate_cache_scope(instance.cache_scope)
            built_connections[conn_name] = instance

        for binding in self._collect_bindings():
            conn = built_connections.get(binding.connection_name)
            if conn is None:
                raise ConnectionConfigError(
                    f"Declarative binding for contract {binding.contract_name!r} references "
                    f"unknown connection {binding.connection_name!r}"
                )
            if binding.cache_scope is not None:
                conn.validate_cache_scope(binding.cache_scope, context=binding.contract_name)

        opened = await self._open_and_verify(built_connections)

        self._connections = built_connections
        self._startup_order = opened
        self.cache_store.bind_server_scope(scope)
        scope.provide(DATA_CONNECTIONS_KEY, self._connections)
        scope.provide(SERVER_CACHE_STORE_KEY, self.cache_store)

    async def on_shutdown(self, scope: DIScope) -> None:
        """Close all managed connections in reverse startup order and clear cache.

        Args:
            scope: Application-owned server :class:`~webcompy.di.DIScope`.

        """
        for conn in reversed(self._startup_order):
            try:
                await conn.close()
            except Exception:
                _logger.exception("Failed closing connection %r during shutdown", conn.name)
        self._startup_order.clear()
        self._connections.clear()
        self.cache_store.bind_server_scope(None)
        self.cache_store.clear()

    def get_server_rpc_middlewares(self) -> Sequence[ServerRpcMiddleware]:
        """Return the credential-sanitizing server RPC middleware for this plugin.

        Returns:
            Single-element tuple containing the data server RPC middleware.

        """
        return (self._middleware,)


__all__ = [
    "DataServerPlugin",
    "inject_connection",
]
