"""Public-API acceptance tests for webcompy.data contracts, cache, hooks, and local SQLite sync."""

from __future__ import annotations

import asyncio
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from webcompy.aio import AsyncState
from webcompy.components import ComponentContext, define_component
from webcompy.data import (
    INTERNAL_CONTROL_PREFIX,
    SQLITE_HEADER_MAGIC,
    SYNC_META_TABLE_SQL,
    ArrowTableBytes,
    ClientQueryCache,
    DatasetTicket,
    IndexedDBCachePersistence,
    MutationContract,
    ParquetBytes,
    QueryContract,
    ServerDataSource,
    SqliteWorkerConnection,
    StreamingQueryContract,
    SyncEngine,
    TableSyncSpec,
    WorkerDataSource,
    canonical_params_key,
    get_cache_persistence,
    get_query_cache,
    inject_data_source,
    provide_cache_persistence,
    provide_data_source,
    use_mutation,
    use_query,
    use_streaming_query,
    use_table_sync,
)
from webcompy.data.testing import (
    FakeDataSource,
    FakeQueryClient,
    RecordedCall,
    SqliteTestHarness,
    build_seed_bytes,
)
from webcompy.di import DIScope, provide
from webcompy.elements import raw as html
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY, INDEXED_DB_PORT_KEY
from webcompy.rpc import RpcError, RpcStream, RpcStreamState, decode_wcpb, encode_wcpb
from webcompy.signal import use_state
from webcompy.worker import WebWorker
from webcompy_testing import FakeIndexedDBPort, TestRenderer

if TYPE_CHECKING:
    from webcompy_testing import TestRendererResult


@define_component("acc-worker-host")
def _WorkerHost(context: ComponentContext[None]):
    return html.DIV({}, "worker-host")


@contextmanager
def _worker_host(
    conn: SqliteWorkerConnection,
    *,
    idb: FakeIndexedDBPort | None = None,
) -> Generator[TestRendererResult]:
    parent = DIScope()
    if idb is not None:
        parent.provide(INDEXED_DB_PORT_KEY, idb)
    with TestRenderer.render(_WorkerHost, parent_scope=parent) as rendered:
        assert rendered.worker_port is not None
        rendered.worker_port.register(conn.worker)
        yield rendered


@dataclass(frozen=True)
class EmptyParams:
    pass


@dataclass(frozen=True)
class ItemParams:
    item_id: int
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class ItemRecord:
    item_id: int
    name: str
    price: int


@dataclass(frozen=True)
class ItemList:
    items: list[ItemRecord]


@dataclass(frozen=True)
class UpdateItemParams:
    item_id: int
    name: str
    price: int


@dataclass(frozen=True)
class StreamChunk:
    seq: int


@dataclass(frozen=True)
class SyncCursorParams:
    cursor: str | None = None


@dataclass(frozen=True)
class ItemBatch:
    rows: list[ItemRecord]
    deleted_ids: list[int]
    cursor: str


@dataclass(frozen=True)
class SyncAck:
    applied: int = 0
    cursor: str | None = None


@dataclass(frozen=True)
class SqlParams:
    sql: str


ITEM_QUERY = QueryContract("items.get", ItemParams, ItemRecord, stale_time=10.0, gc_time=60.0, tags=("items",))
ITEM_PERSIST_QUERY = QueryContract(
    "items.persisted",
    ItemParams,
    ItemRecord,
    stale_time=5.0,
    gc_time=120.0,
    tags=("items", "persist"),
    persist=True,
)
ITEM_LIST_QUERY = QueryContract("items.list", EmptyParams, ItemList, stale_time=0.0, tags=("items",))
ITEM_UPDATE_MUTATION = MutationContract(
    "items.update",
    UpdateItemParams,
    ItemRecord,
    invalidates_tags=("items",),
    invalidates_contracts=(ITEM_LIST_QUERY,),
)
ITEM_STREAM = StreamingQueryContract("items.stream", ItemParams, StreamChunk, tags=("items",))
SYNC_FETCH = QueryContract("items.delta", SyncCursorParams, ItemBatch)
SYNC_APPLY = MutationContract("items.apply_sync", ItemBatch, SyncAck)
RAW_SQL_PROBE = QueryContract("items.sql_probe", SqlParams, SyncAck)

ITEMS_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    price INTEGER NOT NULL
);
"""


@pytest.mark.spec("TEST-DATA-001")
def test_declarative_contracts_metadata_and_validation() -> None:
    assert ITEM_QUERY.name == "items.get"
    assert ITEM_QUERY.params_type is ItemParams
    assert ITEM_QUERY.result_type is ItemRecord
    assert ITEM_QUERY.stale_time == 10.0
    assert ITEM_QUERY.gc_time == 60.0
    assert ITEM_QUERY.tags == ("items",)
    assert ITEM_QUERY.persist is False
    assert ITEM_QUERY.procedure.name == "items.get"

    assert ITEM_PERSIST_QUERY.persist is True
    assert ITEM_UPDATE_MUTATION.invalidates_tags == ("items",)
    assert ITEM_UPDATE_MUTATION.invalidates_contracts == (ITEM_LIST_QUERY,)
    assert ITEM_STREAM.chunk_type is StreamChunk
    assert ITEM_STREAM.tags == ("items",)
    assert INTERNAL_CONTROL_PREFIX.startswith("__")

    with pytest.raises(TypeError, match="non-empty str"):
        QueryContract("", EmptyParams, ItemList)
    with pytest.raises(TypeError, match="non-empty str"):
        MutationContract("", EmptyParams, ItemList)
    with pytest.raises(TypeError, match="non-empty str"):
        StreamingQueryContract("", EmptyParams, StreamChunk)

    for bad_name in (f"{INTERNAL_CONTROL_PREFIX}ping", "_webcompy.internal"):
        with pytest.raises(ValueError, match="reserved prefix"):
            QueryContract(bad_name, EmptyParams, ItemList)
        with pytest.raises(ValueError, match="reserved prefix"):
            MutationContract(bad_name, EmptyParams, ItemList)
        with pytest.raises(ValueError, match="reserved prefix"):
            StreamingQueryContract(bad_name, EmptyParams, StreamChunk)

    with pytest.raises(ValueError):
        QueryContract("items.neg_stale", EmptyParams, ItemList, stale_time=-1.0)
    with pytest.raises(ValueError):
        QueryContract("items.neg_gc", EmptyParams, ItemList, gc_time=-1.0)


@pytest.mark.spec("TEST-DATA-002")
def test_data_source_di_provide_inject_and_named_isolation() -> None:
    default_source = FakeQueryClient(name="default")
    server_source = FakeQueryClient(name="server")
    local_source = FakeQueryClient(name="local")

    with DIScope():
        lazy_default = inject_data_source()
        assert isinstance(lazy_default, ServerDataSource)
        assert inject_data_source() is lazy_default
        with pytest.raises(LookupError):
            inject_data_source("missing")

        provide_data_source(default_source)
        provide_data_source(server_source, name="server")
        provide_data_source(local_source, name="local")

        assert inject_data_source() is default_source
        assert inject_data_source("server") is server_source
        assert inject_data_source("local") is local_source

    http_source = ServerDataSource(name="api", transport="http")
    assert http_source.name == "api"
    worker_source = WorkerDataSource(WebWorker("data-di-probe"), name="local-db", pin=True)
    assert worker_source.name == "local-db"
    assert worker_source.pin is True


@pytest.mark.spec("TEST-DATA-003")
def test_canonical_params_key_determinism() -> None:
    k1 = canonical_params_key({"b": 2, "a": 1})
    k2 = canonical_params_key({"a": 1, "b": 2})
    assert k1 == k2
    assert canonical_params_key(ItemParams(1, ("x", "y"))) == canonical_params_key(ItemParams(1, ("x", "y")))
    assert canonical_params_key(ItemParams(1, ("x",))) != canonical_params_key(ItemParams(2, ("x",)))


@pytest.mark.asyncio
@pytest.mark.spec("TEST-DATA-003")
async def test_client_query_cache_swr_singleflight_and_invalidation() -> None:
    call_count = 0
    gate = asyncio.Event()

    async def _fetch(params: ItemParams) -> ItemRecord:
        nonlocal call_count
        call_count += 1
        await gate.wait()
        return ItemRecord(params.item_id, f"item-{call_count}", 100 * call_count)

    fake = FakeQueryClient()
    fake.on_query(ITEM_QUERY, _fetch)

    with DIScope():
        provide_data_source(fake)
        cache = get_query_cache()
        params = ItemParams(7)
        t1 = asyncio.create_task(cache.fetch_query(ITEM_QUERY, params))
        t2 = asyncio.create_task(cache.fetch_query(ITEM_QUERY, params))
        await asyncio.sleep(0)
        gate.set()
        r1, r2 = await asyncio.gather(t1, t2)
        assert r1 == r2
        assert call_count == 1
        assert cache.get_query_data(ITEM_QUERY, params) == r1

        cached = await cache.fetch_query(ITEM_QUERY, params)
        assert cached == r1
        assert call_count == 1

        notified = 0
        key = cache.make_key(ITEM_QUERY, params)

        def _on_change() -> None:
            nonlocal notified
            notified += 1

        unsub = cache.subscribe(key, _on_change, tags=ITEM_QUERY.tags)
        removed = cache.invalidate(tags=("items",))
        assert removed >= 1
        assert notified >= 1
        unsub()

        refreshed = await cache.fetch_query(ITEM_QUERY, params)
        assert refreshed == ItemRecord(7, "item-2", 200)
        assert call_count == 2

        cache.clear()
        assert cache.get_query_data(ITEM_QUERY, params) is None

    with DIScope():
        other_cache = get_query_cache()
        assert other_cache is not cache
        assert other_cache.get_query_data(ITEM_QUERY, ItemParams(7)) is None


@pytest.mark.asyncio
@pytest.mark.spec("TEST-DATA-004")
async def test_reactive_data_hooks_query_mutation_and_stream() -> None:
    fake = FakeQueryClient()
    fake.on_query(ITEM_QUERY, lambda p: ItemRecord(p.item_id, f"name-{p.item_id}", p.item_id * 10))
    fake.on_mutation(ITEM_UPDATE_MUTATION, lambda p: ItemRecord(p.item_id, p.name, p.price))
    fake.on_stream(ITEM_STREAM, lambda p: [StreamChunk(p.item_id), StreamChunk(p.item_id + 1)])

    holder: dict[str, Any] = {}

    @define_component()
    def DataView(context: ComponentContext[None]):
        provide_data_source(fake)
        item_id = use_state(lambda: 1)
        enabled = use_state(lambda: True)
        q = use_query(ITEM_QUERY, lambda: ItemParams(item_id.value), enabled=enabled)
        m = use_mutation(ITEM_UPDATE_MUTATION)
        s = use_streaming_query(ITEM_STREAM, lambda: ItemParams(item_id.value), enabled=enabled)
        holder.update({"item_id": item_id, "enabled": enabled, "q": q, "m": m, "s": s})
        return html.DIV({}, "view")

    with TestRenderer.render(DataView):
        assert holder["q"].data.value == ItemRecord(1, "name-1", 10)
        assert holder["q"].state.value == AsyncState.SUCCESS
        assert holder["m"].state.value == AsyncState.PENDING

        updated = await holder["m"].mutate(UpdateItemParams(1, "updated", 99))
        assert updated == ItemRecord(1, "updated", 99)
        assert holder["m"].data.value == updated
        holder["m"].reset()
        assert holder["m"].data.value is None
        assert holder["m"].state.value == AsyncState.PENDING

        calls_before_disable = len(fake.calls)
        holder["enabled"].set_value(False)
        holder["item_id"].set_value(2)
        await asyncio.sleep(0)
        assert len([c for c in fake.calls[calls_before_disable:] if c.kind == "query"]) == 0

        holder["s"].close()
        assert holder["s"].state.value == RpcStreamState.CLOSED

        calls_before_reenable = len(fake.calls)
        holder["enabled"].set_value(True)
        holder["item_id"].set_value(3)
        await asyncio.sleep(0)
        assert any(c.kind == "stream" and c.params == ItemParams(3) for c in fake.calls[calls_before_reenable:])
        holder["s"].close()
        assert holder["s"].state.value == RpcStreamState.CLOSED


@pytest.mark.spec("TEST-DATA-005")
def test_columnar_binary_wrappers_wcpb_round_trip() -> None:
    arrow = ArrowTableBytes(b"ARROW1\x00\x01payload", schema_hint="id:int64", row_count=3)
    parquet = ParquetBytes(b"PAR1\x02\x03data", row_count=5, compression="zstd")
    assert arrow.data == b"ARROW1\x00\x01payload"
    assert arrow.schema_hint == "id:int64"
    assert arrow.row_count == 3
    assert parquet.data == b"PAR1\x02\x03data"
    assert parquet.row_count == 5
    assert parquet.compression == "zstd"

    frame = {"jsonrpc": "2.0", "id": 1, "result": {"arrow": arrow.data, "parquet": parquet.data}}
    decoded = decode_wcpb(encode_wcpb(frame))
    assert decoded == frame


@pytest.mark.spec("TEST-DATA-006")
def test_dataset_ticket_preserves_metadata() -> None:
    ticket = DatasetTicket(
        url="https://example.com/data.parquet",
        format="parquet",
        row_count=42,
        byte_size=1024,
        expires_at="2027-01-01T00:00:00Z",
        headers=(("Authorization", "Bearer tok"),),
    )
    assert ticket.url == "https://example.com/data.parquet"
    assert ticket.format == "parquet"
    assert ticket.row_count == 42
    assert ticket.byte_size == 1024
    assert ticket.expires_at == "2027-01-01T00:00:00Z"
    assert ticket.headers == (("Authorization", "Bearer tok"),)


@pytest.mark.asyncio
@pytest.mark.spec("TEST-DATA-008")
async def test_indexeddb_cache_persistence_round_trip_and_clear() -> None:
    idb = FakeIndexedDBPort()
    persistence = IndexedDBCachePersistence(prefix="acc-cache:", max_entries=8)
    cache = ClientQueryCache()
    key = cache.make_key(ITEM_PERSIST_QUERY, ItemParams(9))
    assert persistence.storage_key(key).startswith("acc-cache:")
    assert persistence.prefix == "acc-cache:"
    assert persistence.max_entries == 8

    with DIScope():
        provide(INDEXED_DB_PORT_KEY, idb)
        provide_cache_persistence(persistence)
        assert get_cache_persistence() is persistence
        saved = await persistence.save(
            key,
            ItemRecord(9, "persisted", 500),
            tags=ITEM_PERSIST_QUERY.tags,
            updated_at_ms=123456,
        )
        assert saved is True

    with DIScope():
        provide(INDEXED_DB_PORT_KEY, idb)
        provide_cache_persistence(persistence)
        loaded = await persistence.load(key, ItemRecord)
        assert loaded == (ItemRecord(9, "persisted", 500), 123456)
        await persistence.clear()
        assert await persistence.load(key, ItemRecord) is None


@pytest.mark.asyncio
@pytest.mark.spec("TEST-DATA-010")
async def test_fake_query_client_and_alias_record_calls() -> None:
    assert FakeDataSource is FakeQueryClient
    fake = FakeDataSource(name="mem")
    fake.on_query(ITEM_QUERY, lambda p: ItemRecord(p.item_id, "pen", 120))
    fake.on_mutation(ITEM_UPDATE_MUTATION, ItemRecord(1, "ink", 150))
    fake.on_stream(ITEM_STREAM, [StreamChunk(1), StreamChunk(2)])

    q_res = await fake.call_query(ITEM_QUERY, ItemParams(1))
    m_res = await fake.call_mutation(ITEM_UPDATE_MUTATION, UpdateItemParams(1, "ink", 150))
    stream: RpcStream[StreamChunk] = fake.stream_query(ITEM_STREAM, ItemParams(1))
    chunks = [chunk async for chunk in stream]
    await fake.flush()
    await fake.close()

    assert q_res == ItemRecord(1, "pen", 120)
    assert m_res == ItemRecord(1, "ink", 150)
    assert chunks == [StreamChunk(1), StreamChunk(2)]
    assert fake.flush_count == 1
    assert fake.calls == [
        RecordedCall("query", ITEM_QUERY.name, ItemParams(1)),
        RecordedCall("mutation", ITEM_UPDATE_MUTATION.name, UpdateItemParams(1, "ink", 150)),
        RecordedCall("stream", ITEM_STREAM.name, ItemParams(1)),
    ]

    with pytest.raises(KeyError):
        await fake.call_query(ITEM_LIST_QUERY, EmptyParams())


@pytest.mark.asyncio
@pytest.mark.spec("TEST-DATASYNC-001")
async def test_sqlite_worker_connection_lazy_bind_and_crud() -> None:
    assert SQLITE_HEADER_MAGIC == b"SQLite format 3\x00"
    assert "CREATE TABLE" in SYNC_META_TABLE_SQL

    idb = FakeIndexedDBPort()
    conn = SqliteWorkerConnection(
        WebWorker("acc-sqlite-crud"),
        storage_key="acc-crud.db",
        schema_sql=ITEMS_SCHEMA,
        durability="immediate",
    )
    assert conn.storage_key == "acc-crud.db"
    assert conn.durability == "immediate"

    @conn.bind_mutation(ITEM_UPDATE_MUTATION)
    def _upsert(db: sqlite3.Connection, params: UpdateItemParams) -> ItemRecord:
        db.execute(
            "INSERT OR REPLACE INTO items (id, name, price) VALUES (?, ?, ?)",
            (params.item_id, params.name, params.price),
        )
        return ItemRecord(params.item_id, params.name, params.price)

    @conn.bind_query(ITEM_LIST_QUERY)
    def _list(db: sqlite3.Connection, _params: EmptyParams) -> ItemList:
        rows = db.execute("SELECT id, name, price FROM items ORDER BY id").fetchall()
        return ItemList(items=[ItemRecord(int(r[0]), str(r[1]), int(r[2])) for r in rows])

    local = WorkerDataSource(conn.worker, name="local")
    with _worker_host(conn, idb=idb):
        saved = await local.call_mutation(ITEM_UPDATE_MUTATION, UpdateItemParams(1, "book", 300))
        assert saved == ItemRecord(1, "book", 300)
        listed = await local.call_query(ITEM_LIST_QUERY, EmptyParams())
        assert listed == ItemList(items=[ItemRecord(1, "book", 300)])
        await conn.flush()
        await local.close()
        conn.close()


@pytest.mark.asyncio
@pytest.mark.spec("TEST-DATASYNC-002")
async def test_sqlite_durability_immediate_vs_debounced_flush() -> None:
    idb_imm = FakeIndexedDBPort()
    conn_imm = SqliteWorkerConnection(
        WebWorker("acc-sqlite-imm"),
        storage_key="acc-imm.db",
        schema_sql=ITEMS_SCHEMA,
        durability="immediate",
    )

    @conn_imm.bind_mutation(ITEM_UPDATE_MUTATION)
    def _insert_imm(db: sqlite3.Connection, params: UpdateItemParams) -> ItemRecord:
        db.execute(
            "INSERT OR REPLACE INTO items (id, name, price) VALUES (?, ?, ?)",
            (params.item_id, params.name, params.price),
        )
        return ItemRecord(params.item_id, params.name, params.price)

    local_imm = WorkerDataSource(conn_imm.worker, name="local")
    with _worker_host(conn_imm, idb=idb_imm):
        await local_imm.call_mutation(ITEM_UPDATE_MUTATION, UpdateItemParams(1, "imm", 10))
        keys_imm = await idb_imm.keys()
        assert "acc-imm.db" in keys_imm
        raw_imm = await idb_imm.get("acc-imm.db")
        assert raw_imm is not None and bytes(raw_imm).startswith(SQLITE_HEADER_MAGIC)
        await local_imm.close()
        conn_imm.close()

    idb_deb = FakeIndexedDBPort()
    conn_deb = SqliteWorkerConnection(
        WebWorker("acc-sqlite-deb"),
        storage_key="acc-deb.db",
        schema_sql=ITEMS_SCHEMA,
        durability="debounced",
        debounce_ms=60_000,
    )

    @conn_deb.bind_mutation(ITEM_UPDATE_MUTATION)
    def _insert_deb(db: sqlite3.Connection, params: UpdateItemParams) -> ItemRecord:
        db.execute(
            "INSERT OR REPLACE INTO items (id, name, price) VALUES (?, ?, ?)",
            (params.item_id, params.name, params.price),
        )
        return ItemRecord(params.item_id, params.name, params.price)

    local_deb = WorkerDataSource(conn_deb.worker, name="local")
    with _worker_host(conn_deb, idb=idb_deb):
        await local_deb.call_mutation(ITEM_UPDATE_MUTATION, UpdateItemParams(2, "deb", 20))
        assert "acc-deb.db" not in await idb_deb.keys()
        await local_deb.flush()
        keys_deb = await idb_deb.keys()
        assert "acc-deb.db" in keys_deb
        raw_deb = await idb_deb.get("acc-deb.db")
        assert raw_deb is not None and bytes(raw_deb).startswith(SQLITE_HEADER_MAGIC)
        await local_deb.close()
        conn_deb.close()


@pytest.mark.asyncio
@pytest.mark.spec("TEST-DATASYNC-003")
async def test_table_sync_engine_replace_upsert_tombstones_and_hook() -> None:
    idb = FakeIndexedDBPort()
    conn = SqliteWorkerConnection(
        WebWorker("acc-sqlite-sync"),
        storage_key="acc-sync.db",
        schema_sql=ITEMS_SCHEMA,
        durability="debounced",
        debounce_ms=5000,
    )
    conn.bind_table_sync(
        SYNC_APPLY,
        dataset="items",
        table="items",
        columns=("id", "name", "price"),
        mode="upsert",
        primary_key="id",
        rows_getter=lambda batch: [(r.item_id, r.name, r.price) for r in batch.rows],
        result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
    )

    @conn.bind_query(ITEM_LIST_QUERY)
    def _list(db: sqlite3.Connection, _params: EmptyParams) -> ItemList:
        rows = db.execute("SELECT id, name, price FROM items ORDER BY id").fetchall()
        return ItemList(items=[ItemRecord(int(r[0]), str(r[1]), int(r[2])) for r in rows])

    server = FakeQueryClient(name="server")
    batches = {
        None: ItemBatch(rows=[ItemRecord(1, "A", 10), ItemRecord(2, "B", 20)], deleted_ids=[], cursor="c1"),
        "c1": ItemBatch(rows=[ItemRecord(2, "B2", 25), ItemRecord(3, "C", 30)], deleted_ids=[1], cursor="c2"),
    }
    server.on_query(SYNC_FETCH, lambda p: batches[p.cursor])
    local = WorkerDataSource(conn.worker, name="local")

    spec = TableSyncSpec(
        dataset="items",
        query=SYNC_FETCH,
        apply_worker_mutation=SYNC_APPLY,
        mode="upsert",
        params_factory=lambda cursor: SyncCursorParams(cursor=cursor),
        invalidates_tags=("items",),
    )

    with _worker_host(conn, idb=idb):
        engine = SyncEngine(server_source=server, local_source=local, cache=get_query_cache())
        res1 = await engine.sync(spec)
        assert res1.cursor == "c1"
        assert res1.batches_applied == 1
        assert await conn.get_sync_cursor("items") == "c1"

        res2 = await engine.sync(spec)
        assert res2.cursor == "c2"
        listed = await local.call_query(ITEM_LIST_QUERY, EmptyParams())
        assert listed == ItemList(items=[ItemRecord(2, "B2", 25), ItemRecord(3, "C", 30)])

        holder: dict[str, Any] = {}

        @define_component()
        def SyncView(context: ComponentContext[None]):
            provide(INDEXED_DB_PORT_KEY, idb)
            provide_data_source(server, name="server")
            provide_data_source(local, name="local")
            sync_res = use_table_sync(spec, immediate=False)
            holder["sync"] = sync_res
            return html.DIV({}, "sync")

        with TestRenderer.render(SyncView):
            assert holder["sync"].state.value == AsyncState.PENDING
            assert ASYNC_SCHEDULER_PORT_KEY is not None

        await conn.flush()
        await local.close()
        conn.close()


@pytest.mark.asyncio
@pytest.mark.spec("TEST-DATASYNC-004")
async def test_sqlite_test_harness_seed_reset_and_dump(tmp_path: Path) -> None:
    idb = FakeIndexedDBPort()

    def _seed(db: sqlite3.Connection) -> None:
        db.execute("INSERT INTO items (id, name, price) VALUES (1, 'Seed', 100)")

    seed = build_seed_bytes(ITEMS_SCHEMA, _seed)
    conn = SqliteWorkerConnection(
        WebWorker("acc-sqlite-harness"),
        storage_key="acc-harness.db",
        schema_sql=ITEMS_SCHEMA,
    )

    @conn.bind_mutation(ITEM_UPDATE_MUTATION)
    def _upsert(db: sqlite3.Connection, params: UpdateItemParams) -> ItemRecord:
        db.execute(
            "INSERT OR REPLACE INTO items (id, name, price) VALUES (?, ?, ?)",
            (params.item_id, params.name, params.price),
        )
        return ItemRecord(params.item_id, params.name, params.price)

    @conn.bind_query(ITEM_LIST_QUERY)
    def _list(db: sqlite3.Connection, _params: EmptyParams) -> ItemList:
        rows = db.execute("SELECT id, name, price FROM items ORDER BY id").fetchall()
        return ItemList(items=[ItemRecord(int(r[0]), str(r[1]), int(r[2])) for r in rows])

    local = WorkerDataSource(conn.worker, name="local")
    harness = SqliteTestHarness(conn, seed)
    dump_path = tmp_path / "dump.db"

    with _worker_host(conn, idb=idb):
        await harness.reset(persist=False)
        await local.call_mutation(ITEM_UPDATE_MUTATION, UpdateItemParams(2, "Extra", 200))
        dumped = await harness.dump_to(dump_path)
        assert dumped == dump_path
        assert dump_path.read_bytes().startswith(SQLITE_HEADER_MAGIC)

        await harness.reset(persist=False)
        listed = await local.call_query(ITEM_LIST_QUERY, EmptyParams())
        assert listed == ItemList(items=[ItemRecord(1, "Seed", 100)])
        exported = await harness.export_bytes()
        assert exported.startswith(SQLITE_HEADER_MAGIC)
        await conn.flush()
        await local.close()
        conn.close()


@pytest.mark.asyncio
@pytest.mark.spec("TEST-DATASYNC-006")
async def test_sqlite_read_only_query_authorizer_denies_mutations() -> None:
    idb = FakeIndexedDBPort()
    conn = SqliteWorkerConnection(
        WebWorker("acc-sqlite-ro"),
        storage_key="acc-ro.db",
        schema_sql=ITEMS_SCHEMA,
    )

    @conn.bind_query(RAW_SQL_PROBE)
    def _probe(db: sqlite3.Connection, params: SqlParams) -> SyncAck:
        db.execute(params.sql)
        return SyncAck(applied=1)

    @conn.bind_mutation(ITEM_UPDATE_MUTATION)
    def _insert(db: sqlite3.Connection, params: UpdateItemParams) -> ItemRecord:
        db.execute("INSERT INTO items (id, name, price) VALUES (?, ?, ?)", (params.item_id, params.name, params.price))
        return ItemRecord(params.item_id, params.name, params.price)

    local = WorkerDataSource(conn.worker, name="local")
    with _worker_host(conn, idb=idb):
        for bad_sql in (
            "INSERT INTO items (id, name, price) VALUES (99, 'bad', 0)",
            "UPDATE items SET name = 'bad'",
            "DELETE FROM items",
            "CREATE TABLE evil (id INTEGER)",
            "DROP TABLE items",
            "ATTACH DATABASE ':memory:' AS evil",
        ):
            with pytest.raises((RpcError, sqlite3.DatabaseError)):
                await local.call_query(RAW_SQL_PROBE, SqlParams(bad_sql))

        inserted = await local.call_mutation(ITEM_UPDATE_MUTATION, UpdateItemParams(1, "ok", 10))
        assert inserted == ItemRecord(1, "ok", 10)
        await conn.flush()
        await local.close()
        conn.close()


@pytest.mark.asyncio
@pytest.mark.spec("TEST-DATASYNC-007")
async def test_sqlite_export_import_validation() -> None:
    idb = FakeIndexedDBPort()
    conn = SqliteWorkerConnection(
        WebWorker("acc-sqlite-io"),
        storage_key="acc-io.db",
        schema_sql=ITEMS_SCHEMA,
    )

    @conn.bind_query(ITEM_LIST_QUERY)
    def _list(db: sqlite3.Connection, _params: EmptyParams) -> ItemList:
        rows = db.execute("SELECT id, name, price FROM items ORDER BY id").fetchall()
        return ItemList(items=[ItemRecord(int(r[0]), str(r[1]), int(r[2])) for r in rows])

    def _seed_import(db: sqlite3.Connection) -> None:
        db.execute("INSERT INTO items (id, name, price) VALUES (5, 'Imported', 50)")

    valid_seed = build_seed_bytes(ITEMS_SCHEMA, _seed_import)
    local = WorkerDataSource(conn.worker, name="local")

    with _worker_host(conn, idb=idb):
        await conn.import_bytes(valid_seed, persist=True)
        assert await local.call_query(ITEM_LIST_QUERY, EmptyParams()) == ItemList(items=[ItemRecord(5, "Imported", 50)])
        exported = await conn.export_bytes()
        assert exported.startswith(SQLITE_HEADER_MAGIC)

        for bad_bytes in (b"short", b"not-sqlite".ljust(128, b"x"), SQLITE_HEADER_MAGIC + b"\xff" * 200):
            with pytest.raises((RpcError, ValueError, sqlite3.DatabaseError)):
                await conn.import_bytes(bad_bytes)

        assert await local.call_query(ITEM_LIST_QUERY, EmptyParams()) == ItemList(items=[ItemRecord(5, "Imported", 50)])
        await local.close()
        conn.close()
