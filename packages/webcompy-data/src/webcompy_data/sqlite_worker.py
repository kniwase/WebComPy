"""Single-Writer SQLite Web Worker connection with 3-layer defense and 2-tier durability."""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import inspect
import os
import tempfile
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal, TypeVar

from webcompy.aio._aio import _aio_run_task
from webcompy.di import inject
from webcompy.ports._keys import INDEXED_DB_PORT_KEY
from webcompy.rpc import Procedure
from webcompy.worker import WebWorker, leaf_worker_guard
from webcompy_data.contracts import INTERNAL_CONTROL_PREFIX, MutationContract, QueryContract
from webcompy_data.datasource import _ControlAckResult, _ControlEmptyParams

if TYPE_CHECKING:
    import sqlite3

    from webcompy.ports._indexed_db import IndexedDBPort

P = TypeVar("P")
R = TypeVar("R")

DurabilityMode = Literal["immediate", "debounced"]
"""Persistence durability mode for :class:`SqliteWorkerConnection` writes."""

SQLITE_HEADER_MAGIC = b"SQLite format 3\x00"
"""16-byte SQLite 3 database file header magic bytes."""

_READONLY_PRAGMAS = frozenset(
    {
        "application_id",
        "compile_options",
        "database_list",
        "foreign_key_list",
        "freelist_count",
        "index_info",
        "index_list",
        "index_xinfo",
        "integrity_check",
        "page_count",
        "page_size",
        "query_only",
        "quick_check",
        "table_info",
        "table_xinfo",
        "user_version",
    }
)


@dataclass(frozen=True)
class _ExportDbResult:
    data: bytes


@dataclass(frozen=True)
class _ImportDbParams:
    data: bytes
    persist: bool = True


_FLUSH_PROC: Procedure[_ControlEmptyParams, _ControlAckResult] = Procedure(
    f"{INTERNAL_CONTROL_PREFIX}flush",
    _ControlEmptyParams,
    _ControlAckResult,
)
_EXPORT_DB_PROC: Procedure[_ControlEmptyParams, _ExportDbResult] = Procedure(
    f"{INTERNAL_CONTROL_PREFIX}export_db",
    _ControlEmptyParams,
    _ExportDbResult,
)
_IMPORT_DB_PROC: Procedure[_ImportDbParams, _ControlAckResult] = Procedure(
    f"{INTERNAL_CONTROL_PREFIX}import_db",
    _ImportDbParams,
    _ControlAckResult,
)
_RESET_SEED_PROC: Procedure[_ImportDbParams, _ControlAckResult] = Procedure(
    f"{INTERNAL_CONTROL_PREFIX}reset_seed",
    _ImportDbParams,
    _ControlAckResult,
)


def _shallow_params_dict(params: Any) -> dict[str, Any]:
    if dataclasses.is_dataclass(params) and not isinstance(params, type):
        return {f.name: getattr(params, f.name) for f in dataclasses.fields(params)}
    if isinstance(params, dict):
        return dict(params)
    raise TypeError(f"Expected dataclass or dict params for SQL binding, got {type(params).__name__}")


def _make_readonly_authorizer(sqlite3_mod: Any) -> Callable[[int, str | None, str | None, str | None, str | None], int]:
    allowed_actions = {
        sqlite3_mod.SQLITE_SELECT,
        sqlite3_mod.SQLITE_READ,
        sqlite3_mod.SQLITE_FUNCTION,
    }
    recursive = getattr(sqlite3_mod, "SQLITE_RECURSIVE", None)
    if recursive is not None:
        allowed_actions.add(recursive)
    pragma_action = sqlite3_mod.SQLITE_PRAGMA
    ok = sqlite3_mod.SQLITE_OK
    deny = sqlite3_mod.SQLITE_DENY

    def _authorizer(
        action_code: int,
        arg1: str | None,
        arg2: str | None,
        _db_name: str | None,
        _trigger_name: str | None,
    ) -> int:
        if action_code in allowed_actions:
            return ok
        if action_code == pragma_action and arg1 is not None:
            pragma_name = arg1.lower()
            if pragma_name in _READONLY_PRAGMAS and arg2 is None:
                return ok
        return deny

    return _authorizer


def _capture_snapshot_sync(conn: sqlite3.Connection, sqlite3_mod: Any) -> bytes:
    if hasattr(conn, "serialize"):
        return bytes(conn.serialize())
    fd, tmp_path = tempfile.mkstemp(prefix="wcp-sqlite-snap-", suffix=".db")
    os.close(fd)
    try:
        disk_conn = sqlite3_mod.connect(tmp_path)
        try:
            conn.backup(disk_conn)
        finally:
            disk_conn.close()
        with open(tmp_path, "rb") as fh:
            return fh.read()
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp_path)


def _restore_snapshot_sync(conn: sqlite3.Connection, data: bytes, sqlite3_mod: Any) -> None:
    if hasattr(conn, "deserialize"):
        conn.deserialize(bytearray(data))
        return
    fd, tmp_path = tempfile.mkstemp(prefix="wcp-sqlite-restore-", suffix=".db")
    os.close(fd)
    try:
        with open(tmp_path, "wb") as fh:
            fh.write(data)
        src_conn = sqlite3_mod.connect(tmp_path)
        try:
            src_conn.backup(conn)
        finally:
            src_conn.close()
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp_path)


def _validate_sqlite_header(data: bytes) -> None:
    if len(data) < 100 or data[:16] != SQLITE_HEADER_MAGIC:
        raise ValueError("Invalid SQLite database file: missing 16-byte 'SQLite format 3\\x00' header")


class SqliteWorkerConnection:
    """Single-Writer SQLite connection isolated inside a :class:`~webcompy.worker.WebWorker`.

    Imports ``sqlite3`` lazily inside the worker, restores persisted bytes from
    ``IndexedDBPort`` before running ``schema_sql``, enforces engine-level
    read-only queries via ``set_authorizer`` + ``PRAGMA query_only = ON``,
    guards against nested ``WorkerPoolExecutor`` calls via
    :func:`~webcompy.worker.leaf_worker_guard`, serializes SQLite execution
    under ``_conn_lock``, captures synchronous ``COMMIT``-turn snapshots before
    releasing the lock, and supports ``"immediate"`` and ``"debounced"``
    persistence with an explicit ``flush()`` barrier.

    Args:
        worker: Target :class:`~webcompy.worker.WebWorker` where handlers and
            internal control procedures are bound.
        storage_key: ``IndexedDBPort`` storage key for snapshot persistence.
        schema_sql: Idempotent SQL DDL executed on startup after restoring any
            persisted snapshot. Defaults to ``""``.
        durability: Default write durability mode, ``"immediate"`` (default) or
            ``"debounced"``.
        debounce_ms: Debounce window in milliseconds when
            ``durability="debounced"``. Defaults to ``250``.

    Attributes:
        worker: Bound :class:`~webcompy.worker.WebWorker`.
        storage_key: ``IndexedDBPort`` key used for snapshot persistence.
        durability: Default durability mode.
        debounce_ms: Configured debounce delay in milliseconds.

    Raises:
        TypeError: If ``worker`` is not a :class:`~webcompy.worker.WebWorker`.
        ValueError: If ``storage_key``, ``durability``, or ``debounce_ms`` is
            invalid.

    """

    def __init__(
        self,
        worker: WebWorker,
        *,
        storage_key: str,
        schema_sql: str = "",
        durability: DurabilityMode = "immediate",
        debounce_ms: int = 250,
    ) -> None:
        if not isinstance(worker, WebWorker):
            raise TypeError(f"SqliteWorkerConnection requires a WebWorker instance, got {type(worker).__name__}")
        if not isinstance(storage_key, str) or not storage_key.strip():
            raise ValueError("storage_key must be a non-empty string")
        if durability not in ("immediate", "debounced"):
            raise ValueError(f"Unsupported durability {durability!r}; expected 'immediate' or 'debounced'")
        if isinstance(debounce_ms, bool) or not isinstance(debounce_ms, int) or debounce_ms < 0:
            raise ValueError(f"debounce_ms must be a non-negative int, got {debounce_ms!r}")

        self._worker = worker
        self._storage_key = storage_key
        self._schema_sql = schema_sql
        self._durability: DurabilityMode = durability
        self._debounce_ms = debounce_ms

        self._sqlite3: Any = None
        self._conn: sqlite3.Connection | None = None
        self._conn_lock: asyncio.Lock | None = None
        self._persist_lock: asyncio.Lock | None = None
        self._latest_snapshot: bytes | None = None
        self._snapshot_gen: int = 0
        self._persisted_gen: int = 0
        self._debounce_task: asyncio.Task[Any] | None = None
        self._closed = False

        self._bind_control_procedures()

    @property
    def worker(self) -> WebWorker:
        """Return the bound :class:`~webcompy.worker.WebWorker`."""
        return self._worker

    @property
    def storage_key(self) -> str:
        """Return the ``IndexedDBPort`` storage key."""
        return self._storage_key

    @property
    def durability(self) -> DurabilityMode:
        """Return the default durability mode."""
        return self._durability

    @property
    def debounce_ms(self) -> int:
        """Return the configured debounce interval in milliseconds."""
        return self._debounce_ms

    def _get_conn_lock(self) -> asyncio.Lock:
        if self._conn_lock is None:
            self._conn_lock = asyncio.Lock()
        return self._conn_lock

    def _get_persist_lock(self) -> asyncio.Lock:
        if self._persist_lock is None:
            self._persist_lock = asyncio.Lock()
        return self._persist_lock

    def _get_idb_port(self) -> IndexedDBPort | None:
        port = inject(INDEXED_DB_PORT_KEY, default=None)
        if port is None or getattr(port, "noop", False):
            return None
        return port

    def _bind_control_procedures(self) -> None:
        async def _handle_flush(_params: _ControlEmptyParams) -> _ControlAckResult:
            await self.flush()
            return _ControlAckResult(ok=True)

        async def _handle_export(_params: _ControlEmptyParams) -> _ExportDbResult:
            data = await self.export_bytes()
            return _ExportDbResult(data=data)

        async def _handle_import(params: _ImportDbParams) -> _ControlAckResult:
            await self.import_bytes(params.data, persist=params.persist)
            return _ControlAckResult(ok=True)

        async def _handle_reset_seed(params: _ImportDbParams) -> _ControlAckResult:
            await self.reset_seed(params.data, persist=params.persist)
            return _ControlAckResult(ok=True)

        self._worker.bind(_FLUSH_PROC, _handle_flush)
        self._worker.bind(_EXPORT_DB_PROC, _handle_export)
        self._worker.bind(_IMPORT_DB_PROC, _handle_import)
        self._worker.bind(_RESET_SEED_PROC, _handle_reset_seed)

    async def _ensure_open_locked(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn

        import sqlite3

        self._sqlite3 = sqlite3
        conn = sqlite3.connect(":memory:", isolation_level=None)
        port = self._get_idb_port()
        if port is not None:
            saved = await port.get(self._storage_key)
            if saved:
                _restore_snapshot_sync(conn, bytes(saved), sqlite3)
        if self._schema_sql.strip():
            conn.executescript(self._schema_sql)
        self._conn = conn
        self._latest_snapshot = _capture_snapshot_sync(conn, sqlite3)
        return conn

    async def _persist_latest_coalesced(self, target_gen: int) -> None:
        port = self._get_idb_port()
        if port is None:
            return
        async with self._get_persist_lock():
            while self._persisted_gen < target_gen:
                snap = self._latest_snapshot
                gen = self._snapshot_gen
                if snap is None:
                    return
                await port.put(self._storage_key, snap)
                self._persisted_gen = gen
                if gen >= target_gen:
                    break

    def _schedule_debounced_persist(self) -> None:
        if self._debounce_task is not None and not self._debounce_task.done():
            self._debounce_task.cancel()

        target_gen = self._snapshot_gen
        delay_s = self._debounce_ms / 1000.0

        async def _delayed() -> None:
            try:
                if delay_s > 0:
                    await asyncio.sleep(delay_s)
                if not self._closed:
                    await self._persist_latest_coalesced(max(target_gen, self._snapshot_gen))
            except asyncio.CancelledError:
                return

        self._debounce_task = _aio_run_task(_delayed())

    def bind_query(
        self,
        contract: QueryContract[P, R],
        handler_or_sql: str | Callable[[sqlite3.Connection, P], R | Awaitable[R]] | None = None,
        *,
        row_factory: Callable[[list[tuple[Any, ...]]], R] | None = None,
    ) -> Any:
        """Bind a read-only :class:`QueryContract` handler or SQL query onto ``worker.rpc``.

        Every invocation executes inside ``_conn_lock`` with
        ``sqlite3.Connection.set_authorizer`` + ``PRAGMA query_only = ON`` and
        :func:`~webcompy.worker.leaf_worker_guard`.

        Args:
            contract: Query contract declaration to bind.
            handler_or_sql: SQL query string, callable ``(conn, params) -> R``,
                or ``None`` to use as a decorator.
            row_factory: Optional mapper transforming ``cursor.fetchall()``
                rows into ``contract.result_type`` when ``handler_or_sql`` is a
                SQL string.

        Returns:
            ``None`` when bound directly, or a decorator when
            ``handler_or_sql`` is omitted.

        Raises:
            TypeError: If ``contract`` is not a :class:`QueryContract`.

        """
        if not isinstance(contract, QueryContract):
            raise TypeError(f"Expected QueryContract, got {type(contract).__name__}")

        def _register(target: str | Callable[[sqlite3.Connection, P], R | Awaitable[R]]) -> Any:
            async def _rpc_handler(params: P) -> R:
                async with self._get_conn_lock():
                    conn = await self._ensure_open_locked()
                    authorizer = _make_readonly_authorizer(self._sqlite3)
                    conn.execute("PRAGMA query_only = ON")
                    conn.set_authorizer(authorizer)
                    try:
                        with leaf_worker_guard("SqliteWorkerConnection"):
                            if isinstance(target, str):
                                cur = conn.execute(target, _shallow_params_dict(params))
                                rows = cur.fetchall()
                                result: Any = row_factory(rows) if row_factory is not None else rows
                            else:
                                maybe = target(conn, params)
                                result = await maybe if inspect.isawaitable(maybe) else maybe
                    finally:
                        conn.set_authorizer(None)
                        conn.execute("PRAGMA query_only = OFF")
                    return result

            _rpc_handler.__annotations__ = {
                "params": contract.params_type,
                "return": contract.result_type,
            }
            self._worker.bind(contract.procedure, _rpc_handler)
            return target

        if handler_or_sql is None:
            return _register
        _register(handler_or_sql)
        return None

    def bind_mutation(
        self,
        contract: MutationContract[P, R],
        handler_or_sql: str | Callable[[sqlite3.Connection, P], R | Awaitable[R]] | None = None,
        *,
        durability: DurabilityMode | None = None,
        row_factory: Callable[[list[tuple[Any, ...]]], R] | None = None,
    ) -> Any:
        """Bind a transactional :class:`MutationContract` handler or SQL statement onto ``worker.rpc``.

        Executes inside ``_conn_lock`` within an explicit ``BEGIN IMMEDIATE``
        transaction (rolling back on any exception), captures a synchronous
        post-``COMMIT`` snapshot before releasing ``_conn_lock``, and persists
        according to ``durability`` (or the connection default).

        Args:
            contract: Mutation contract declaration to bind.
            handler_or_sql: SQL statement string, callable
                ``(conn, params) -> R``, or ``None`` to use as a decorator.
            durability: Optional per-route durability override
                (``"immediate"`` or ``"debounced"``).
            row_factory: Optional mapper transforming ``cursor.fetchall()``
                rows when ``handler_or_sql`` is a SQL string.

        Returns:
            ``None`` when bound directly, or a decorator when
            ``handler_or_sql`` is omitted.

        Raises:
            TypeError: If ``contract`` is not a :class:`MutationContract`.
            ValueError: If ``durability`` is invalid.

        """
        if not isinstance(contract, MutationContract):
            raise TypeError(f"Expected MutationContract, got {type(contract).__name__}")
        if durability is not None and durability not in ("immediate", "debounced"):
            raise ValueError(f"Unsupported durability {durability!r}; expected 'immediate' or 'debounced'")

        def _register(target: str | Callable[[sqlite3.Connection, P], R | Awaitable[R]]) -> Any:
            async def _rpc_handler(params: P) -> R:
                async with self._get_conn_lock():
                    conn = await self._ensure_open_locked()
                    conn.execute("BEGIN IMMEDIATE")
                    try:
                        with leaf_worker_guard("SqliteWorkerConnection"):
                            if isinstance(target, str):
                                cur = conn.execute(target, _shallow_params_dict(params))
                                rows = cur.fetchall()
                                result: Any = row_factory(rows) if row_factory is not None else rows
                            else:
                                maybe = target(conn, params)
                                result = await maybe if inspect.isawaitable(maybe) else maybe
                        if conn.in_transaction:
                            conn.execute("COMMIT")
                    except BaseException:
                        if conn.in_transaction:
                            conn.execute("ROLLBACK")
                        raise
                    self._latest_snapshot = _capture_snapshot_sync(conn, self._sqlite3)
                    self._snapshot_gen += 1
                    target_gen = self._snapshot_gen

                effective = durability if durability is not None else self._durability
                if effective == "immediate":
                    await self._persist_latest_coalesced(target_gen)
                else:
                    self._schedule_debounced_persist()
                return result

            _rpc_handler.__annotations__ = {
                "params": contract.params_type,
                "return": contract.result_type,
            }
            self._worker.bind(contract.procedure, _rpc_handler)
            return target

        if handler_or_sql is None:
            return _register
        _register(handler_or_sql)
        return None

    async def flush(self) -> None:
        """Cancel any pending debounce timer and await full IndexedDB persistence."""
        if self._debounce_task is not None and not self._debounce_task.done():
            self._debounce_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._debounce_task
            self._debounce_task = None
        async with self._get_conn_lock():
            conn = await self._ensure_open_locked()
            if self._latest_snapshot is None:
                self._latest_snapshot = _capture_snapshot_sync(conn, self._sqlite3)
            target_gen = self._snapshot_gen
        await self._persist_latest_coalesced(target_gen)

    async def export_bytes(self) -> bytes:
        """Export the live SQLite database as raw ``.db`` bytes.

        Returns:
            Raw SQLite 3 database bytes suitable for ``download_bytes()`` or
            :meth:`import_bytes`.

        """
        async with self._get_conn_lock():
            conn = await self._ensure_open_locked()
            return _capture_snapshot_sync(conn, self._sqlite3)

    async def import_bytes(self, data: bytes | bytearray | memoryview, *, persist: bool = True) -> None:
        """Validate and import a ``.db`` byte image into the live SQLite connection.

        Validates the 16-byte SQLite 3 header and verifies
        ``PRAGMA quick_check(1) == "ok"`` on a temporary in-memory connection
        before replacing active database state.

        Args:
            data: Raw SQLite 3 database bytes.
            persist: Whether to persist the imported database to
                ``IndexedDBPort`` immediately. Defaults to ``True``.

        Raises:
            ValueError: If ``data`` lacks the SQLite 3 header or fails
                ``PRAGMA quick_check(1)``.

        """
        raw = bytes(data)
        try:
            _validate_sqlite_header(raw)
        except ValueError:
            raise

        async with self._get_conn_lock():
            conn = await self._ensure_open_locked()
            sqlite3_mod = self._sqlite3
            probe_conn = sqlite3_mod.connect(":memory:", isolation_level=None)
            try:
                try:
                    _restore_snapshot_sync(probe_conn, raw, sqlite3_mod)
                    row = probe_conn.execute("PRAGMA quick_check(1)").fetchone()
                except Exception as err:
                    raise ValueError(f"Corrupt SQLite database image: {err}") from err
                if row is None or row[0] != "ok":
                    raise ValueError(f"SQLite quick_check failed: {row!r}")
            finally:
                probe_conn.close()

            _restore_snapshot_sync(conn, raw, sqlite3_mod)
            self._latest_snapshot = _capture_snapshot_sync(conn, sqlite3_mod)
            self._snapshot_gen += 1
            target_gen = self._snapshot_gen

        if persist:
            await self._persist_latest_coalesced(target_gen)

    async def reset_seed(self, data: bytes | bytearray | memoryview, *, persist: bool = False) -> None:
        """Fast in-memory database reset from pre-built seed bytes via ``deserialize()``.

        Args:
            data: Pre-built valid SQLite 3 seed bytes.
            persist: Whether to also persist the reset image to
                ``IndexedDBPort``. Defaults to ``False``.

        Raises:
            ValueError: If ``data`` lacks the 16-byte SQLite 3 header.

        """
        raw = bytes(data)
        try:
            _validate_sqlite_header(raw)
        except ValueError:
            raise

        async with self._get_conn_lock():
            conn = await self._ensure_open_locked()
            _restore_snapshot_sync(conn, raw, self._sqlite3)
            self._latest_snapshot = _capture_snapshot_sync(conn, self._sqlite3)
            self._snapshot_gen += 1
            target_gen = self._snapshot_gen

        if persist:
            await self._persist_latest_coalesced(target_gen)

    def close(self) -> None:
        """Cancel any pending debounce timer and close the SQLite connection."""
        self._closed = True
        if self._debounce_task is not None and not self._debounce_task.done():
            self._debounce_task.cancel()
        self._debounce_task = None
        if self._conn is not None:
            self._conn.close()
            self._conn = None


__all__ = [
    "SQLITE_HEADER_MAGIC",
    "DurabilityMode",
    "SqliteWorkerConnection",
]
