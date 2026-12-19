"""Single-Writer SQLite Web Worker connection with 3-layer defense and 2-tier durability."""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import inspect
import os
import re
import tempfile
import warnings
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Literal, TypeVar

from webcompy.aio._aio import _aio_run_task
from webcompy.di import inject
from webcompy.ports._keys import INDEXED_DB_PORT_KEY
from webcompy.rpc import Procedure
from webcompy.worker import WebWorker, leaf_worker_guard
from webcompy_data.contracts import INTERNAL_CONTROL_PREFIX, MutationContract, QueryContract
from webcompy_data.datasource import _ControlAckResult, _ControlEmptyParams
from webcompy_data.sync import (
    _GET_SYNC_CURSOR_PROC,
    SYNC_META_TABLE_SQL,
    SyncMode,
    _GetSyncCursorParams,
    _GetSyncCursorResult,
)

if TYPE_CHECKING:
    import sqlite3

    from webcompy.ports._indexed_db import IndexedDBPort

P = TypeVar("P")
R = TypeVar("R")

DurabilityMode = Literal["immediate", "debounced"]
"""Persistence durability mode for :class:`SqliteWorkerConnection` writes."""

SQLITE_HEADER_MAGIC = b"SQLite format 3\x00"
"""16-byte SQLite 3 database file header magic bytes."""

_READONLY_INTROSPECTION_PRAGMAS = frozenset(
    {
        "foreign_key_list",
        "index_info",
        "index_list",
        "index_xinfo",
        "integrity_check",
        "quick_check",
        "table_info",
        "table_xinfo",
    }
)

_READONLY_SCALAR_PRAGMAS = frozenset(
    {
        "application_id",
        "compile_options",
        "database_list",
        "freelist_count",
        "page_count",
        "page_size",
        "query_only",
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


_DENIED_READONLY_FUNCTIONS = frozenset(
    {
        "fts3_tokenizer",
        "load_extension",
        "readfile",
        "writefile",
    }
)


def _make_readonly_authorizer(sqlite3_mod: Any) -> Callable[[int, str | None, str | None, str | None, str | None], int]:
    allowed_actions = {
        sqlite3_mod.SQLITE_SELECT,
        sqlite3_mod.SQLITE_READ,
    }
    recursive = getattr(sqlite3_mod, "SQLITE_RECURSIVE", None)
    if recursive is not None:
        allowed_actions.add(recursive)
    function_action = sqlite3_mod.SQLITE_FUNCTION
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
        if action_code == function_action:
            if arg2 is not None and arg2.lower() in _DENIED_READONLY_FUNCTIONS:
                return deny
            return ok
        if action_code == pragma_action and arg1 is not None:
            pragma_name = arg1.lower()
            if pragma_name in _READONLY_INTROSPECTION_PRAGMAS:
                return ok
            if pragma_name in _READONLY_SCALAR_PRAGMAS and arg2 is None:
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

    ``sqlite3`` is imported lazily inside the worker. Current PyScript/Pyodide
    releases (such as PyScript ``2026.7.3`` / Pyodide ``314.0.3``) already
    bundle ``sqlite3`` in ``python_stdlib.zip``, so browser workers run with
    zero extra packages. On older unvendored Pyodide runtimes, pass
    ``WebWorker(..., config={"packages": ["sqlite3"]})`` or inherit a runtime
    configuration that already includes ``"sqlite3"``. In-process and CPython
    test transports provide ``sqlite3`` from the standard library.

    See https://webcompy.net/llms.txt for LLM-readable data-layer docs.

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

        async def _handle_get_sync_cursor(params: _GetSyncCursorParams) -> _GetSyncCursorResult:
            cursor = await self.get_sync_cursor(params.dataset)
            return _GetSyncCursorResult(cursor=cursor)

        self._worker.bind(_FLUSH_PROC, _handle_flush)
        self._worker.bind(_EXPORT_DB_PROC, _handle_export)
        self._worker.bind(_IMPORT_DB_PROC, _handle_import)
        self._worker.bind(_RESET_SEED_PROC, _handle_reset_seed)
        self._worker.bind(_GET_SYNC_CURSOR_PROC, _handle_get_sync_cursor)

    async def _ensure_open_locked(self, *, restore_persisted: bool = True) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn

        import sqlite3

        self._sqlite3 = sqlite3
        conn = sqlite3.connect(":memory:", isolation_level=None)
        try:
            if restore_persisted:
                if self._snapshot_gen > self._persisted_gen and self._latest_snapshot is not None:
                    _restore_snapshot_sync(conn, self._latest_snapshot, sqlite3)
                else:
                    port = self._get_idb_port()
                    if port is not None:
                        saved = await port.get(self._storage_key)
                        if saved:
                            _restore_snapshot_sync(conn, bytes(saved), sqlite3)
                if self._schema_sql.strip():
                    conn.executescript(self._schema_sql)
            self._latest_snapshot = _capture_snapshot_sync(conn, sqlite3)
        except BaseException:
            conn.close()
            raise
        self._conn = conn
        self._closed = False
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
            except Exception as err:
                if not self._closed:
                    warnings.warn(
                        f"webcompy_data: debounced SQLite persist failed for storage key {self._storage_key!r}: {err}",
                        RuntimeWarning,
                        stacklevel=2,
                    )

        self._debounce_task = _aio_run_task(_delayed())

    async def _cancel_pending_debounce(self) -> None:
        task = self._debounce_task
        if task is None or task.done():
            return
        self._debounce_task = None
        task.cancel()
        if inspect.isawaitable(task):
            with contextlib.suppress(asyncio.CancelledError):
                await task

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
        :func:`~webcompy.worker.leaf_worker_guard`. Handlers MUST NOT issue
        re-entrant RPC calls back into this same SQLite worker because
        ``_conn_lock`` is non-reentrant.

        When ``handler_or_sql`` is a SQL string, parameters are bound by name
        from ``params`` fields, so the SQL MUST use named ``:name``
        placeholders matching the params dataclass fields; positional ``?``
        placeholders are not supported in the SQL-string form (callable
        handlers may use ``?`` freely).

        Args:
            contract: Query contract declaration to bind.
            handler_or_sql: SQL query string (named ``:name`` placeholders
                only), callable ``(conn, params) -> R``, or ``None`` to use
                as a decorator.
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
        according to ``durability`` (or the connection default). Handlers MUST
        NOT issue re-entrant RPC calls back into this same SQLite worker
        because ``_conn_lock`` is non-reentrant.

        When ``handler_or_sql`` is a SQL string, parameters are bound by name
        from ``params`` fields, so the SQL MUST use named ``:name``
        placeholders matching the params dataclass fields; positional ``?``
        placeholders are not supported in the SQL-string form (callable
        handlers may use ``?`` freely).

        Args:
            contract: Mutation contract declaration to bind.
            handler_or_sql: SQL statement string (named ``:name``
                placeholders only), callable ``(conn, params) -> R``, or
                ``None`` to use as a decorator.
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
        await self._cancel_pending_debounce()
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

    def _probe_sqlite_image(self, raw: bytes, sqlite3_mod: Any) -> None:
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

    async def import_bytes(self, data: bytes | bytearray | memoryview, *, persist: bool = True) -> None:
        """Validate and import a ``.db`` byte image into the live SQLite connection.

        Validates the 16-byte SQLite 3 header and verifies
        ``PRAGMA quick_check(1) == "ok"`` on a temporary in-memory connection
        before replacing active database state. Any pending debounced persist
        timer is cancelled so an earlier mutation cannot overwrite or bypass
        the imported snapshot. When no connection is open yet, the imported
        bytes are applied to a fresh connection without restoring the
        persisted snapshot first, so a corrupt persisted snapshot cannot
        block recovery. The imported image must already contain the full
        schema: ``schema_sql`` is not executed on this path.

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

        await self._cancel_pending_debounce()
        async with self._get_conn_lock():
            import sqlite3 as sqlite3_mod

            self._probe_sqlite_image(raw, sqlite3_mod)
            conn = await self._ensure_open_locked(restore_persisted=False)
            _restore_snapshot_sync(conn, raw, sqlite3_mod)
            self._latest_snapshot = _capture_snapshot_sync(conn, sqlite3_mod)
            self._snapshot_gen += 1
            target_gen = self._snapshot_gen

        if persist:
            await self._persist_latest_coalesced(target_gen)

    async def reset_seed(self, data: bytes | bytearray | memoryview, *, persist: bool = False) -> None:
        """Fast in-memory database reset from pre-built seed bytes via ``deserialize()``.

        Any pending debounced persist timer is cancelled before applying the
        seed so an earlier mutation is not persisted over the reset state.
        When no connection is open yet, the seed bytes are applied to a fresh
        connection without restoring the persisted snapshot first, so a
        corrupt persisted snapshot cannot block recovery. The seed image is
        probed with ``PRAGMA quick_check(1)`` before any live state is
        touched, and it must already contain the full schema:
        ``schema_sql`` is not executed on this path.

        Args:
            data: Pre-built valid SQLite 3 seed bytes.
            persist: Whether to also persist the reset image to
                ``IndexedDBPort``. Defaults to ``False``.

        Raises:
            ValueError: If ``data`` lacks the 16-byte SQLite 3 header or
                fails ``PRAGMA quick_check(1)``.

        """
        raw = bytes(data)
        try:
            _validate_sqlite_header(raw)
        except ValueError:
            raise

        await self._cancel_pending_debounce()
        async with self._get_conn_lock():
            import sqlite3 as sqlite3_mod

            self._probe_sqlite_image(raw, sqlite3_mod)
            conn = await self._ensure_open_locked(restore_persisted=False)
            _restore_snapshot_sync(conn, raw, sqlite3_mod)
            self._latest_snapshot = _capture_snapshot_sync(conn, sqlite3_mod)
            self._snapshot_gen += 1
            target_gen = self._snapshot_gen

        if persist:
            await self._persist_latest_coalesced(target_gen)

    async def get_sync_cursor(self, dataset: str) -> str | None:
        """Read the persisted watermark cursor for ``dataset`` from ``_webcompy_sync_meta``.

        Args:
            dataset: Logical dataset name.

        Returns:
            The stored cursor string, or ``None`` if the dataset has not synced
            yet.

        """
        async with self._get_conn_lock():
            conn = await self._ensure_open_locked()
            table_exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = '_webcompy_sync_meta'"
            ).fetchone()
            if table_exists is None:
                return None
            row = conn.execute("SELECT cursor FROM _webcompy_sync_meta WHERE dataset = ?", (dataset,)).fetchone()
            return str(row[0]) if row is not None else None

    def bind_table_sync(
        self,
        contract: MutationContract[P, R],
        *,
        dataset: str,
        table: str,
        columns: Sequence[str],
        mode: SyncMode = "replace",
        primary_key: str = "id",
        rows_getter: Callable[[P], Sequence[Any]] | None = None,
        tombstones_getter: Callable[[P], Sequence[Any]] | None = None,
        cursor_getter: Callable[[P], str | None] | None = None,
        result_factory: Callable[[int, str | None], R] | None = None,
        durability: DurabilityMode = "debounced",
    ) -> None:
        """Bind an atomic ``replace`` or watermark ``upsert`` table-sync mutation handler.

        Auto-creates ``_webcompy_sync_meta(dataset, cursor, synced_at)`` and
        executes row updates, tombstone deletions, and cursor advancement inside
        one ``BEGIN IMMEDIATE ... COMMIT`` transaction.

        Args:
            contract: Local :class:`MutationContract` receiving sync batches.
            dataset: Logical dataset identifier stored in
                ``_webcompy_sync_meta``.
            table: Target SQLite table name (must be a valid SQL identifier).
            columns: Ordered column names written for each row.
            mode: ``"replace"`` (default) or ``"upsert"``.
            primary_key: Primary key column name used for ``ON CONFLICT`` and
                tombstone deletes in ``mode="upsert"``. Defaults to ``"id"``.
            rows_getter: Optional callable extracting rows from ``params``.
                Defaults to treating ``list``/``tuple`` ``params`` directly as
                rows, or reading ``params.rows``.
            tombstones_getter: Optional callable extracting deleted primary keys
                from ``params``. Defaults to reading ``params.deleted_ids`` if
                present.
            cursor_getter: Optional callable extracting the watermark cursor
                from ``params``. Defaults to reading ``params.cursor`` or
                ``params.next_cursor``.
            result_factory: Optional callable ``(row_count, cursor) -> R``
                constructing the mutation response.
            durability: Durability mode for each sync batch. Defaults to
                ``"debounced"`` so ``SyncEngine`` persists via ``flush()``.

        Raises:
            TypeError: If ``result_factory`` is omitted when
                ``contract.result_type`` requires positional/keyword arguments.
            ValueError: If ``table``, ``primary_key``, ``columns``, ``dataset``,
                or ``mode`` is invalid.

        """
        ident_re = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
        if not isinstance(dataset, str) or not dataset.strip():
            raise ValueError("dataset must be a non-empty string")
        if not ident_re.match(table):
            raise ValueError(f"Invalid SQLite table identifier: {table!r}")
        if not ident_re.match(primary_key):
            raise ValueError(f"Invalid SQLite primary_key identifier: {primary_key!r}")
        col_list = list(columns)
        if not col_list or any(not ident_re.match(col) for col in col_list):
            raise ValueError("columns must be a non-empty sequence of valid SQLite identifiers")
        if mode not in ("replace", "upsert"):
            raise ValueError(f"Unsupported sync mode {mode!r}; expected 'replace' or 'upsert'")
        if mode == "upsert" and primary_key not in col_list:
            raise ValueError(f"primary_key {primary_key!r} must be included in columns for mode='upsert'")
        if result_factory is None:
            try:
                sig = inspect.signature(contract.result_type)
            except (TypeError, ValueError):
                sig = None
            if sig is not None:
                missing_req = [
                    p.name
                    for p in sig.parameters.values()
                    if p.kind
                    in (
                        inspect.Parameter.POSITIONAL_ONLY,
                        inspect.Parameter.POSITIONAL_OR_KEYWORD,
                        inspect.Parameter.KEYWORD_ONLY,
                    )
                    and p.default is inspect.Parameter.empty
                ]
                if missing_req:
                    raise TypeError(
                        f"bind_table_sync({contract.name!r}) requires result_factory because "
                        f"{contract.result_type.__name__} has required parameters {missing_req}"
                    )

        cols_sql = ", ".join(col_list)
        placeholders_sql = ", ".join("?" for _ in col_list)
        if mode == "upsert":
            update_cols = [c for c in col_list if c != primary_key]
            if update_cols:
                set_clause = ", ".join(f"{c} = excluded.{c}" for c in update_cols)
                insert_sql = (
                    f"INSERT INTO {table} ({cols_sql}) VALUES ({placeholders_sql}) "
                    f"ON CONFLICT({primary_key}) DO UPDATE SET {set_clause}"
                )
            else:
                insert_sql = f"INSERT INTO {table} ({cols_sql}) VALUES ({placeholders_sql}) ON CONFLICT({primary_key}) DO NOTHING"
        else:
            insert_sql = f"INSERT INTO {table} ({cols_sql}) VALUES ({placeholders_sql})"

        def _row_values(row: Any) -> tuple[Any, ...]:
            if isinstance(row, dict):
                return tuple(row[c] for c in col_list)
            if dataclasses.is_dataclass(row) and not isinstance(row, type):
                return tuple(getattr(row, c) for c in col_list)
            raw_row: Any = row
            return tuple(raw_row)

        def _apply(conn: sqlite3.Connection, params: P) -> R:
            rows: Sequence[Any]
            if rows_getter is not None:
                rows = rows_getter(params)
            elif isinstance(params, (list, tuple)):
                rows = params
            elif hasattr(params, "rows"):
                rows = params.rows  # type: ignore[attr-defined]
            else:
                raise TypeError(
                    f"bind_table_sync({contract.name!r}) requires list/tuple params, a 'rows' attribute on "
                    f"{type(params).__name__}, or an explicit rows_getter"
                )
            conn.execute(SYNC_META_TABLE_SQL.strip())
            tombstones = (
                tombstones_getter(params) if tombstones_getter is not None else getattr(params, "deleted_ids", ())
            )
            cursor = (
                cursor_getter(params)
                if cursor_getter is not None
                else getattr(params, "cursor", None) or getattr(params, "next_cursor", None)
            )
            if cursor == "":
                cursor = None

            if mode == "replace":
                conn.execute(f"DELETE FROM {table}")
            if rows:
                conn.executemany(insert_sql, [_row_values(r) for r in rows])
            if mode == "upsert" and tombstones:
                conn.executemany(f"DELETE FROM {table} WHERE {primary_key} = ?", [(pk,) for pk in tombstones])
            if cursor is not None:
                synced_at = datetime.now(UTC).isoformat()
                conn.execute(
                    "INSERT INTO _webcompy_sync_meta (dataset, cursor, synced_at) VALUES (?, ?, ?) "
                    "ON CONFLICT(dataset) DO UPDATE SET cursor = excluded.cursor, synced_at = excluded.synced_at",
                    (dataset, cursor, synced_at),
                )

            if result_factory is not None:
                return result_factory(len(rows), cursor)
            return contract.result_type()  # type: ignore[call-arg]

        self.bind_mutation(contract, _apply, durability=durability)

    def close(self) -> None:
        """Cancel any pending debounce timer and close the SQLite connection.

        When ``durability="debounced"`` is used, callers should await
        ``conn.flush()`` (or ``source.flush()``) before calling ``close()`` to
        persist pending in-memory snapshots to ``IndexedDBPort``.
        """
        if self._snapshot_gen > self._persisted_gen and self._latest_snapshot is not None:
            warnings.warn(
                "SqliteWorkerConnection.close() called with unpersisted debounced writes; "
                "call await conn.flush() before close()",
                RuntimeWarning,
                stacklevel=2,
            )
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
