"""Host-isolated Layer 1 and Layer 2 testing doubles for ``webcompy-data-server``."""

from __future__ import annotations

import inspect
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from webcompy.di import InjectionError, inject
from webcompy.rpc._context import RpcRequestContext
from webcompy.rpc._registry import ProcedureRegistry
from webcompy_data_server.cache import PrincipalResolver, ServerCacheBackend
from webcompy_data_server.config import CacheScope, ConnectionScope
from webcompy_data_server.connection import BaseConnection
from webcompy_data_server.dbapi import SQLiteConnection
from webcompy_data_server.plugin import DataServerPlugin
from webcompy_data_server.registry import ConnectorRegistry


@dataclass(frozen=True)
class RecordedCall:
    """Recorded invocation captured by :class:`FakeConnection`.

    Args:
        kind: Operation kind (``"query"``, ``"mutation"``, or ``"stream"``).
        sql: SQL string executed (or ``""`` when invoked via callable handler).
        params: Parameter mapping captured for the call.
        headers: Snapshot of active :class:`~webcompy.rpc.RpcRequestContext`
            headers, if available.

    Attributes:
        kind: Operation kind literal.
        sql: SQL string executed.
        params: Parameter mapping captured for the call.
        headers: Snapshot of active request headers.

    """

    kind: str
    sql: str
    params: dict[str, Any]
    headers: dict[str, str]


def _snapshot_request_headers() -> dict[str, str]:
    try:
        ctx = inject(RpcRequestContext)
    except (LookupError, InjectionError):
        return {}
    return dict(ctx.headers) if isinstance(ctx, RpcRequestContext) else {}


class FakeConnection(BaseConnection["FakeConnection"]):
    """In-memory scriptable :class:`BaseConnection` double for Layer 1 unit tests.

    Records all executed queries, mutations, streams, parameters, and active
    :class:`~webcompy.rpc.RpcRequestContext` headers without requiring any SQL
    engine or external database.

    Args:
        name: Logical connection name. Defaults to ``"default"``.
        scope: Connection lifecycle scope. Defaults to ``"singleton"``.
        default_ttl: Default cache TTL in seconds. Defaults to ``0.0``.
        cache_scope: Default cache scope. Defaults to ``"user"``.
        timeout_seconds: Per-call timeout in seconds. Defaults to ``30.0``.
        query_results: Optional mapping of SQL string to scripted result or
            callable ``(params) -> result``.
        mutation_results: Optional mapping of SQL string to scripted result or
            callable ``(params) -> result``.
        stream_results: Optional mapping of SQL string to scripted iterable of
            chunks or callable ``(params) -> iterable``.
        healthy: Value returned by :meth:`healthcheck`. Defaults to ``True``.

    Attributes:
        calls: List of :class:`RecordedCall` objects recorded by this double.
        opened: Number of times :meth:`open` was awaited.
        closed: Number of times :meth:`close` was awaited.
        request_opens: Number of request-scoped client leases opened.
        request_closes: Number of request-scoped client leases closed.

    """

    connector_type = "fake"

    def __init__(
        self,
        *,
        name: str = "default",
        scope: ConnectionScope = "singleton",
        default_ttl: float = 0.0,
        cache_scope: CacheScope = "user",
        timeout_seconds: float = 30.0,
        query_results: Mapping[str, Any] | None = None,
        mutation_results: Mapping[str, Any] | None = None,
        stream_results: Mapping[str, Any] | None = None,
        healthy: bool = True,
    ) -> None:
        super().__init__(
            name=name,
            scope=scope,
            default_ttl=default_ttl,
            cache_scope=cache_scope,
            timeout_seconds=timeout_seconds,
        )
        self._query_results: dict[str, Any] = dict(query_results or {})
        self._mutation_results: dict[str, Any] = dict(mutation_results or {})
        self._stream_results: dict[str, Any] = dict(stream_results or {})
        self._healthy = healthy
        self.calls: list[RecordedCall] = []
        self.opened: int = 0
        self.closed: int = 0
        self.request_opens: int = 0
        self.request_closes: int = 0

    def when_query(self, sql: str, result: Any) -> None:
        """Script the return value or callable for a SQL query string.

        Args:
            sql: Exact SQL query string to match.
            result: Return value or callable ``(params) -> result``.

        """
        self._query_results[sql] = result

    def when_mutation(self, sql: str, result: Any) -> None:
        """Script the return value or callable for a SQL mutation string.

        Args:
            sql: Exact SQL mutation string to match.
            result: Return value or callable ``(params) -> result``.

        """
        self._mutation_results[sql] = result

    def when_stream(self, sql: str, chunks: Any) -> None:
        """Script streamed chunks or a callable for a streaming SQL string.

        Args:
            sql: Exact SQL query string to match.
            chunks: Sequence/iterable of chunks or callable ``(params) -> iterable``.

        """
        self._stream_results[sql] = chunks

    async def open(self) -> None:
        """Record singleton open call."""
        self.opened += 1

    async def close(self) -> None:
        """Record close call."""
        self.closed += 1

    async def healthcheck(self) -> bool:
        """Return configured health status.

        Returns:
            Boolean healthcheck result.

        """
        return self._healthy

    async def _open_request_client(self) -> FakeConnection:
        self.request_opens += 1
        return self

    async def _close_request_client(self, client: FakeConnection) -> None:
        self.request_closes += 1

    async def execute_query_sql(
        self,
        sql: str,
        params: Mapping[str, Any],
        result_type: Any,
        *,
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Record a query call and return its scripted result.

        Args:
            sql: SQL string executed.
            params: Named parameter mapping.
            result_type: Declared contract result type.
            row_factory: Unused optional mapper.
            **kwargs: Unused connector options.

        Returns:
            Scripted result value.

        Raises:
            KeyError: If no scripted response exists for ``sql``.

        """
        await self.acquire_client()
        param_dict = dict(params)
        self.calls.append(RecordedCall(kind="query", sql=sql, params=param_dict, headers=_snapshot_request_headers()))
        if sql not in self._query_results:
            raise KeyError(f"FakeConnection {self.name!r} has no scripted query result for SQL: {sql!r}")
        scripted = self._query_results[sql]
        if callable(scripted):
            value = scripted(param_dict)
            return await value if inspect.isawaitable(value) else value
        return scripted

    async def execute_mutation_sql(
        self,
        sql: str,
        params: Mapping[str, Any],
        result_type: Any,
        *,
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Record a mutation call and return its scripted result.

        Args:
            sql: SQL string executed.
            params: Named parameter mapping.
            result_type: Declared contract result type.
            row_factory: Unused optional mapper.
            **kwargs: Unused connector options.

        Returns:
            Scripted result value.

        Raises:
            KeyError: If no scripted response exists for ``sql``.

        """
        await self.acquire_client()
        param_dict = dict(params)
        self.calls.append(
            RecordedCall(kind="mutation", sql=sql, params=param_dict, headers=_snapshot_request_headers())
        )
        if sql not in self._mutation_results:
            raise KeyError(f"FakeConnection {self.name!r} has no scripted mutation result for SQL: {sql!r}")
        scripted = self._mutation_results[sql]
        if callable(scripted):
            value = scripted(param_dict)
            return await value if inspect.isawaitable(value) else value
        return scripted

    async def stream_query_sql(
        self,
        sql: str,
        params: Mapping[str, Any],
        chunk_type: Any,
        *,
        chunk_size: int | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[Any]:
        """Record a streaming query call and yield scripted chunks.

        Args:
            sql: SQL string executed.
            params: Named parameter mapping.
            chunk_type: Declared contract chunk type.
            chunk_size: Unused optional chunk size.
            **kwargs: Unused connector options.

        Yields:
            Any: Scripted stream chunks.

        Raises:
            KeyError: If no scripted stream exists for ``sql``.

        """
        await self.acquire_client()
        param_dict = dict(params)
        self.calls.append(RecordedCall(kind="stream", sql=sql, params=param_dict, headers=_snapshot_request_headers()))
        if sql not in self._stream_results:
            raise KeyError(f"FakeConnection {self.name!r} has no scripted stream result for SQL: {sql!r}")
        scripted = self._stream_results[sql]
        items: Any = scripted(param_dict) if callable(scripted) else scripted
        if inspect.isawaitable(items):
            items = await items
        if hasattr(items, "__aiter__"):
            async for chunk in items:
                yield chunk
        else:
            for chunk in items:
                yield chunk


class InMemorySQLiteConnection(SQLiteConnection):
    """In-memory preset of :class:`SQLiteConnection` for Layer 1 and Layer 2 server tests.

    Args:
        name: Logical connection name. Defaults to ``"default"``.
        schema_sql: Optional SQL DDL/seed script executed on :meth:`open`.
        pragmas: Optional validated SQLite pragmas.
        scope: Connection lifecycle scope. Defaults to ``"singleton"``.
        default_ttl: Default query cache TTL in seconds. Defaults to ``0.0``.
        cache_scope: Default cache scope. Defaults to ``"user"``.
        timeout_seconds: Per-call timeout in seconds. Defaults to ``30.0``.

    """

    connector_type = "in_memory_sqlite"

    def __init__(
        self,
        *,
        name: str = "default",
        schema_sql: str = "",
        pragmas: Mapping[str, Any] | None = None,
        scope: ConnectionScope = "singleton",
        default_ttl: float = 0.0,
        cache_scope: CacheScope = "user",
        timeout_seconds: float = 30.0,
    ) -> None:
        super().__init__(
            name=name,
            path=":memory:",
            read_only=False,
            pragmas=pragmas,
            schema_sql=schema_sql,
            scope=scope,
            default_ttl=default_ttl,
            cache_scope=cache_scope,
            timeout_seconds=timeout_seconds,
        )


def create_test_data_plugin(
    *,
    connections: Mapping[str, BaseConnection[Any] | Mapping[str, Any]] | None = None,
    file_path: str | None = None,
    load_env: bool = False,
    environ: Mapping[str, str] | None = None,
    registry: ConnectorRegistry | None = None,
    rpc_registries: Sequence[ProcedureRegistry] = (),
    principal_resolver: PrincipalResolver | None = None,
    cache_backend: ServerCacheBackend | None = None,
    verify_on_startup: bool = False,
) -> DataServerPlugin:
    """Create a host-isolated :class:`DataServerPlugin` for Layer 1 and Layer 2 tests.

    Defaults to ``file_path=None`` and ``load_env=False`` so unit and ASGI
    tests never read developer workstation ``connections.toml`` files or
    ambient ``WEBCOMPY_CONN_*`` environment variables.

    Args:
        connections: Mapping of connection names to test doubles or options.
        file_path: Optional TOML file path override. Defaults to ``None``.
        load_env: Whether to load environment variables. Defaults to ``False``.
        environ: Optional synthetic environment mapping.
        registry: Optional isolated :class:`ConnectorRegistry`.
        rpc_registries: Optional RPC registries to validate on startup.
        principal_resolver: Optional principal resolver callable.
        cache_backend: Optional custom cache backend.
        verify_on_startup: Whether to run startup healthchecks.

    Returns:
        Configured :class:`DataServerPlugin` isolated from host state.

    """
    return DataServerPlugin(
        connections=connections,
        file_path=file_path,
        load_env=load_env,
        environ=environ,
        registry=registry,
        rpc_registries=rpc_registries,
        principal_resolver=principal_resolver,
        cache_backend=cache_backend,
        verify_on_startup=verify_on_startup,
    )


__all__ = [
    "FakeConnection",
    "InMemorySQLiteConnection",
    "RecordedCall",
    "create_test_data_plugin",
]
