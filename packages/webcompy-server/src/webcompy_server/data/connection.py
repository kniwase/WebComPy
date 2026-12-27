"""Abstract ``BaseConnection``, DI helpers, and declarative RPC contract binding."""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import inspect
import math
import types
import typing
import weakref
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, ClassVar, Generic, Literal, TypeVar, cast

from webcompy.data.contracts import MutationContract, QueryContract, StreamingQueryContract
from webcompy.di import InjectionError, InjectKey, inject
from webcompy.rpc._registry import ProcedureRegistry
from webcompy_server.data.cache import ServerCacheStore
from webcompy_server.data.config import CacheScope, ConnectionScope
from webcompy_server.data.secrets import ConnectionConfigError, SecretValue

TClient = TypeVar("TClient")
P = TypeVar("P")
R = TypeVar("R")
Chunk = TypeVar("Chunk")

DATA_CONNECTIONS_KEY: InjectKey[dict[str, BaseConnection[Any]]] = InjectKey("webcompy_server.data.connections")
"""DI key providing the server-scoped mapping of named :class:`BaseConnection` instances."""

SERVER_CACHE_STORE_KEY: InjectKey[ServerCacheStore] = InjectKey("webcompy_server.data.cache_store")
"""DI key providing the server-scoped :class:`ServerCacheStore` instance."""

_VALID_CACHE_SCOPES = frozenset({"global", "user", "none"})
_VALID_SCOPES = frozenset({"singleton", "request"})
_REGISTRY_BINDINGS_ATTR = "_wcp_data_server_bindings"


@dataclass(frozen=True, slots=True)
class DeclarativeBinding:
    """Metadata recorded for an import-time declarative contract binding.

    Args:
        kind: Operation kind (``"query"``, ``"mutation"``, or ``"stream"``).
        contract_name: Registered contract / RPC method name.
        connection_name: Target logical connection name resolved via DI.
        cache_scope: Optional per-binding cache scope override.

    Attributes:
        kind: Operation kind literal.
        contract_name: Registered contract name.
        connection_name: Target logical connection name.
        cache_scope: Optional cache scope override.

    """

    kind: Literal["query", "mutation", "stream"]
    contract_name: str
    connection_name: str
    cache_scope: CacheScope | None = None


def get_registry_bindings(registry: ProcedureRegistry) -> tuple[DeclarativeBinding, ...]:
    """Return all declarative data-server bindings attached to ``registry``.

    Args:
        registry: Target :class:`~webcompy.rpc.ProcedureRegistry`.

    Returns:
        Tuple of :class:`DeclarativeBinding` descriptors registered on ``registry``.

    """
    existing = getattr(registry, _REGISTRY_BINDINGS_ATTR, None)
    if not existing:
        return ()
    return tuple(existing)


def _record_registry_binding(registry: ProcedureRegistry, binding: DeclarativeBinding) -> None:
    existing = getattr(registry, _REGISTRY_BINDINGS_ATTR, None)
    if existing is None:
        existing = []
        setattr(registry, _REGISTRY_BINDINGS_ATTR, existing)
    existing.append(binding)


def inject_connection(name: str = "default") -> BaseConnection[Any]:
    """Resolve a named :class:`BaseConnection` from the active server or request DI scope.

    Args:
        name: Logical connection name configured on :class:`DataServerPlugin`.
            Defaults to ``"default"``.

    Returns:
        The registered :class:`BaseConnection` instance.

    Raises:
        ConnectionConfigError: If no :class:`DataServerPlugin` connections are
            provisioned in the active DI scope or ``name`` is not registered.

    """
    try:
        connections = inject(DATA_CONNECTIONS_KEY)
    except (LookupError, InjectionError) as err:
        raise ConnectionConfigError(
            f"No DataServerPlugin connections are available in the active DI scope when resolving {name!r}"
        ) from err
    conn = connections.get(name)
    if conn is None:
        available = ", ".join(sorted(connections)) or "(none)"
        raise ConnectionConfigError(f"Unknown data connection {name!r}; configured connections: {available}")
    return conn


def get_server_cache_store() -> ServerCacheStore | None:
    """Resolve the active :class:`ServerCacheStore` from DI, or ``None`` if absent.

    Returns:
        The provisioned :class:`ServerCacheStore`, or ``None`` outside a
        :class:`DataServerPlugin` scope.

    """
    try:
        return inject(SERVER_CACHE_STORE_KEY)
    except (LookupError, InjectionError):
        return None


def params_to_dict(params: Any) -> dict[str, Any]:
    """Convert dataclass or mapping contract parameters into a flat dictionary.

    Args:
        params: Dataclass instance or mapping of named SQL parameters.

    Returns:
        Dictionary mapping parameter names to values.

    Raises:
        TypeError: If ``params`` is neither a dataclass instance nor a mapping.

    """
    if params is None:
        return {}
    if dataclasses.is_dataclass(params) and not isinstance(params, type):
        return {f.name: getattr(params, f.name) for f in dataclasses.fields(params)}
    if isinstance(params, Mapping):
        return dict(params)
    raise TypeError(f"Expected dataclass or mapping params for SQL binding, got {type(params).__name__}")


def _unwrap_optional(tp: Any) -> tuple[Any, bool]:
    origin = typing.get_origin(tp)
    if origin in (typing.Union, types.UnionType):
        args = typing.get_args(tp)
        non_none = [arg for arg in args if arg is not type(None)]
        if len(non_none) == 1 and len(non_none) < len(args):
            return non_none[0], True
    return tp, False


def _coerce_single_row(columns: Sequence[str], row: Sequence[Any], target_type: Any) -> Any:
    if target_type is Any or target_type is object:
        return dict(zip(columns, row, strict=False)) if columns else tuple(row)
    if target_type is dict or typing.get_origin(target_type) is dict:
        return dict(zip(columns, row, strict=False))
    if target_type is tuple or typing.get_origin(target_type) is tuple:
        return tuple(row)
    if dataclasses.is_dataclass(target_type) and isinstance(target_type, type):
        row_map = dict(zip(columns, row, strict=False))
        field_names = {f.name for f in dataclasses.fields(target_type)}
        filtered = {k: v for k, v in row_map.items() if k in field_names}
        return target_type(**filtered)
    if len(row) == 1:
        val = row[0]
        if val is None:
            return None
        if target_type in (int, float, str, bool, bytes) and not isinstance(val, target_type):
            return target_type(val)
        return val
    return dict(zip(columns, row, strict=False))


def coerce_rows_to_result_type(
    columns: Sequence[str],
    rows: Sequence[Sequence[Any]],
    result_type: Any,
) -> Any:
    """Coerce tabular SQL ``(columns, rows)`` into ``result_type``.

    Args:
        columns: Ordered column names returned by the database cursor.
        rows: Sequence of row value tuples/sequences.
        result_type: Declared contract ``result_type`` or ``chunk_type``.

    Returns:
        Converted Python object matching ``result_type``.

    Raises:
        ValueError: If a non-optional single-row result type receives zero rows.

    """
    if result_type is type(None) or result_type is None:
        return None
    inner_type, is_optional = _unwrap_optional(result_type)
    origin = typing.get_origin(inner_type)
    args = typing.get_args(inner_type)

    if origin in (list, Sequence):
        elem_type = args[0] if args else Any
        return [_coerce_single_row(columns, row, elem_type) for row in rows]
    if origin is tuple and len(args) == 2 and args[1] is Ellipsis:
        elem_type = args[0]
        return tuple(_coerce_single_row(columns, row, elem_type) for row in rows)
    if inner_type is list:
        return [dict(zip(columns, row, strict=False)) for row in rows]

    if dataclasses.is_dataclass(inner_type) and isinstance(inner_type, type):
        dc_fields = dataclasses.fields(inner_type)
        if len(dc_fields) == 1 and dc_fields[0].name not in columns:
            try:
                hints = typing.get_type_hints(inner_type)
                field_hint = hints.get(dc_fields[0].name, dc_fields[0].type)
            except Exception:
                field_hint = dc_fields[0].type
            field_origin = typing.get_origin(field_hint)
            field_args = typing.get_args(field_hint)
            if field_origin in (list, Sequence):
                elem_type = field_args[0] if field_args else Any
                items = [_coerce_single_row(columns, row, elem_type) for row in rows]
                return inner_type(**{dc_fields[0].name: items})
            if field_origin is tuple and len(field_args) == 2 and field_args[1] is Ellipsis:
                elem_type = field_args[0]
                items = tuple(_coerce_single_row(columns, row, elem_type) for row in rows)
                return inner_type(**{dc_fields[0].name: items})

    if not rows:
        if is_optional:
            return None
        raise ValueError(f"Query expected a single row for {result_type!r}, but returned 0 rows")
    return _coerce_single_row(columns, rows[0], inner_type)


class BaseConnection(ABC, Generic[TClient]):
    """Abstract base class for server-side database adapters and connectors.

    Manages connection metadata, ``singleton`` vs ``request`` lifecycle leasing
    via ``contextlib.AsyncExitStack``, ``cache_scope`` validation, timeout
    enforcement, and typed contract binding onto :class:`~webcompy.rpc.ProcedureRegistry`.

    Args:
        name: Logical connection name.
        scope: Connection lifecycle scope (``"singleton"`` or ``"request"``).
        default_ttl: Default query cache TTL in seconds. Defaults to ``0.0``.
        cache_scope: Default query cache scope (``"global"``, ``"user"``, or
            ``"none"``). Defaults to ``"user"``.
        timeout_seconds: Per-call timeout in seconds. Defaults to ``30.0``.
        strict_permissions: Whether strict POSIX secret-file permissions apply.

    Attributes:
        name: Logical connection name.
        scope: Connection lifecycle scope.
        default_ttl: Default query cache TTL in seconds.
        cache_scope: Default query cache scope.
        timeout_seconds: Per-call timeout in seconds.
        strict_permissions: Strict POSIX secret-file permission flag.

    Raises:
        ConnectionConfigError: If any lifecycle, timeout, or ``cache_scope``
            invariant is violated.

    """

    connector_type: ClassVar[str] = ""
    config_schema: ClassVar[Mapping[str, type[Any]]] = {}

    def __init__(
        self,
        *,
        name: str = "default",
        scope: ConnectionScope = "singleton",
        default_ttl: float = 0.0,
        cache_scope: CacheScope = "user",
        timeout_seconds: float = 30.0,
        strict_permissions: bool = False,
    ) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ConnectionConfigError("Connection name must be a non-empty string")
        if scope not in _VALID_SCOPES:
            raise ConnectionConfigError(f"Invalid scope {scope!r} for connection {name!r}")
        if cache_scope not in _VALID_CACHE_SCOPES:
            raise ConnectionConfigError(f"Invalid cache_scope {cache_scope!r} for connection {name!r}")
        if isinstance(default_ttl, bool) or not math.isfinite(default_ttl) or default_ttl < 0:
            raise ConnectionConfigError(f"default_ttl must be finite and >= 0, got {default_ttl!r}")
        if isinstance(timeout_seconds, bool) or not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ConnectionConfigError(f"timeout_seconds must be finite and > 0, got {timeout_seconds!r}")

        self.name: str = name
        self.scope: ConnectionScope = scope
        self.default_ttl: float = float(default_ttl)
        self.cache_scope: CacheScope = cache_scope
        self.timeout_seconds: float = float(timeout_seconds)
        self.strict_permissions: bool = bool(strict_permissions)
        self._request_clients: weakref.WeakKeyDictionary[contextlib.AsyncExitStack, TClient] = (
            weakref.WeakKeyDictionary()
        )

        self.validate_cache_scope(self.cache_scope)

    @property
    def requires_user_scoped_cache(self) -> bool:
        """Return whether this connection forbids ``cache_scope="global"``.

        Returns:
            ``True`` when ``scope == "request"`` or a subclass enforces
            per-request isolation.

        """
        return self.scope == "request"

    @property
    def uses_request_exit_stack(self) -> bool:
        """Return whether this connection registers per-request cleanup on ``AsyncExitStack``.

        Returns:
            ``True`` when ``scope == "request"`` or a subclass attaches cleanup
            callbacks to the active request ``AsyncExitStack``.

        """
        return self.scope == "request"

    def validate_cache_scope(self, cache_scope: CacheScope | None, *, context: str = "") -> None:
        """Validate that ``cache_scope`` is permitted for this connection.

        Args:
            cache_scope: Candidate cache scope override or connection default.
            context: Optional diagnostic context (such as a contract name).

        Raises:
            ConnectionConfigError: If ``cache_scope`` is unknown or
                ``"global"`` on a connection requiring user-scoped caching.

        """
        if cache_scope is None:
            return
        if cache_scope not in _VALID_CACHE_SCOPES:
            raise ConnectionConfigError(
                f"Invalid cache_scope {cache_scope!r} for connection {self.name!r}"
                + (f" ({context})" if context else "")
            )
        if cache_scope == "global" and self.requires_user_scoped_cache:
            raise ConnectionConfigError(
                f"Connection {self.name!r} forbids cache_scope='global' because it requires per-user isolation"
                + (f" ({context})" if context else "")
            )

    def collect_secrets(self) -> tuple[SecretValue, ...]:
        """Return any :class:`SecretValue` instances held by this connection for log redaction.

        Returns:
            Tuple of :class:`SecretValue` objects to scrub from server error logs.

        """
        secrets: list[SecretValue] = []
        for value in self.__dict__.values():
            if isinstance(value, SecretValue):
                secrets.append(value)
        return tuple(secrets)

    async def open(self) -> None:
        """Initialize connection resources during plugin startup."""

    @abstractmethod
    async def close(self) -> None:
        """Release all connection pools, clients, and executors."""

    async def healthcheck(self) -> bool:
        """Verify that the underlying database is reachable.

        Returns:
            ``True`` when the connection is healthy.

        """
        return True

    async def _open_request_client(self) -> TClient:
        return await self._get_singleton_client()

    async def _close_request_client(self, client: TClient) -> None:
        return None

    async def _get_singleton_client(self) -> TClient:
        return cast("TClient", self)

    async def acquire_client(self) -> TClient:
        """Return the client handle for the active call, leasing request-scoped clients on ``AsyncExitStack``.

        Returns:
            The connector's singleton or request-isolated ``TClient`` handle.

        Raises:
            ConnectionConfigError: If ``scope == "request"`` and no active
                ``contextlib.AsyncExitStack`` is available in DI.

        """
        if self.scope == "singleton":
            return await self._get_singleton_client()

        try:
            stack = inject(contextlib.AsyncExitStack)
        except (LookupError, InjectionError) as err:
            raise ConnectionConfigError(
                f"Request-scoped connection {self.name!r} requires an active AsyncExitStack in DI"
            ) from err

        existing = self._request_clients.get(stack)
        if existing is not None:
            return existing

        client = await self._open_request_client()
        self._request_clients[stack] = client

        async def _release() -> None:
            self._request_clients.pop(stack, None)
            await self._close_request_client(client)

        stack.push_async_callback(_release)
        return client

    async def execute_query_sql(
        self,
        sql: str,
        params: Mapping[str, Any],
        result_type: Any,
        *,
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Execute a read-only SQL query string for :meth:`bind_query`.

        Args:
            sql: SQL query string passed through to the underlying driver.
            params: Parameter mapping derived from contract params.
            result_type: Target Python result type declared on the contract.
            row_factory: Optional callable converting ``(columns, rows)`` to ``result_type``.
            **kwargs: Connector-specific options.

        Returns:
            Query result coerced to ``result_type``.

        Raises:
            NotImplementedError: If the connector does not implement SQL string execution.

        """
        raise NotImplementedError(f"{type(self).__name__} does not support SQL-string query execution")

    async def execute_mutation_sql(
        self,
        sql: str,
        params: Mapping[str, Any],
        result_type: Any,
        *,
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Execute a transactional SQL mutation string for :meth:`bind_mutation`.

        Args:
            sql: SQL statement string passed through to the underlying driver.
            params: Parameter mapping derived from contract params.
            result_type: Target Python result type declared on the contract.
            row_factory: Optional callable converting ``(columns, rows)`` to ``result_type``.
            **kwargs: Connector-specific options.

        Returns:
            Mutation result coerced to ``result_type``.

        Raises:
            NotImplementedError: If the connector does not implement SQL string execution.

        """
        raise NotImplementedError(f"{type(self).__name__} does not support SQL-string mutation execution")

    async def stream_query_sql(
        self,
        sql: str,
        params: Mapping[str, Any],
        chunk_type: Any,
        *,
        chunk_size: int | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[Any]:
        """Stream results of a SQL query string for :meth:`bind_streaming_query`.

        Args:
            sql: SQL query string passed through to the underlying driver.
            params: Parameter mapping derived from contract params.
            chunk_type: Target Python chunk type declared on the contract.
            chunk_size: Optional maximum rows per emitted chunk.
            **kwargs: Connector-specific options.

        Yields:
            Any: Streamed result chunks matching ``chunk_type``.

        Raises:
            NotImplementedError: If the connector does not implement SQL streaming.

        """
        raise NotImplementedError(f"{type(self).__name__} does not support SQL-string streaming execution")
        yield  # pragma: no cover

    async def _invoke_query(
        self,
        contract: QueryContract[P, R],
        target: str | Callable[[Any, P], R | Awaitable[R]],
        params: P,
        *,
        ttl: float | None = None,
        cache_scope: CacheScope | None = None,
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
        sql_kwargs: Mapping[str, Any] | None = None,
    ) -> R:
        self.validate_cache_scope(cache_scope, context=contract.name)

        async def _execute() -> R:
            if isinstance(target, str):
                coro = self.execute_query_sql(
                    target,
                    params_to_dict(params),
                    contract.result_type,
                    row_factory=row_factory,
                    **dict(sql_kwargs or {}),
                )
                return await asyncio.wait_for(coro, timeout=self.timeout_seconds)

            callable_target = target

            async def _run_callable() -> R:
                client = await self.acquire_client()
                maybe = callable_target(client, params)
                if inspect.isawaitable(maybe):
                    return await maybe
                return maybe

            return await asyncio.wait_for(_run_callable(), timeout=self.timeout_seconds)

        cache_store = get_server_cache_store()
        if cache_store is None:
            return await _execute()
        return await cache_store.get_or_execute(
            self,
            contract,
            params,
            _execute,
            ttl=ttl,
            cache_scope=cache_scope,
        )

    async def _invoke_mutation(
        self,
        contract: MutationContract[P, R],
        target: str | Callable[[Any, P], R | Awaitable[R]],
        params: P,
        *,
        invalidates_tags: Sequence[str] = (),
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
        sql_kwargs: Mapping[str, Any] | None = None,
    ) -> R:
        if isinstance(target, str):
            result: R = await asyncio.wait_for(
                self.execute_mutation_sql(
                    target,
                    params_to_dict(params),
                    contract.result_type,
                    row_factory=row_factory,
                    **dict(sql_kwargs or {}),
                ),
                timeout=self.timeout_seconds,
            )
        else:
            callable_target = target

            async def _run_callable() -> R:
                client = await self.acquire_client()
                maybe = callable_target(client, params)
                if inspect.isawaitable(maybe):
                    return await maybe
                return maybe

            result = await asyncio.wait_for(_run_callable(), timeout=self.timeout_seconds)

        cache_store = get_server_cache_store()
        if cache_store is not None:
            tags_to_invalidate = (*contract.invalidates_tags, *invalidates_tags)
            contracts_to_invalidate = tuple(c.name for c in contract.invalidates_contracts)
            if tags_to_invalidate or contracts_to_invalidate:
                cache_store.invalidate(
                    tags=tags_to_invalidate,
                    contracts=contracts_to_invalidate,
                )
        return result

    async def _invoke_stream(
        self,
        contract: StreamingQueryContract[P, Chunk],
        target: str | Callable[[Any, P], AsyncIterator[Chunk]],
        params: P,
        *,
        chunk_size: int | None = None,
        sql_kwargs: Mapping[str, Any] | None = None,
    ) -> AsyncIterator[Chunk]:
        if isinstance(target, str):
            aiter: AsyncIterator[Chunk] = self.stream_query_sql(
                target,
                params_to_dict(params),
                contract.chunk_type,
                chunk_size=chunk_size,
                **dict(sql_kwargs or {}),
            )
        else:

            async def _open_stream() -> AsyncIterator[Chunk]:
                client = await self.acquire_client()
                maybe_iter = target(client, params)
                if inspect.isawaitable(maybe_iter):
                    return await maybe_iter
                return maybe_iter

            aiter = await asyncio.wait_for(_open_stream(), timeout=self.timeout_seconds)

        try:
            while True:
                try:
                    chunk = await asyncio.wait_for(aiter.__anext__(), timeout=self.timeout_seconds)
                except StopAsyncIteration:
                    break
                yield chunk
        finally:
            aclose = getattr(aiter, "aclose", None)
            if callable(aclose):
                close_res = aclose()
                if inspect.isawaitable(close_res):
                    await close_res

    def bind_query(
        self,
        registry: ProcedureRegistry,
        contract: QueryContract[P, R],
        handler_or_sql: str | Callable[[TClient, P], R | Awaitable[R]] | None = None,
        *,
        ttl: float | None = None,
        cache_scope: CacheScope | None = None,
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
        **sql_kwargs: Any,
    ) -> Any:
        """Bind a :class:`~webcompy.data.QueryContract` onto ``registry`` backed by this connection.

        Args:
            registry: Target :class:`~webcompy.rpc.ProcedureRegistry`.
            contract: Query contract declaration.
            handler_or_sql: SQL query string, callable ``(client, params) -> R``,
                or ``None`` to use as a decorator.
            ttl: Optional per-route cache TTL override in seconds.
            cache_scope: Optional per-route cache scope override.
            row_factory: Optional mapper for SQL string results.
            **sql_kwargs: Additional connector-specific SQL execution options.

        Returns:
            ``None`` when bound directly, or a decorator when ``handler_or_sql``
            is omitted.

        Raises:
            TypeError: If ``contract`` is not a :class:`~webcompy.data.QueryContract`.
            ConnectionConfigError: If ``cache_scope`` is invalid or forbidden on
                this connection.

        """
        if not isinstance(contract, QueryContract):
            raise TypeError(f"Expected QueryContract, got {type(contract).__name__}")
        if cache_scope is not None:
            if cache_scope not in _VALID_CACHE_SCOPES:
                raise ConnectionConfigError(
                    f"Invalid cache_scope {cache_scope!r} for connection {self.name!r} ({contract.name})"
                )
            if cache_scope == "global" and self.requires_user_scoped_cache:
                raise ConnectionConfigError(
                    f"Connection {self.name!r} forbids cache_scope='global' because it requires per-user isolation "
                    f"({contract.name})"
                )

        def _register(target: str | Callable[[TClient, P], R | Awaitable[R]]) -> Any:
            async def _rpc_handler(params: P) -> R:
                return await self._invoke_query(
                    contract,
                    target,
                    params,
                    ttl=ttl,
                    cache_scope=cache_scope,
                    row_factory=row_factory,
                    sql_kwargs=sql_kwargs,
                )

            _rpc_handler.__annotations__ = {
                "params": contract.params_type,
                "return": contract.result_type,
            }
            registry.bind(contract.procedure, _rpc_handler)
            return target

        if handler_or_sql is None:
            return _register
        _register(handler_or_sql)
        return None

    def bind_mutation(
        self,
        registry: ProcedureRegistry,
        contract: MutationContract[P, R],
        handler_or_sql: str | Callable[[TClient, P], R | Awaitable[R]] | None = None,
        *,
        invalidates_tags: Sequence[str] = (),
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
        **sql_kwargs: Any,
    ) -> Any:
        """Bind a :class:`~webcompy.data.MutationContract` onto ``registry`` backed by this connection.

        Args:
            registry: Target :class:`~webcompy.rpc.ProcedureRegistry`.
            contract: Mutation contract declaration.
            handler_or_sql: SQL mutation string, callable ``(client, params) -> R``,
                or ``None`` to use as a decorator.
            invalidates_tags: Additional cache tags invalidated upon success.
            row_factory: Optional mapper for SQL string results.
            **sql_kwargs: Additional connector-specific SQL execution options.

        Returns:
            ``None`` when bound directly, or a decorator when ``handler_or_sql``
            is omitted.

        Raises:
            TypeError: If ``contract`` is not a :class:`~webcompy.data.MutationContract`.

        """
        if not isinstance(contract, MutationContract):
            raise TypeError(f"Expected MutationContract, got {type(contract).__name__}")

        def _register(target: str | Callable[[TClient, P], R | Awaitable[R]]) -> Any:
            async def _rpc_handler(params: P) -> R:
                return await self._invoke_mutation(
                    contract,
                    target,
                    params,
                    invalidates_tags=invalidates_tags,
                    row_factory=row_factory,
                    sql_kwargs=sql_kwargs,
                )

            _rpc_handler.__annotations__ = {
                "params": contract.params_type,
                "return": contract.result_type,
            }
            registry.bind(contract.procedure, _rpc_handler)
            return target

        if handler_or_sql is None:
            return _register
        _register(handler_or_sql)
        return None

    def bind_streaming_query(
        self,
        registry: ProcedureRegistry,
        contract: StreamingQueryContract[P, Chunk],
        handler_or_sql: str | Callable[[TClient, P], AsyncIterator[Chunk]] | None = None,
        *,
        chunk_size: int | None = None,
        **sql_kwargs: Any,
    ) -> Any:
        """Bind a :class:`~webcompy.data.StreamingQueryContract` onto ``registry`` backed by this connection.

        Args:
            registry: Target :class:`~webcompy.rpc.ProcedureRegistry`.
            contract: Streaming query contract declaration.
            handler_or_sql: SQL query string, async generator callable
                ``(client, params) -> AsyncIterator[Chunk]``, or ``None`` to use
                as a decorator.
            chunk_size: Optional maximum rows per streamed chunk.
            **sql_kwargs: Additional connector-specific SQL execution options.

        Returns:
            ``None`` when bound directly, or a decorator when ``handler_or_sql``
            is omitted.

        Raises:
            TypeError: If ``contract`` is not a
                :class:`~webcompy.data.StreamingQueryContract`.

        """
        if not isinstance(contract, StreamingQueryContract):
            raise TypeError(f"Expected StreamingQueryContract, got {type(contract).__name__}")

        def _register(target: str | Callable[[TClient, P], AsyncIterator[Chunk]]) -> Any:
            async def _rpc_stream(params: P) -> AsyncIterator[Chunk]:
                async for chunk in self._invoke_stream(
                    contract,
                    target,
                    params,
                    chunk_size=chunk_size,
                    sql_kwargs=sql_kwargs,
                ):
                    yield chunk

            _rpc_stream.__annotations__ = {
                "params": contract.params_type,
                "return": types.GenericAlias(AsyncIterator, (contract.chunk_type,)),
            }
            registry.bind(contract.procedure, _rpc_stream)
            return target

        if handler_or_sql is None:
            return _register
        _register(handler_or_sql)
        return None


def bind_query(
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
    """Declaratively bind a :class:`~webcompy.data.QueryContract` at import time.

    Resolves ``inject_connection(connection)`` on each RPC invocation and
    records a :class:`DeclarativeBinding` on ``registry`` so
    :meth:`DataServerPlugin.on_startup` validates connection existence and
    ``cache_scope`` invariants fail-closed at startup.

    Args:
        registry: Target :class:`~webcompy.rpc.ProcedureRegistry`.
        contract: Query contract declaration.
        handler_or_sql: SQL string, callable ``(client, params) -> R``, or
            ``None`` to use as a decorator.
        connection: Logical connection name resolved via DI. Defaults to
            ``"default"``.
        ttl: Optional per-route cache TTL override in seconds.
        cache_scope: Optional per-route cache scope override.
        row_factory: Optional mapper for SQL string results.
        **sql_kwargs: Additional connector-specific SQL execution options.

    Returns:
        ``None`` when bound directly, or a decorator when ``handler_or_sql`` is
        omitted.

    Raises:
        TypeError: If ``contract`` is not a :class:`~webcompy.data.QueryContract`.
        ConnectionConfigError: If ``cache_scope`` is invalid.

    """
    if not isinstance(contract, QueryContract):
        raise TypeError(f"Expected QueryContract, got {type(contract).__name__}")
    if cache_scope is not None and cache_scope not in _VALID_CACHE_SCOPES:
        raise ConnectionConfigError(f"Invalid cache_scope {cache_scope!r} for contract {contract.name!r}")

    def _register(target: str | Callable[[Any, P], R | Awaitable[R]]) -> Any:
        async def _rpc_handler(params: P) -> R:
            conn = inject_connection(connection)
            return await conn._invoke_query(
                contract,
                target,
                params,
                ttl=ttl,
                cache_scope=cache_scope,
                row_factory=row_factory,
                sql_kwargs=sql_kwargs,
            )

        _rpc_handler.__annotations__ = {
            "params": contract.params_type,
            "return": contract.result_type,
        }
        registry.bind(contract.procedure, _rpc_handler)
        _record_registry_binding(
            registry,
            DeclarativeBinding(
                kind="query",
                contract_name=contract.name,
                connection_name=connection,
                cache_scope=cache_scope,
            ),
        )
        return target

    if handler_or_sql is None:
        return _register
    _register(handler_or_sql)
    return None


def bind_mutation(
    registry: ProcedureRegistry,
    contract: MutationContract[P, R],
    handler_or_sql: str | Callable[[Any, P], R | Awaitable[R]] | None = None,
    *,
    connection: str = "default",
    invalidates_tags: Sequence[str] = (),
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
    **sql_kwargs: Any,
) -> Any:
    """Declaratively bind a :class:`~webcompy.data.MutationContract` at import time.

    Args:
        registry: Target :class:`~webcompy.rpc.ProcedureRegistry`.
        contract: Mutation contract declaration.
        handler_or_sql: SQL string, callable ``(client, params) -> R``, or
            ``None`` to use as a decorator.
        connection: Logical connection name resolved via DI. Defaults to
            ``"default"``.
        invalidates_tags: Additional cache tags invalidated upon success.
        row_factory: Optional mapper for SQL string results.
        **sql_kwargs: Additional connector-specific SQL execution options.

    Returns:
        ``None`` when bound directly, or a decorator when ``handler_or_sql`` is
        omitted.

    Raises:
        TypeError: If ``contract`` is not a :class:`~webcompy.data.MutationContract`.

    """
    if not isinstance(contract, MutationContract):
        raise TypeError(f"Expected MutationContract, got {type(contract).__name__}")

    def _register(target: str | Callable[[Any, P], R | Awaitable[R]]) -> Any:
        async def _rpc_handler(params: P) -> R:
            conn = inject_connection(connection)
            return await conn._invoke_mutation(
                contract,
                target,
                params,
                invalidates_tags=invalidates_tags,
                row_factory=row_factory,
                sql_kwargs=sql_kwargs,
            )

        _rpc_handler.__annotations__ = {
            "params": contract.params_type,
            "return": contract.result_type,
        }
        registry.bind(contract.procedure, _rpc_handler)
        _record_registry_binding(
            registry,
            DeclarativeBinding(
                kind="mutation",
                contract_name=contract.name,
                connection_name=connection,
            ),
        )
        return target

    if handler_or_sql is None:
        return _register
    _register(handler_or_sql)
    return None


def bind_streaming_query(
    registry: ProcedureRegistry,
    contract: StreamingQueryContract[P, Chunk],
    handler_or_sql: str | Callable[[Any, P], AsyncIterator[Chunk]] | None = None,
    *,
    connection: str = "default",
    chunk_size: int | None = None,
    **sql_kwargs: Any,
) -> Any:
    """Declaratively bind a :class:`~webcompy.data.StreamingQueryContract` at import time.

    Args:
        registry: Target :class:`~webcompy.rpc.ProcedureRegistry`.
        contract: Streaming query contract declaration.
        handler_or_sql: SQL string, async generator callable, or ``None`` to use
            as a decorator.
        connection: Logical connection name resolved via DI. Defaults to
            ``"default"``.
        chunk_size: Optional maximum rows per streamed chunk.
        **sql_kwargs: Additional connector-specific SQL execution options.

    Returns:
        ``None`` when bound directly, or a decorator when ``handler_or_sql`` is
        omitted.

    Raises:
        TypeError: If ``contract`` is not a
            :class:`~webcompy.data.StreamingQueryContract`.

    """
    if not isinstance(contract, StreamingQueryContract):
        raise TypeError(f"Expected StreamingQueryContract, got {type(contract).__name__}")

    def _register(target: str | Callable[[Any, P], AsyncIterator[Chunk]]) -> Any:
        async def _rpc_stream(params: P) -> AsyncIterator[Chunk]:
            conn = inject_connection(connection)
            async for chunk in conn._invoke_stream(
                contract,
                target,
                params,
                chunk_size=chunk_size,
                sql_kwargs=sql_kwargs,
            ):
                yield chunk

        _rpc_stream.__annotations__ = {
            "params": contract.params_type,
            "return": types.GenericAlias(AsyncIterator, (contract.chunk_type,)),
        }
        registry.bind(contract.procedure, _rpc_stream)
        _record_registry_binding(
            registry,
            DeclarativeBinding(
                kind="stream",
                contract_name=contract.name,
                connection_name=connection,
            ),
        )
        return target

    if handler_or_sql is None:
        return _register
    _register(handler_or_sql)
    return None


__all__ = [
    "DATA_CONNECTIONS_KEY",
    "SERVER_CACHE_STORE_KEY",
    "BaseConnection",
    "DeclarativeBinding",
    "bind_mutation",
    "bind_query",
    "bind_streaming_query",
    "coerce_rows_to_result_type",
    "get_registry_bindings",
    "get_server_cache_store",
    "inject_connection",
    "params_to_dict",
]
