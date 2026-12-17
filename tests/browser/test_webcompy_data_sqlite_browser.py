"""Dual-mode PyScript browser tests for webcompy_data, SqliteWorkerConnection, and TableSyncSpec.

Top-level imports remain strictly CPython-importable and avoid browser/fake-only
modules so the same module executes inside both ``pyodide`` and
``micropython-worker`` runtimes.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from webcompy.di import inject
from webcompy.files import download_bytes
from webcompy.ports._keys import INDEXED_DB_PORT_KEY
from webcompy.worker import WebWorker, WorkerPoolExecutor
from webcompy_data import (
    ArrowTableBytes,
    MutationContract,
    QueryContract,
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


def _double_value(n: int) -> int:
    return n * 2


def _make_sqlite_worker_script(storage_key: str) -> str:
    return f"""
import os
import sys
from dataclasses import dataclass
from typing import Any

for _candidate in ("/home/pyodide/_wc_src", "./_wc_fw", "_wc_fw"):
    if os.path.isdir(_candidate) and _candidate not in sys.path:
        sys.path.insert(0, _candidate)

from webcompy.worker import WebWorker, run_worker
from webcompy_data import MutationContract, QueryContract, SqliteWorkerConnection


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

_SCHEMA = '''
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY,
    label TEXT NOT NULL
);
'''

worker = WebWorker("browser-sqlite-worker")
conn = SqliteWorkerConnection(worker, storage_key={storage_key!r}, schema_sql=_SCHEMA, durability="debounced")


@conn.bind_mutation(_ADD_ROW)
def _add(db: Any, params: _AddRowParams) -> _SyncAck:
    db.execute("INSERT INTO notes (id, label) VALUES (?, ?)", (params.id, params.label))
    return _SyncAck(applied=1)


@conn.bind_query(_LIST_ROWS)
def _list(db: Any, _params: _EmptyParams) -> _RowList:
    rows = db.execute("SELECT id, label FROM notes ORDER BY id").fetchall()
    return _RowList(items=[_RowItem(int(r[0]), str(r[1])) for r in rows])


conn.bind_table_sync(
    _APPLY_SYNC,
    dataset="notes",
    table="notes",
    columns=("id", "label"),
    mode="upsert",
    primary_key="id",
    result_factory=lambda count, cursor: _SyncAck(applied=count, cursor=cursor),
)

run_worker(worker)
"""


async def test_sqlite_worker_connection_persistence_export_import_and_sync_in_browser() -> None:
    """Verify real WorkerDataSource RPC, SqliteWorkerConnection durability, .db export/import, and TableSyncSpec."""
    import js

    try:
        from pyodide.ffi import to_js

        blob_opts = to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries)
    except ImportError:
        blob_opts = js.Object.fromEntries([["type", "text/python"]])

    from webcompy_data.sqlite_worker import _EXPORT_DB_PROC, _IMPORT_DB_PROC, _ControlEmptyParams, _ImportDbParams
    from webcompy_data.testing import FakeQueryClient

    storage_key = f"browser-sqlite-{uuid.uuid4().hex}.db"
    source = _make_sqlite_worker_script(storage_key)
    blob = js.Blob.new([source], blob_opts)
    blob_url = str(js.URL.createObjectURL(blob))

    db_worker = WebWorker(f"browser-sqlite-{uuid.uuid4().hex[:8]}", script=blob_url)
    local_src = WorkerDataSource(db_worker, name="local", pin=True)

    try:
        provide_data_source(local_src, name="local")

        ack = await local_src.call_mutation(_ADD_ROW, _AddRowParams(1, "hello-browser"))
        assert ack == _SyncAck(applied=1, cursor=None)
        await local_src.flush()

        exported_res = await _EXPORT_DB_PROC(local_src._resolve_client(), _ControlEmptyParams())
        exported = exported_res.data
        assert exported[:16] == b"SQLite format 3\x00"
        download_bytes(exported, "backup.db")

        fake_server = FakeQueryClient(name="server")
        fake_server.on_query(
            _SERVER_DELTA,
            _SyncBatch(rows=[_RowItem(2, "synced")], deleted_ids=[1], cursor="c1"),
        )
        provide_data_source(fake_server, name="server")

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

        rows_res = await local_src.call_query(_LIST_ROWS, _EmptyParams())
        assert rows_res == _RowList(items=[_RowItem(2, "synced")])

        # Import previously exported snapshot back over real WorkerDataSource RPC
        await _IMPORT_DB_PROC(local_src._resolve_client(), _ImportDbParams(data=exported, persist=False))
        restored_res = await local_src.call_query(_LIST_ROWS, _EmptyParams())
        assert restored_res == _RowList(items=[_RowItem(1, "hello-browser")])

        arrow = ArrowTableBytes(data=b"ARROW-BROWSER-OK", row_count=1)
        assert arrow.data == b"ARROW-BROWSER-OK"

        async with WorkerPoolExecutor(max_workers=1) as executor:
            val = await executor.submit(_double_value, 21)
            assert val == 42
    finally:
        await local_src.close()
        js.URL.revokeObjectURL(blob_url)
        idb_cleanup = inject(INDEXED_DB_PORT_KEY, default=None)
        if idb_cleanup is not None and not getattr(idb_cleanup, "noop", False):
            await idb_cleanup.delete(storage_key)


async def test_query_cache_singleflight_and_use_query_in_browser(app, dom_root) -> None:
    """Verify ClientQueryCache singleflight after invalidation and use_query lifecycle inside PyScript."""
    import asyncio
    from typing import Any

    from webcompy import use_computed
    from webcompy.aio import AsyncState
    from webcompy.components import ComponentContext, define_component
    from webcompy.di import DIScope
    from webcompy.elements.types._element import Element
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY
    from webcompy.template import render_template
    from webcompy_data import ClientQueryCache, DataSource, get_query_cache, use_query
    from webcompy_data.testing import FakeQueryClient

    gate = asyncio.Event()
    calls = [0]

    class _BrowserRaceSource(DataSource):
        async def call_query(self, contract: Any, params: Any) -> Any:
            calls[0] += 1
            num = calls[0]
            if num == 1:
                await gate.wait()
            return _RowItem(id=num, label=f"v{num}")

        async def call_mutation(self, contract: Any, params: Any) -> Any:
            return None

        def stream_query(self, contract: Any, params: Any) -> Any:
            raise NotImplementedError

    q_contract = QueryContract("browser_cache.item", _EmptyParams, _RowItem, stale_time=60.0, tags=("browser_q",))
    cache = ClientQueryCache()
    with DIScope():
        provide_data_source(_BrowserRaceSource(name="default"))
        t1 = asyncio.create_task(cache.fetch_query(q_contract, _EmptyParams()))
        await asyncio.sleep(0)
        cache.invalidate(tags=("browser_q",))
        t2 = asyncio.create_task(cache.fetch_query(q_contract, _EmptyParams(), force=True))
        t3 = asyncio.create_task(cache.fetch_query(q_contract, _EmptyParams(), force=True))
        await asyncio.sleep(0)
        gate.set()
        r1, r2, r3 = await asyncio.gather(t1, t2, t3)
        assert calls[0] == 2
        assert r1 == _RowItem(id=1, label="v1")
        assert r2 == _RowItem(id=2, label="v2")
        assert r3 == r2

    class _BrowserRootHost(Element):
        def _get_belonging_component(self) -> str:
            return ""

        def _get_belonging_components(self) -> tuple[()]:
            return ()

    fake = FakeQueryClient(name="default")
    seq = [0]

    def _next_item(_params: _EmptyParams) -> _RowItem:
        seq[0] += 1
        return _RowItem(id=seq[0], label=f"item-{seq[0]}")

    fake.on_query(q_contract, _next_item)
    holder: dict[str, Any] = {}

    @define_component()
    def QueryView(context: ComponentContext[None]):
        provide_data_source(fake, name="default")
        q = use_query(q_contract, _EmptyParams())
        label = use_computed(lambda: q.data.value.label if q.data.value else "loading")
        holder["q"] = q
        holder["cache"] = get_query_cache()
        return render_template("<div class='q-box'>{{ label }}</div>", {"label": label})

    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
    dom_port = inject(DOM_PORT_KEY)
    host = _BrowserRootHost("div")
    host._node_cache = dom_port.query_selector("[data-webcompy-test-root]")
    host._mounted = True

    comp = QueryView(None)
    comp._parent = host
    comp._node_idx = 0
    await comp._render()
    await scheduler.await_pending()

    assert holder["q"].state.value == AsyncState.SUCCESS
    assert holder["q"].data.value == _RowItem(id=1, label="item-1")
    assert "item-1" in str(dom_root.textContent)

    holder["cache"].set_query_data(q_contract, _EmptyParams(), _RowItem(id=99, label="optimistic"))
    await scheduler.await_pending()
    assert holder["q"].data.value == _RowItem(id=99, label="optimistic")
    assert "optimistic" in str(dom_root.textContent)
    assert seq[0] == 1

    holder["cache"].invalidate(tags=("browser_q",))
    await scheduler.await_pending()
    assert holder["q"].data.value == _RowItem(id=2, label="item-2")
    assert "item-2" in str(dom_root.textContent)
    assert seq[0] == 2

    comp._remove_element()
    assert all(len(subs) == 0 for subs in holder["cache"]._subscribers.values())
    assert all(len(subs) == 0 for subs in holder["cache"]._update_subscribers.values())
