"""Universal PEP 249 (DB-API 2.0) off-loop adapter and stdlib ``SQLiteConnection`` preset."""

from __future__ import annotations

import asyncio
import concurrent.futures
import contextlib
import dataclasses
import inspect
import re
import threading
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from contextlib import AbstractContextManager
from typing import Any, ClassVar, Protocol, cast, runtime_checkable

from webcompy.data.types import ArrowTableBytes
from webcompy.di import InjectionError, inject
from webcompy.rpc._context import RpcRequestContext
from webcompy_server.data.config import CacheScope, ConnectionScope
from webcompy_server.data.connection import BaseConnection, coerce_rows_to_result_type
from webcompy_server.data.secrets import ConnectionConfigError

_PRAGMA_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@runtime_checkable
class DBAPICursorProto(Protocol):
    """Structural PEP 249 (DB-API 2.0) cursor protocol requiring zero third-party imports."""

    @property
    def description(self) -> Sequence[Sequence[Any]] | None:
        """Column metadata sequence for the active result set, or ``None``."""
        ...

    @property
    def rowcount(self) -> int:
        """Number of rows affected or returned by the last operation."""
        ...

    def execute(self, operation: str, parameters: Any = ...) -> Any:
        """Execute a database statement with optional driver-native parameters.

        Args:
            operation: SQL statement string.
            parameters: Optional driver-native parameter sequence or mapping.

        Returns:
            Driver-specific cursor or execution result.

        """
        ...

    def fetchone(self) -> Sequence[Any] | None:
        """Fetch the next row of the query result set, or ``None``."""
        ...

    def fetchall(self) -> Sequence[Sequence[Any]]:
        """Fetch all remaining rows of the query result set."""
        ...

    def fetchmany(self, size: int = ...) -> Sequence[Sequence[Any]]:
        """Fetch the next set of rows of the query result set.

        Args:
            size: Maximum number of rows to fetch.

        Returns:
            Sequence of fetched rows.

        """
        ...

    def close(self) -> Any:
        """Close the cursor immediately."""
        ...


@runtime_checkable
class DBAPIConnectionProto(Protocol):
    """Structural PEP 249 (DB-API 2.0) connection protocol requiring zero third-party imports."""

    def cursor(self) -> DBAPICursorProto:
        """Return a new PEP 249 cursor bound to this connection."""
        ...

    def commit(self) -> Any:
        """Commit any pending transaction to the database."""
        ...

    def rollback(self) -> Any:
        """Roll back any pending transaction."""
        ...

    def close(self) -> Any:
        """Close the database connection."""
        ...


DBAPIFactory = Callable[[], DBAPIConnectionProto] | Callable[[RpcRequestContext], DBAPIConnectionProto]
"""Factory callable creating a PEP 249 connection (optionally receiving :class:`RpcRequestContext`)."""

DBAPIBorrow = Callable[[], AbstractContextManager[DBAPIConnectionProto]]
"""Callable returning a context manager that checks out a PEP 249 connection from an external pool."""


def _import_pyarrow() -> tuple[Any, Any]:
    try:
        import pyarrow as pa
        import pyarrow.ipc as pa_ipc
    except ImportError as err:
        raise ImportError(
            'pyarrow is required for Arrow IPC extraction; install via pip install "webcompy-server[arrow]"'
        ) from err
    return pa, pa_ipc


def _table_or_batch_to_arrow_bytes(obj: Any) -> ArrowTableBytes:
    pa, pa_ipc = _import_pyarrow()
    if isinstance(obj, pa.RecordBatch):
        sink = pa.BufferOutputStream()
        with pa_ipc.new_stream(sink, obj.schema) as writer:
            writer.write_batch(obj)
        return ArrowTableBytes(
            data=sink.getvalue().to_pybytes(),
            schema_hint=str(obj.schema),
            row_count=int(obj.num_rows),
        )
    return ArrowTableBytes.from_pyarrow(obj)


def _rows_to_arrow_bytes(columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> ArrowTableBytes:
    pa, _pa_ipc = _import_pyarrow()
    col_data: dict[str, list[Any]] = {col: [] for col in columns}
    for row in rows:
        for col, val in zip(columns, row, strict=False):
            col_data[col].append(val)
    return ArrowTableBytes.from_pyarrow(pa.table(col_data))


def _factory_accepts_request_context(factory: Callable[..., Any]) -> bool:
    try:
        sig = inspect.signature(factory)
    except (TypeError, ValueError):
        return False
    positional = [
        p
        for p in sig.parameters.values()
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    return len(positional) >= 1


def _execute_cursor(cur: Any, sql: str, params: Mapping[str, Any] | Sequence[Any] | None) -> None:
    if params is None or (isinstance(params, Mapping) and not params):
        cur.execute(sql)
    else:
        cur.execute(sql, params)


def _cursor_columns(cur: Any) -> list[str]:
    desc = getattr(cur, "description", None)
    if not desc:
        return []
    return [str(col[0]) for col in desc]


def _extract_duck_typed_arrow_table(cur: Any) -> ArrowTableBytes | None:
    for method_name in ("fetch_arrow_table", "to_arrow_table", "fetch_arrow_all"):
        fn = getattr(cur, method_name, None)
        if callable(fn):
            _import_pyarrow()
            table = fn()
            return _table_or_batch_to_arrow_bytes(table)
    return None


def _open_duck_typed_arrow_batches(cur: Any, chunk_size: int) -> Any | None:
    fetch_batches = getattr(cur, "fetch_arrow_batches", None)
    if callable(fetch_batches):
        _import_pyarrow()
        batches_obj: Any = fetch_batches()
        return iter(batches_obj)
    fetch_rb = getattr(cur, "fetch_record_batch", None)
    if callable(fetch_rb):
        _import_pyarrow()
        return fetch_rb(chunk_size)
    to_reader = getattr(cur, "to_arrow_reader", None)
    if callable(to_reader):
        _import_pyarrow()
        return to_reader(batch_size=chunk_size)
    return None


def _format_pragma_literal(value: str | int | float | bool) -> str:
    if isinstance(value, bool):
        return "ON" if value else "OFF"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        escaped = value.replace("'", "''")
        return f"'{escaped}'"
    raise ConnectionConfigError(f"Unsupported SQLite pragma value type: {type(value).__name__}")


def _validate_pragmas(pragmas: Mapping[str, Any]) -> dict[str, str | int | float | bool]:
    validated: dict[str, str | int | float | bool] = {}
    for key, val in pragmas.items():
        if not isinstance(key, str) or not _PRAGMA_IDENT_RE.match(key):
            raise ConnectionConfigError(
                f"Invalid SQLite pragma identifier {key!r}; must match ^[A-Za-z_][A-Za-z0-9_]*$"
            )
        if not isinstance(val, (str, int, float, bool)):
            raise ConnectionConfigError(
                f"Invalid SQLite pragma value for {key!r}: expected str, int, float, or bool, got {type(val).__name__}"
            )
        validated[key] = val
    return validated


class DBAPIConnection(BaseConnection[DBAPIConnectionProto]):
    """Universal off-loop PEP 249 (DB-API 2.0) database adapter with zero driver dependencies.

    Executes synchronous PEP 249 drivers (such as ``sqlite3``, ``duckdb``,
    ``psycopg``, ``PyMySQL``, ``snowflake-connector-python``, ``oracledb``, or
    ADBC) inside a dedicated bounded :class:`concurrent.futures.ThreadPoolExecutor`
    so blocking calls never stall the ASGI event loop. SQL strings and
    parameters pass through verbatim without rewriting driver-native
    ``paramstyle``. When a contract declares :class:`~webcompy.data.ArrowTableBytes`
    and the cursor exposes Arrow methods (``fetch_arrow_table``,
    ``fetch_arrow_all``, ``fetch_record_batch``, ``fetch_arrow_batches``),
    extracts Arrow IPC bytes directly via a lazy ``pyarrow`` import.

    See https://webcompy.net/llms.txt for LLM-readable data-server docs.

    Args:
        name: Logical connection name. Defaults to ``"default"``.
        factory: Callable returning a new PEP 249 connection. Under
            ``scope="request"``, may accept one :class:`RpcRequestContext`
            argument. Mutually exclusive with ``borrow``.
        borrow: Callable returning a context manager that checks out a PEP 249
            connection from an external pool (for example,
            ``psycopg_pool.ConnectionPool.connection``). Mutually exclusive with
            ``factory``.
        max_workers: Maximum worker threads in the dedicated executor pool.
            Defaults to ``4``.
        chunk_size: Default batch size for streaming queries. Defaults to
            ``1000``.
        scope: Connection lifecycle scope (``"singleton"`` or ``"request"``).
        default_ttl: Default query cache TTL in seconds. Defaults to ``0.0``.
        cache_scope: Default query cache scope. Defaults to ``"user"``.
        timeout_seconds: Per-call timeout in seconds. Defaults to ``30.0``.
        strict_permissions: Strict POSIX secret-file permission flag.

    Raises:
        ConnectionConfigError: If neither or both of ``factory`` and ``borrow``
            are provided, or if ``max_workers`` / ``chunk_size`` is non-positive.

    """

    connector_type: ClassVar[str] = "dbapi"
    config_schema: ClassVar[Mapping[str, type[Any]]] = {
        "max_workers": int,
        "chunk_size": int,
    }

    def __init__(
        self,
        *,
        name: str = "default",
        factory: DBAPIFactory | None = None,
        borrow: DBAPIBorrow | None = None,
        max_workers: int = 4,
        chunk_size: int = 1000,
        scope: ConnectionScope = "singleton",
        default_ttl: float = 0.0,
        cache_scope: CacheScope = "user",
        timeout_seconds: float = 30.0,
        strict_permissions: bool = False,
    ) -> None:
        if (factory is None) == (borrow is None):
            raise ConnectionConfigError(f"DBAPIConnection {name!r} requires exactly one of 'factory' or 'borrow'")
        if isinstance(max_workers, bool) or max_workers <= 0:
            raise ConnectionConfigError(f"max_workers must be a positive integer, got {max_workers!r}")
        if isinstance(chunk_size, bool) or chunk_size <= 0:
            raise ConnectionConfigError(f"chunk_size must be a positive integer, got {chunk_size!r}")

        self._factory = factory
        self._factory_takes_ctx = _factory_accepts_request_context(factory) if factory is not None else False
        self._borrow = borrow
        self._max_workers = int(max_workers)
        self._chunk_size = int(chunk_size)
        self._singleton_conn: DBAPIConnectionProto | None = None
        self._init_lock = threading.Lock()
        self._conn_lock = threading.Lock()
        self._executor: concurrent.futures.ThreadPoolExecutor | None = None
        self._closed = False

        super().__init__(
            name=name,
            scope=scope,
            default_ttl=default_ttl,
            cache_scope=cache_scope,
            timeout_seconds=timeout_seconds,
            strict_permissions=strict_permissions,
        )

    @property
    def uses_request_exit_stack(self) -> bool:
        """Return ``True`` when ``scope="request"`` or ``borrow`` is configured."""
        return self.scope == "request" or self._borrow is not None

    def _ensure_executor(self) -> concurrent.futures.ThreadPoolExecutor:
        if self._closed:
            raise ConnectionConfigError(f"DBAPIConnection {self.name!r} is closed")
        if self._executor is None:
            self._executor = concurrent.futures.ThreadPoolExecutor(
                max_workers=self._max_workers,
                thread_name_prefix=f"webcompy-dbapi-{self.name}",
            )
        return self._executor

    async def _run_off_loop(self, fn: Callable[[], Any]) -> Any:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._ensure_executor(), fn)

    async def _run_cleanup_off_loop(self, fn: Callable[[], Any]) -> Any:
        if self._executor is not None and not self._closed:
            loop = asyncio.get_running_loop()
            return await loop.run_in_executor(self._executor, fn)
        return await asyncio.to_thread(fn)

    def _invoke_factory_sync(self, req_ctx: RpcRequestContext | None = None) -> DBAPIConnectionProto:
        assert self._factory is not None
        if self._factory_takes_ctx:
            if req_ctx is None:
                raise ConnectionConfigError(
                    f"DBAPIConnection {self.name!r} factory expects an active RpcRequestContext in DI"
                )
            factory_with_ctx: Any = self._factory
            return factory_with_ctx(req_ctx)
        factory_no_args: Any = self._factory
        return factory_no_args()

    def _ensure_singleton_conn_sync(self) -> DBAPIConnectionProto:
        if self._singleton_conn is not None:
            return self._singleton_conn
        with self._init_lock:
            if self._singleton_conn is None:
                self._singleton_conn = self._invoke_factory_sync(None)
            return self._singleton_conn

    @contextlib.contextmanager
    def _checkout_sync(self, leased_conn: DBAPIConnectionProto | None = None) -> Any:
        if leased_conn is not None:
            yield leased_conn
            return
        if self._borrow is not None:
            with self._borrow() as borrowed:
                yield borrowed
            return
        with self._conn_lock:
            yield self._ensure_singleton_conn_sync()

    async def _maybe_acquire_request_conn(self) -> DBAPIConnectionProto | None:
        if self.scope != "request":
            return None
        return await self.acquire_client()

    async def _open_request_client(self) -> DBAPIConnectionProto:
        if self._borrow is not None:
            try:
                stack = inject(contextlib.AsyncExitStack)
            except (LookupError, InjectionError) as err:
                raise ConnectionConfigError(
                    f"Request-scoped DBAPIConnection {self.name!r} requires an active AsyncExitStack in DI"
                ) from err
            cm = self._borrow()
            conn = await self._run_off_loop(cm.__enter__)

            async def _exit_cm() -> None:
                await self._run_cleanup_off_loop(lambda: cm.__exit__(None, None, None))

            stack.push_async_callback(_exit_cm)
            return conn

        req_ctx: RpcRequestContext | None = None
        if self._factory_takes_ctx:
            try:
                ctx_obj = inject(RpcRequestContext)
            except (LookupError, InjectionError) as err:
                raise ConnectionConfigError(
                    f"DBAPIConnection {self.name!r} factory expects an active RpcRequestContext in DI"
                ) from err
            req_ctx = ctx_obj if isinstance(ctx_obj, RpcRequestContext) else None
        return await self._run_off_loop(lambda: self._invoke_factory_sync(req_ctx))

    async def _close_request_client(self, client: DBAPIConnectionProto) -> None:
        if self._borrow is not None:
            return
        await self._run_cleanup_off_loop(client.close)

    async def _get_singleton_client(self) -> DBAPIConnectionProto:
        if self._borrow is not None:
            try:
                stack = inject(contextlib.AsyncExitStack)
            except (LookupError, InjectionError) as err:
                raise ConnectionConfigError(
                    f"DBAPIConnection {self.name!r} with 'borrow' requires an active AsyncExitStack in DI when acquiring a direct client"
                ) from err
            cm = self._borrow()
            conn = await self._run_off_loop(cm.__enter__)

            async def _exit_cm() -> None:
                await self._run_cleanup_off_loop(lambda: cm.__exit__(None, None, None))

            stack.push_async_callback(_exit_cm)
            return conn
        return await self._run_off_loop(self._ensure_singleton_conn_sync)

    async def open(self) -> None:
        """Initialize the thread-pool executor and singleton factory connection."""
        self._closed = False
        self._ensure_executor()
        if self.scope == "singleton" and self._factory is not None:
            await self._run_off_loop(self._ensure_singleton_conn_sync)

    async def close(self) -> None:
        """Drain worker threads before closing any managed singleton connection."""
        self._closed = True
        executor = self._executor
        self._executor = None
        if executor is not None:
            await asyncio.to_thread(executor.shutdown, wait=True, cancel_futures=False)
        conn = self._singleton_conn
        self._singleton_conn = None
        if conn is not None:
            await asyncio.to_thread(conn.close)

    async def healthcheck(self) -> bool:
        """Execute ``SELECT 1`` off-loop to verify database reachability.

        When ``scope="request"`` and no request ``AsyncExitStack`` is active
        (for example, during ``DataServerPlugin`` startup with
        ``verify_on_startup=True``), executes a self-contained ping using
        ``borrow()`` or a temporary zero-argument ``factory()`` connection.

        Returns:
            ``True`` when ``SELECT 1`` succeeds (or when a context-dependent
            request factory cannot be instantiated outside a request).

        """
        leased: DBAPIConnectionProto | None = None
        ephemeral_request_ping = False
        if self.scope == "request":
            try:
                inject(contextlib.AsyncExitStack)
            except (LookupError, InjectionError):
                ephemeral_request_ping = True
            else:
                leased = await self.acquire_client()

        if ephemeral_request_ping:
            if self._factory is not None and self._factory_takes_ctx:
                self._ensure_executor()
                return True

            def _ping_ephemeral() -> bool:
                if self._borrow is not None:
                    with self._borrow() as conn:
                        cur = conn.cursor()
                        try:
                            cur.execute("SELECT 1")
                            row = cur.fetchone()
                            return bool(row and row[0] == 1)
                        finally:
                            cur.close()
                conn = self._invoke_factory_sync(None)
                try:
                    cur = conn.cursor()
                    try:
                        cur.execute("SELECT 1")
                        row = cur.fetchone()
                        return bool(row and row[0] == 1)
                    finally:
                        cur.close()
                finally:
                    conn.close()

            return bool(await self._run_off_loop(_ping_ephemeral))

        def _ping() -> bool:
            with self._checkout_sync(leased) as conn:
                cur = conn.cursor()
                try:
                    cur.execute("SELECT 1")
                    row = cur.fetchone()
                    return bool(row and row[0] == 1)
                finally:
                    cur.close()

        return bool(await self._run_off_loop(_ping))

    async def execute_query_sql(
        self,
        sql: str,
        params: Mapping[str, Any],
        result_type: Any,
        *,
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Execute a read-only SQL query off-loop with transparent SQL/parameter passthrough.

        Args:
            sql: Driver-native SQL query string passed unmodified to ``cursor.execute``.
            params: Parameter mapping passed unmodified to ``cursor.execute``.
            result_type: Declared contract result type.
            row_factory: Optional custom mapper transforming ``(columns, rows)``.
            **kwargs: Unused additional options.

        Returns:
            Query result matching ``result_type`` (including duck-typed
            :class:`~webcompy.data.ArrowTableBytes` when supported by the cursor).

        """
        leased = await self._maybe_acquire_request_conn()
        param_arg = dict(params) if params else None

        def _exec() -> Any:
            with self._checkout_sync(leased) as conn:
                cur = conn.cursor()
                try:
                    _execute_cursor(cur, sql, param_arg)
                    if row_factory is None and result_type is ArrowTableBytes:
                        direct = _extract_duck_typed_arrow_table(cur)
                        if direct is not None:
                            return direct
                        columns = _cursor_columns(cur)
                        rows = cur.fetchall()
                        return _rows_to_arrow_bytes(columns, rows)

                    columns = _cursor_columns(cur)
                    rows = cur.fetchall()
                    if row_factory is not None:
                        return row_factory(columns, rows)
                    return coerce_rows_to_result_type(columns, rows, result_type)
                finally:
                    cur.close()

        return await self._run_off_loop(_exec)

    async def execute_mutation_sql(
        self,
        sql: str,
        params: Mapping[str, Any],
        result_type: Any,
        *,
        row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Execute a SQL mutation off-loop, committing on success and rolling back on error.

        Args:
            sql: Driver-native SQL mutation string passed unmodified to ``cursor.execute``.
            params: Parameter mapping passed unmodified to ``cursor.execute``.
            result_type: Declared contract result type.
            row_factory: Optional custom mapper transforming ``(columns, rows)``.
            **kwargs: Unused additional options.

        Returns:
            Mutation result coerced to ``result_type`` (or ``rowcount`` for ``int``).

        """
        leased = await self._maybe_acquire_request_conn()
        param_arg = dict(params) if params else None

        def _exec() -> Any:
            with self._checkout_sync(leased) as conn:
                cur = conn.cursor()
                try:
                    _execute_cursor(cur, sql, param_arg)
                    columns = _cursor_columns(cur)
                    rows = cur.fetchall() if columns else []
                    raw_rc = getattr(cur, "rowcount", 0)
                    rowcount = int(raw_rc) if isinstance(raw_rc, int) and raw_rc >= 0 else 0
                    conn.commit()
                except BaseException:
                    with contextlib.suppress(Exception):
                        conn.rollback()
                    raise
                finally:
                    cur.close()

            if row_factory is not None:
                return row_factory(columns, rows)
            if not columns:
                if result_type is int:
                    return rowcount
                if result_type is type(None) or result_type is None:
                    return None
                if dataclasses.is_dataclass(result_type) and isinstance(result_type, type):
                    fields = dataclasses.fields(result_type)
                    if len(fields) == 1:
                        ctor: Any = result_type
                        return ctor(rowcount)
                return rowcount
            return coerce_rows_to_result_type(columns, rows, result_type)

        return await self._run_off_loop(_exec)

    async def stream_query_sql(
        self,
        sql: str,
        params: Mapping[str, Any],
        chunk_type: Any,
        *,
        chunk_size: int | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[Any]:
        """Stream PEP 249 query results off-loop via duck-typed Arrow batches or ``fetchmany``.

        Args:
            sql: Driver-native SQL query string passed unmodified to ``cursor.execute``.
            params: Parameter mapping passed unmodified to ``cursor.execute``.
            chunk_type: Declared contract chunk type.
            chunk_size: Maximum rows per yielded chunk. Defaults to the
                connection's ``chunk_size``.
            **kwargs: Unused additional options.

        Yields:
            Any: Streamed :class:`~webcompy.data.ArrowTableBytes` batches or
            chunks coerced to ``chunk_type``.

        """
        size = max(1, chunk_size if chunk_size is not None else self._chunk_size)
        leased = await self._maybe_acquire_request_conn()
        param_arg = dict(params) if params else None

        if self._borrow is None and leased is None:

            def _open_singleton_stream() -> tuple[Any, list[str], Any | None]:
                with self._conn_lock:
                    conn = self._ensure_singleton_conn_sync()
                    cur = conn.cursor()
                    try:
                        _execute_cursor(cur, sql, param_arg)
                        arrow_iter = (
                            _open_duck_typed_arrow_batches(cur, size) if chunk_type is ArrowTableBytes else None
                        )
                        columns = _cursor_columns(cur)
                    except BaseException:
                        with contextlib.suppress(Exception):
                            cur.close()
                        raise
                    return cur, columns, arrow_iter

            cur, columns, arrow_iter = await self._run_off_loop(_open_singleton_stream)
            try:
                if arrow_iter is not None:
                    while True:

                        def _next_singleton_arrow() -> ArrowTableBytes | None:
                            with self._conn_lock:
                                try:
                                    batch = (
                                        arrow_iter.read_next_batch()
                                        if hasattr(arrow_iter, "read_next_batch")
                                        else next(arrow_iter)
                                    )
                                except StopIteration:
                                    return None
                                return _table_or_batch_to_arrow_bytes(batch)

                        chunk = await self._run_off_loop(_next_singleton_arrow)
                        if chunk is None:
                            break
                        yield chunk
                    return

                while True:

                    def _next_singleton_chunk() -> Any:
                        with self._conn_lock:
                            batch_rows = cur.fetchmany(size)
                        if not batch_rows:
                            return None
                        if chunk_type is ArrowTableBytes:
                            return _rows_to_arrow_bytes(columns, batch_rows)
                        return coerce_rows_to_result_type(columns, batch_rows, chunk_type)

                    chunk_val = await self._run_off_loop(_next_singleton_chunk)
                    if chunk_val is None:
                        break
                    yield chunk_val
            finally:

                def _close_singleton_cur() -> None:
                    with self._conn_lock:
                        cur.close()

                await self._run_cleanup_off_loop(_close_singleton_cur)
            return

        stream_lock = threading.Lock()

        def _open_stream() -> tuple[Any, Any, list[str], Any | None, AbstractContextManager[Any]]:
            cm = self._checkout_sync(leased)
            conn = cm.__enter__()
            cur: Any = None
            try:
                cur = conn.cursor()
                _execute_cursor(cur, sql, param_arg)
                arrow_iter = _open_duck_typed_arrow_batches(cur, size) if chunk_type is ArrowTableBytes else None
                columns = _cursor_columns(cur)
            except BaseException:
                if cur is not None:
                    with contextlib.suppress(Exception):
                        cur.close()
                cm.__exit__(None, None, None)
                raise
            return conn, cur, columns, arrow_iter, cm

        _conn, cur, columns, arrow_iter, cm = await self._run_off_loop(_open_stream)
        try:
            if arrow_iter is not None:
                while True:

                    def _next_arrow() -> ArrowTableBytes | None:
                        with stream_lock:
                            try:
                                batch = (
                                    arrow_iter.read_next_batch()
                                    if hasattr(arrow_iter, "read_next_batch")
                                    else next(arrow_iter)
                                )
                            except StopIteration:
                                return None
                            return _table_or_batch_to_arrow_bytes(batch)

                    chunk = await self._run_off_loop(_next_arrow)
                    if chunk is None:
                        break
                    yield chunk
                return

            while True:

                def _next_stream_chunk() -> Any:
                    with stream_lock:
                        batch_rows = cur.fetchmany(size)
                    if not batch_rows:
                        return None
                    if chunk_type is ArrowTableBytes:
                        return _rows_to_arrow_bytes(columns, batch_rows)
                    return coerce_rows_to_result_type(columns, batch_rows, chunk_type)

                chunk_val = await self._run_off_loop(_next_stream_chunk)
                if chunk_val is None:
                    break
                yield chunk_val
        finally:

            def _close_stream() -> None:
                with stream_lock:
                    try:
                        cur.close()
                    finally:
                        cm.__exit__(None, None, None)

            await self._run_cleanup_off_loop(_close_stream)


class SQLiteConnection(DBAPIConnection):
    """Thin stdlib ``sqlite3`` preset of :class:`DBAPIConnection` (``type = "sqlite"``).

    Args:
        name: Logical connection name. Defaults to ``"default"``.
        path: SQLite database file path or ``":memory:"`` (default).
        read_only: When ``True``, opens file-backed SQLite databases in
            read-only URI mode and sets ``PRAGMA query_only = ON``.
        pragmas: Optional mapping of validated SQLite ``PRAGMA`` settings.
        schema_sql: Optional SQL DDL/seed script applied when opening the
            connection.
        max_workers: Maximum worker threads. Defaults to ``1``.
        chunk_size: Default streaming chunk size. Defaults to ``500``.
        scope: Connection lifecycle scope. Defaults to ``"singleton"``.
        default_ttl: Default query cache TTL in seconds. Defaults to ``0.0``.
        cache_scope: Default query cache scope. Defaults to ``"user"``.
        timeout_seconds: Per-call timeout in seconds. Defaults to ``30.0``.
        strict_permissions: Strict POSIX secret-file permission flag.

    Attributes:
        path: Configured SQLite database file path or ``":memory:"``.
        read_only: Whether the database is opened in read-only mode.
        pragmas: Validated mapping of SQLite ``PRAGMA`` settings.

    """

    connector_type: ClassVar[str] = "sqlite"
    config_schema: ClassVar[Mapping[str, type[Any]]] = {
        "path": str,
        "read_only": bool,
        "pragmas": dict,
        "schema_sql": str,
        "max_workers": int,
        "chunk_size": int,
    }

    def __init__(
        self,
        *,
        name: str = "default",
        path: str = ":memory:",
        read_only: bool = False,
        pragmas: Mapping[str, Any] | None = None,
        schema_sql: str = "",
        max_workers: int = 1,
        chunk_size: int = 500,
        scope: ConnectionScope = "singleton",
        default_ttl: float = 0.0,
        cache_scope: CacheScope = "user",
        timeout_seconds: float = 30.0,
        strict_permissions: bool = False,
    ) -> None:
        self.path: str = path
        self.read_only: bool = bool(read_only)
        self.pragmas: dict[str, str | int | float | bool] = _validate_pragmas(pragmas or {})
        self._schema_sql: str = schema_sql

        def _connect_sqlite() -> DBAPIConnectionProto:
            import sqlite3

            if self.read_only and self.path != ":memory:":
                uri = self.path if self.path.startswith("file:") else f"file:{self.path}?mode=ro"
                conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
            else:
                conn = sqlite3.connect(self.path, uri=self.path.startswith("file:"), check_same_thread=False)
            try:
                if self.read_only:
                    conn.execute("PRAGMA query_only = ON")
                for key, val in self.pragmas.items():
                    conn.execute(f"PRAGMA {key} = {_format_pragma_literal(val)}")
                if self._schema_sql.strip():
                    conn.executescript(self._schema_sql)
                    conn.commit()
            except BaseException:
                conn.close()
                raise
            return cast("DBAPIConnectionProto", conn)

        super().__init__(
            name=name,
            factory=_connect_sqlite,
            max_workers=max_workers,
            chunk_size=chunk_size,
            scope=scope,
            default_ttl=default_ttl,
            cache_scope=cache_scope,
            timeout_seconds=timeout_seconds,
            strict_permissions=strict_permissions,
        )


__all__ = [
    "DBAPIBorrow",
    "DBAPIConnection",
    "DBAPIConnectionProto",
    "DBAPICursorProto",
    "DBAPIFactory",
    "SQLiteConnection",
]
