"""Host-isolated Layer 1 and Layer 2 testing doubles for ``webcompy-data-server``."""

from __future__ import annotations

import asyncio
import dataclasses
import inspect
import sqlite3
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from webcompy.di import InjectionError, inject
from webcompy.rpc._context import RpcRequestContext
from webcompy.rpc._registry import ProcedureRegistry
from webcompy_data.types import ArrowTableBytes
from webcompy_data_server.cache import PrincipalResolver, ServerCacheBackend
from webcompy_data_server.config import CacheScope, ConnectionScope
from webcompy_data_server.connection import BaseConnection, coerce_rows_to_result_type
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


def _rows_to_arrow_bytes(columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> ArrowTableBytes:
    try:
        import pyarrow as pa
    except ImportError as err:
        raise ImportError(
            'pyarrow is required for ArrowTableBytes output; install via pip install "webcompy-data-server[arrow]"'
        ) from err
    col_data: dict[str, list[Any]] = {col: [] for col in columns}
    for row in rows:
        for col, val in zip(columns, row, strict=False):
            col_data[col].append(val)
    table = pa.table(col_data)
    return ArrowTableBytes.from_pyarrow(table)


class InMemorySQLiteConnection(BaseConnection[sqlite3.Connection]):
    """Async stdlib ``sqlite3`` in-memory :class:`BaseConnection` for Layer 1 and Layer 2 tests.

    Supports named ``:param`` SQL queries, transactional mutations, chunked
    streaming queries, and optional ``ArrowTableBytes`` output when ``pyarrow``
    is installed.

    Args:
        name: Logical connection name. Defaults to ``"default"``.
        schema_sql: Optional SQL DDL/seed script executed on :meth:`open`.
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
        scope: ConnectionScope = "singleton",
        default_ttl: float = 0.0,
        cache_scope: CacheScope = "user",
        timeout_seconds: float = 30.0,
    ) -> None:
        super().__init__(
            name=name,
            scope=scope,
            default_ttl=default_ttl,
            cache_scope=cache_scope,
            timeout_seconds=timeout_seconds,
        )
        self._schema_sql = schema_sql
        self._conn: sqlite3.Connection | None = None
        self._lock = asyncio.Lock()

    def _ensure_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            conn = sqlite3.connect(":memory:", check_same_thread=False)
            if self._schema_sql.strip():
                conn.executescript(self._schema_sql)
                conn.commit()
            self._conn = conn
        return self._conn

    async def open(self) -> None:
        """Open the in-memory SQLite database and apply ``schema_sql``."""
        async with self._lock:
            self._ensure_conn()

    async def close(self) -> None:
        """Close the in-memory SQLite connection."""
        async with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    async def healthcheck(self) -> bool:
        """Verify the in-memory SQLite database responds to ``SELECT 1``.

        Returns:
            ``True`` when ``SELECT 1`` succeeds.

        """
        async with self._lock:
            conn = self._ensure_conn()
            cur = conn.execute("SELECT 1")
            row = cur.fetchone()
            return bool(row and row[0] == 1)

    async def _get_singleton_client(self) -> sqlite3.Connection:
        async with self._lock:
            return self._ensure_conn()

    async def execute_query_sql(
        self,
        sql: str,
        params: Mapping[str, Any],
        result_type: Any,
        *,
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Execute a named ``:param`` SQL query against in-memory SQLite.

        Args:
            sql: Parameterized SQL query string.
            params: Named parameter mapping.
            result_type: Declared contract result type.
            row_factory: Optional custom row converter.
            **kwargs: Unused connector options.

        Returns:
            Query result coerced to ``result_type``.

        """
        async with self._lock:
            conn = self._ensure_conn()
            cur = conn.execute(sql, dict(params))
            columns = [desc[0] for desc in (cur.description or ())]
            rows = cur.fetchall()
        if row_factory is not None:
            return row_factory(columns, rows)
        if result_type is ArrowTableBytes:
            return _rows_to_arrow_bytes(columns, rows)
        return coerce_rows_to_result_type(columns, rows, result_type)

    def _run_mutation_sync(
        self, conn: sqlite3.Connection, sql: str, params: dict[str, Any]
    ) -> tuple[list[str], list[tuple[Any, ...]], int]:
        try:
            cur = conn.execute(sql, params)
            columns = [desc[0] for desc in (cur.description or ())]
            rows = cur.fetchall() if columns else []
            rowcount = cur.rowcount
            conn.commit()
            return columns, rows, rowcount
        except Exception:
            conn.rollback()
            raise

    async def execute_mutation_sql(
        self,
        sql: str,
        params: Mapping[str, Any],
        result_type: Any,
        *,
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Execute a transactional named ``:param`` SQL mutation against in-memory SQLite.

        Args:
            sql: Parameterized SQL statement.
            params: Named parameter mapping.
            result_type: Declared contract result type.
            row_factory: Optional custom row converter.
            **kwargs: Unused connector options.

        Returns:
            Mutation result coerced to ``result_type`` (or ``rowcount`` for ``int``).

        """
        async with self._lock:
            conn = self._ensure_conn()
            columns, rows, rowcount = self._run_mutation_sync(conn, sql, dict(params))
        if row_factory is not None:
            return row_factory(columns, rows)
        if not columns:
            if result_type is int:
                return int(rowcount)
            if result_type is type(None) or result_type is None:
                return None
            if dataclasses.is_dataclass(result_type) and isinstance(result_type, type):
                fields = dataclasses.fields(result_type)
                if len(fields) == 1:
                    ctor: Any = result_type
                    return ctor(rowcount)
            return rowcount
        return coerce_rows_to_result_type(columns, rows, result_type)

    async def stream_query_sql(
        self,
        sql: str,
        params: Mapping[str, Any],
        chunk_type: Any,
        *,
        chunk_size: int | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[Any]:
        """Stream rows from in-memory SQLite in fixed-size chunks.

        Args:
            sql: Parameterized SQL query string.
            params: Named parameter mapping.
            chunk_type: Declared contract chunk type.
            chunk_size: Rows per chunk. Defaults to ``100``.
            **kwargs: Unused connector options.

        Yields:
            Any: Streamed chunks coerced to ``chunk_type``.

        """
        batch_size = max(1, chunk_size or 100)
        async with self._lock:
            conn = self._ensure_conn()
            cur = conn.execute(sql, dict(params))
            columns = [desc[0] for desc in (cur.description or ())]
            all_rows = cur.fetchall()

        for offset in range(0, len(all_rows), batch_size):
            batch = all_rows[offset : offset + batch_size]
            if chunk_type is ArrowTableBytes:
                yield _rows_to_arrow_bytes(columns, batch)
            else:
                yield coerce_rows_to_result_type(columns, batch, chunk_type)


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
