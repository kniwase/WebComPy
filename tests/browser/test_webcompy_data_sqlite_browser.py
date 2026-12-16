"""Dual-mode PyScript browser tests for webcompy_data, SqliteWorkerConnection, and TableSyncSpec.

Top-level imports remain strictly CPython-importable and avoid browser/fake-only
modules so the same module executes inside both ``pyodide`` and
``micropython-worker`` runtimes.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from webcompy.di import inject
from webcompy.files import download_bytes
from webcompy.ports._keys import INDEXED_DB_PORT_KEY
from webcompy.worker import WebWorker, WorkerPoolExecutor
from webcompy_data import (
    ArrowTableBytes,
    MutationContract,
    QueryContract,
    SqliteWorkerConnection,
    SyncEngine,
    TableSyncSpec,
    WorkerDataSource,
    provide_data_source,
)


@dataclass(frozen=True)
class _EmptyParams:
    pass


@dataclass(frozen=True)
class _AddRowParams:
    id: int
    label: str


@dataclass(frozen=True)
class _RowItem:
    id: int
    label: str


@dataclass(frozen=True)
class _RowList:
    items: list[_RowItem]


@dataclass(frozen=True)
class _SyncBatch:
    rows: list[_RowItem]
    deleted_ids: list[int]
    cursor: str


@dataclass(frozen=True)
class _SyncAck:
    applied: int = 0
    cursor: str | None = None


_ADD_ROW = MutationContract("browser_sqlite.add_row", _AddRowParams, _SyncAck, invalidates_tags=("rows",))
_LIST_ROWS = QueryContract("browser_sqlite.list_rows", _EmptyParams, _RowList, tags=("rows",))
_APPLY_SYNC = MutationContract("browser_sqlite.apply_sync", _SyncBatch, _SyncAck)
_SERVER_DELTA = QueryContract("browser_sqlite.server_delta", _EmptyParams, _SyncBatch)

_BROWSER_SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY,
    label TEXT NOT NULL
);
"""


def _double_value(n: int) -> int:
    return n * 2


async def test_sqlite_worker_connection_persistence_export_import_and_sync_in_browser() -> None:
    """Verify SqliteWorkerConnection IndexedDB persistence, .db export/import, and TableSyncSpec in Pyodide."""
    storage_key = f"browser-sqlite-{uuid.uuid4().hex}.db"
    worker1 = WebWorker(f"browser-sqlite-w1-{uuid.uuid4().hex[:8]}")
    conn1 = SqliteWorkerConnection(worker1, storage_key=storage_key, schema_sql=_BROWSER_SCHEMA, durability="immediate")

    @conn1.bind_mutation(_ADD_ROW)
    def _add1(db: Any, params: _AddRowParams) -> _SyncAck:
        db.execute("INSERT INTO notes (id, label) VALUES (?, ?)", (params.id, params.label))
        return _SyncAck(applied=1)

    @conn1.bind_query(_LIST_ROWS)
    def _list1(db: Any, _params: _EmptyParams) -> _RowList:
        rows = db.execute("SELECT id, label FROM notes ORDER BY id").fetchall()
        return _RowList(items=[_RowItem(int(r[0]), str(r[1])) for r in rows])

    conn1.bind_table_sync(
        _APPLY_SYNC,
        dataset="notes",
        table="notes",
        columns=("id", "label"),
        mode="upsert",
        primary_key="id",
        result_factory=lambda count, cursor: _SyncAck(applied=count, cursor=cursor),
    )

    try:
        await conn1._ensure_open_locked()
        add_handler = worker1.rpc.get(_ADD_ROW.name)
        assert add_handler is not None
        await add_handler.func(_AddRowParams(1, "hello-browser"))
        await conn1.flush()

        exported = await conn1.export_bytes()
        assert exported[:16] == b"SQLite format 3\x00"
        download_bytes(exported, "backup.db")

        idb = inject(INDEXED_DB_PORT_KEY, default=None)
        if idb is not None and not getattr(idb, "noop", False):
            persisted = await idb.get(storage_key)
            assert persisted is not None
            assert persisted[:16] == b"SQLite format 3\x00"

        conn2 = SqliteWorkerConnection(
            WebWorker(f"browser-sqlite-w2-{uuid.uuid4().hex[:8]}"),
            storage_key=f"browser-sqlite-import-{uuid.uuid4().hex}.db",
            schema_sql=_BROWSER_SCHEMA,
        )
        try:
            await conn2.import_bytes(exported, persist=False)
            imported = await conn2.export_bytes()
            assert imported[:16] == b"SQLite format 3\x00"
        finally:
            conn2.close()

        from webcompy_data.testing import FakeQueryClient

        fake_server = FakeQueryClient(name="server")
        fake_server.on_query(
            _SERVER_DELTA,
            _SyncBatch(rows=[_RowItem(2, "synced")], deleted_ids=[1], cursor="c1"),
        )
        apply_handler = worker1.rpc.get(_APPLY_SYNC.name)
        assert apply_handler is not None

        class _DirectLocalSource(WorkerDataSource):
            async def call_mutation(self, contract: Any, params: Any) -> Any:
                entry = worker1.rpc.get(contract.name)
                assert entry is not None
                return await entry.func(params)

            async def flush(self) -> None:
                await conn1.flush()

        local_src = _DirectLocalSource(worker1, name="local", pin=False)
        provide_data_source(fake_server, name="server")
        provide_data_source(local_src, name="local")
        engine = SyncEngine(server_source=fake_server, local_source=local_src)
        spec = TableSyncSpec(
            dataset="notes",
            query=_SERVER_DELTA,
            apply_worker_mutation=_APPLY_SYNC,
            mode="upsert",
            params_factory=lambda _c: _EmptyParams(),
            invalidates_tags=("rows",),
        )
        res = await engine.sync(spec)
        assert res.cursor == "c1"
        assert await conn1.get_sync_cursor("notes") == "c1"

        list_handler = worker1.rpc.get(_LIST_ROWS.name)
        assert list_handler is not None
        rows_res = await list_handler.func(_EmptyParams())
        assert rows_res == _RowList(items=[_RowItem(2, "synced")])

        arrow = ArrowTableBytes(data=b"ARROW-BROWSER-OK", row_count=1)
        assert arrow.data == b"ARROW-BROWSER-OK"

        async with WorkerPoolExecutor(max_workers=1) as executor:
            val = await executor.submit(_double_value, 21)
            assert val == 42
    finally:
        conn1.close()
        idb_cleanup = inject(INDEXED_DB_PORT_KEY, default=None)
        if idb_cleanup is not None and not getattr(idb_cleanup, "noop", False):
            await idb_cleanup.delete(storage_key)
