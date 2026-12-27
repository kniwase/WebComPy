from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.data import (
    MutationContract,
    QueryContract,
    SqliteWorkerConnection,
    SyncEngine,
    TableSyncSpec,
    WorkerDataSource,
    provide_data_source,
    use_query,
    use_table_sync,
)
from webcompy.data.testing import FakeQueryClient, SqliteTestHarness, build_seed_bytes
from webcompy.di import DIScope
from webcompy.elements import raw as html
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, INDEXED_DB_PORT_KEY
from webcompy.rpc import RpcError
from webcompy.worker import WebWorker
from webcompy_cli._dependency_resolver import PackageKind, classify_dependencies
from webcompy_testing import FakeIndexedDBPort, TestRenderer


@dataclass(frozen=True)
class CursorParams:
    cursor: str | None = None


@dataclass(frozen=True)
class ProductRow:
    id: int
    name: str
    price: int


@dataclass(frozen=True)
class ProductBatch:
    rows: list[ProductRow]
    deleted_ids: list[int]
    cursor: str


@dataclass(frozen=True)
class ProductBatchWithNextCursor:
    rows: list[ProductRow]
    cursor: str | None = None
    next_cursor: str | None = "c2"


@dataclass(frozen=True)
class SyncAck:
    applied: int = 0
    cursor: str | None = None


@dataclass(frozen=True)
class EmptyParams:
    pass


@dataclass(frozen=True)
class ProductList:
    items: list[ProductRow]


@dataclass(frozen=True)
class AddProductParams:
    id: int
    name: str
    price: int


FETCH_DELTA = QueryContract("products.delta", CursorParams, ProductBatch)
APPLY_SYNC = MutationContract("products.apply_sync", ProductBatch, SyncAck)
APPLY_SYNC_NEXT_CURSOR = MutationContract("products.apply_sync_next_cursor", ProductBatchWithNextCursor, SyncAck)
LIST_LOCAL_PRODUCTS = QueryContract("products.local_list", EmptyParams, ProductList, tags=("products",))
ADD_LOCAL_PRODUCT = MutationContract("products.local_add", AddProductParams, SyncAck, invalidates_tags=("products",))

_PRODUCTS_SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    price INTEGER NOT NULL
);
"""


class TestTableSyncAndHarnesses:
    @pytest.mark.asyncio
    async def test_layer3_fake_query_client_with_test_renderer(self) -> None:
        fake = FakeQueryClient(name="default")
        fake.on_query(LIST_LOCAL_PRODUCTS, ProductList(items=[ProductRow(1, "Pen", 100)]))
        holder: dict[str, Any] = {}

        @define_component()
        def ProductView(context: ComponentContext[None]):
            provide_data_source(fake)
            q = use_query(LIST_LOCAL_PRODUCTS, EmptyParams())
            holder["q"] = q
            return html.DIV({}, "products")

        with TestRenderer.render(ProductView):
            assert holder["q"].data.value == ProductList(items=[ProductRow(1, "Pen", 100)])
            assert len(fake.calls) == 1
            assert fake.calls[0].contract_name == LIST_LOCAL_PRODUCTS.name

    @pytest.mark.asyncio
    async def test_watermark_upsert_sync_tombstones_rollback_and_cache_invalidation(self) -> None:
        idb = FakeIndexedDBPort()
        db_worker = WebWorker("sync-products-db")
        db_conn = SqliteWorkerConnection(
            db_worker,
            storage_key="sync-products.db",
            schema_sql=_PRODUCTS_SCHEMA,
            durability="debounced",
            debounce_ms=5000,
        )
        db_conn.bind_table_sync(
            APPLY_SYNC,
            dataset="products",
            table="products",
            columns=("id", "name", "price"),
            mode="upsert",
            primary_key="id",
            result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
        )

        @db_conn.bind_query(LIST_LOCAL_PRODUCTS)
        def _list_local(conn: Any, _params: EmptyParams) -> ProductList:
            rows = conn.execute("SELECT id, name, price FROM products ORDER BY id").fetchall()
            return ProductList(items=[ProductRow(int(r[0]), str(r[1]), int(r[2])) for r in rows])

        server_fake = FakeQueryClient(name="server")
        batches = {
            None: ProductBatch(
                rows=[ProductRow(1, "Alpha", 10), ProductRow(2, "Beta", 20)],
                deleted_ids=[],
                cursor="c1",
            ),
            "c1": ProductBatch(
                rows=[ProductRow(2, "Beta-v2", 25), ProductRow(3, "Gamma", 30)],
                deleted_ids=[1],
                cursor="c2",
            ),
        }
        server_fake.on_query(FETCH_DELTA, lambda p: batches[p.cursor])

        spec = TableSyncSpec(
            dataset="products",
            query=FETCH_DELTA,
            apply_worker_mutation=APPLY_SYNC,
            mode="upsert",
            params_factory=lambda cursor: CursorParams(cursor=cursor),
            invalidates_tags=("products",),
        )

        holder: dict[str, Any] = {}

        @define_component()
        def SyncScreen(context: ComponentContext[None]):
            provide_data_source(server_fake, name="server")
            provide_data_source(WorkerDataSource(db_worker, name="local", pin=True), name="local")
            sync_handle = use_table_sync(spec, server_source="server", local_source="local", immediate=False)
            local_q = use_query(LIST_LOCAL_PRODUCTS, EmptyParams(), source="local")
            holder["sync"] = sync_handle
            holder["q"] = local_q
            return html.DIV({}, "sync")

        with TestRenderer.render(SyncScreen, parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb})) as r:
            cast("Any", r.worker_port).register(db_worker)
            scheduler = r._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            with r._scope:
                res1 = await holder["sync"].sync()
            await scheduler.await_pending()
            assert res1.cursor == "c1"
            assert holder["q"].data.value == ProductList(items=[ProductRow(1, "Alpha", 10), ProductRow(2, "Beta", 20)])
            assert await idb.get("sync-products.db") is not None

            with r._scope:
                res2 = await holder["sync"].sync()
            await scheduler.await_pending()
            assert res2.cursor == "c2"
            assert holder["q"].data.value == ProductList(
                items=[ProductRow(2, "Beta-v2", 25), ProductRow(3, "Gamma", 30)]
            )
            assert await db_conn.get_sync_cursor("products") == "c2"

        db_conn.close()

    @pytest.mark.asyncio
    async def test_replace_mode_and_mid_sync_rollback_preserves_previous_cursor(self) -> None:
        idb = FakeIndexedDBPort()
        db_worker = WebWorker("sync-replace-db")
        db_conn = SqliteWorkerConnection(db_worker, storage_key="sync-replace.db", schema_sql=_PRODUCTS_SCHEMA)
        db_conn.bind_table_sync(
            APPLY_SYNC,
            dataset="products",
            table="products",
            columns=("id", "name", "price"),
            mode="replace",
            result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
        )

        @db_conn.bind_query(LIST_LOCAL_PRODUCTS)
        def _list_local(conn: Any, _params: EmptyParams) -> ProductList:
            rows = conn.execute("SELECT id, name, price FROM products ORDER BY id").fetchall()
            return ProductList(items=[ProductRow(int(r[0]), str(r[1]), int(r[2])) for r in rows])

        server_fake = FakeQueryClient(name="server")
        server_fake.on_query(
            FETCH_DELTA,
            ProductBatch(rows=[ProductRow(10, "Only", 99)], deleted_ids=[], cursor="snap-1"),
        )
        spec = TableSyncSpec(
            dataset="products",
            query=FETCH_DELTA,
            apply_worker_mutation=APPLY_SYNC,
            mode="replace",
            params_factory=lambda c: CursorParams(cursor=c),
            invalidates_tags=("products",),
        )

        @define_component()
        def ReplaceHost(context: ComponentContext[None]):
            return html.DIV({}, "host")

        with TestRenderer.render(ReplaceHost, parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb})) as r:
            cast("Any", r.worker_port).register(db_worker)
            local_ds = WorkerDataSource(db_worker, name="local", pin=True)
            with r._scope:
                provide_data_source(server_fake, name="server")
                provide_data_source(local_ds, name="local")
                engine = SyncEngine()
                res = await engine.sync(spec)
                assert res.cursor == "snap-1"
                assert (await local_ds.call_query(LIST_LOCAL_PRODUCTS, EmptyParams())) == ProductList(
                    items=[ProductRow(10, "Only", 99)]
                )

                bad_batch = ProductBatch(
                    rows=[ProductRow(10, "Dup", 1), ProductRow(10, "Dup2", 2)], deleted_ids=[], cursor="snap-2"
                )
                server_fake.on_query(FETCH_DELTA, bad_batch)
                with pytest.raises(RpcError):
                    await engine.sync(spec)

                assert await db_conn.get_sync_cursor("products") == "snap-1"
                assert (await local_ds.call_query(LIST_LOCAL_PRODUCTS, EmptyParams())) == ProductList(
                    items=[ProductRow(10, "Only", 99)]
                )

        db_conn.close()

    @pytest.mark.asyncio
    async def test_sqlite_test_harness_reset_and_dump_to(self, tmp_path: Path, monkeypatch: Any) -> None:
        seed_bytes = build_seed_bytes(
            _PRODUCTS_SCHEMA,
            cast("Any", lambda conn: conn.execute("INSERT INTO products (id, name, price) VALUES (1, 'SeedItem', 50)")),
        )
        db_worker = WebWorker("harness-db")
        db_conn = SqliteWorkerConnection(db_worker, storage_key="harness.db", schema_sql=_PRODUCTS_SCHEMA)

        @db_conn.bind_mutation(ADD_LOCAL_PRODUCT)
        def _add(conn: Any, params: AddProductParams) -> SyncAck:
            conn.execute(
                "INSERT INTO products (id, name, price) VALUES (?, ?, ?)", (params.id, params.name, params.price)
            )
            return SyncAck(applied=1)

        @db_conn.bind_query(LIST_LOCAL_PRODUCTS)
        def _list(conn: Any, _params: EmptyParams) -> ProductList:
            rows = conn.execute("SELECT id, name, price FROM products ORDER BY id").fetchall()
            return ProductList(items=[ProductRow(int(r[0]), str(r[1]), int(r[2])) for r in rows])

        @define_component()
        def HarnessHost(context: ComponentContext[None]):
            return html.DIV({}, "host")

        with TestRenderer.render(HarnessHost) as r:
            cast("Any", r.worker_port).register(db_worker)
            local_ds = WorkerDataSource(db_worker, name="local", pin=True)
            harness = SqliteTestHarness(local_ds, seed_bytes)
            with r._scope:
                provide_data_source(local_ds, name="local")
                await harness.reset()
                assert (await local_ds.call_query(LIST_LOCAL_PRODUCTS, EmptyParams())) == ProductList(
                    items=[ProductRow(1, "SeedItem", 50)]
                )

                await local_ds.call_mutation(ADD_LOCAL_PRODUCT, AddProductParams(2, "Mutated", 99))
                dump_path = await harness.dump_to(tmp_path / "failed.db")
                assert dump_path.is_file()
                assert dump_path.is_absolute()
                monkeypatch.chdir(tmp_path)
                relative_dump_path = await harness.dump_to("relative-failed.db")
                assert relative_dump_path == (tmp_path / "relative-failed.db").resolve()
                assert relative_dump_path.is_file()
                check_conn = sqlite3.connect(dump_path)
                try:
                    dumped_rows = check_conn.execute("SELECT id, name, price FROM products ORDER BY id").fetchall()
                    assert dumped_rows == [(1, "SeedItem", 50), (2, "Mutated", 99)]
                finally:
                    check_conn.close()

                await harness.reset()
                assert (await local_ds.call_query(LIST_LOCAL_PRODUCTS, EmptyParams())) == ProductList(
                    items=[ProductRow(1, "SeedItem", 50)]
                )

        db_conn.close()

    def test_dependency_resolver_classifies_webcompy_as_local_pure_python(self) -> None:
        classified, _unresolved, _warnings = classify_dependencies(["webcompy"], {"packages": {}})
        by_name = {d.name: d for d in classified}
        assert "webcompy" in by_name
        assert by_name["webcompy"].kind == PackageKind.LOCAL_PURE_PYTHON

    @pytest.mark.asyncio
    async def test_streaming_replace_applies_all_chunks_atomically_and_preserves_state_on_midstream_error(
        self,
    ) -> None:
        from webcompy.data import StreamingQueryContract
        from webcompy.rpc import RpcStream
        from webcompy.rpc._errors import SERVER_ERROR

        stream_contract = StreamingQueryContract("products.stream_snap", CursorParams, ProductBatch)
        idb = FakeIndexedDBPort()
        db_worker = WebWorker("sync-stream-replace-db")
        db_conn = SqliteWorkerConnection(db_worker, storage_key="sync-stream-replace.db", schema_sql=_PRODUCTS_SCHEMA)
        db_conn.bind_table_sync(
            APPLY_SYNC,
            dataset="products",
            table="products",
            columns=("id", "name", "price"),
            mode="replace",
            result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
        )

        @db_conn.bind_query(LIST_LOCAL_PRODUCTS)
        def _list_local(conn: Any, _params: EmptyParams) -> ProductList:
            rows = conn.execute("SELECT id, name, price FROM products ORDER BY id").fetchall()
            return ProductList(items=[ProductRow(int(r[0]), str(r[1]), int(r[2])) for r in rows])

        server_fake = FakeQueryClient(name="server")
        server_fake.on_stream(
            stream_contract,
            [
                ProductBatch(rows=[ProductRow(1, "Chunk1A", 10)], deleted_ids=[], cursor="c1"),
                ProductBatch(rows=[ProductRow(2, "Chunk2B", 20)], deleted_ids=[], cursor="c2"),
            ],
        )
        spec = TableSyncSpec(
            dataset="products",
            query=stream_contract,
            apply_worker_mutation=APPLY_SYNC,
            mode="replace",
            params_factory=lambda c: CursorParams(cursor=c),
            invalidates_tags=("products",),
        )

        @define_component()
        def StreamReplaceHost(context: ComponentContext[None]):
            return html.DIV({}, "host")

        with TestRenderer.render(StreamReplaceHost, parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb})) as r:
            cast("Any", r.worker_port).register(db_worker)
            local_ds = WorkerDataSource(db_worker, name="local", pin=True)
            with r._scope:
                provide_data_source(server_fake, name="server")
                provide_data_source(local_ds, name="local")
                engine = SyncEngine()
                res = await engine.sync(spec)
                assert res.batches_applied == 2
                assert res.cursor == "c2"
                assert (await local_ds.call_query(LIST_LOCAL_PRODUCTS, EmptyParams())) == ProductList(
                    items=[ProductRow(1, "Chunk1A", 10), ProductRow(2, "Chunk2B", 20)]
                )

                def _failing_stream(_params: CursorParams) -> RpcStream[ProductBatch]:
                    s: RpcStream[ProductBatch] = RpcStream()
                    s._deliver(ProductBatch(rows=[ProductRow(99, "Partial", 1)], deleted_ids=[], cursor="c3"))
                    s._fail(RpcError(SERVER_ERROR, "mid-stream boom"))
                    return s

                server_fake.on_stream(stream_contract, _failing_stream)
                with pytest.raises(RpcError, match="mid-stream boom"):
                    await engine.sync(spec)

                assert (await local_ds.call_query(LIST_LOCAL_PRODUCTS, EmptyParams())) == ProductList(
                    items=[ProductRow(1, "Chunk1A", 10), ProductRow(2, "Chunk2B", 20)]
                )

        db_conn.close()

    @pytest.mark.asyncio
    async def test_streaming_list_replace_empty_clear_and_authoritative_none_cursor(self) -> None:
        from webcompy.aio import AsyncState
        from webcompy.data import StreamingQueryContract, use_table_sync
        from webcompy.data.sync import _merge_replace_batches

        merged_list = _merge_replace_batches([[ProductRow(1, "A", 1)], [ProductRow(2, "B", 2)]])
        assert merged_list == [ProductRow(1, "A", 1), ProductRow(2, "B", 2)]
        with pytest.raises(TypeError, match="Cannot merge"):
            _merge_replace_batches([1, 2])

        stream_contract = StreamingQueryContract("products.stream_empty", CursorParams, ProductBatch)
        idb = FakeIndexedDBPort()
        db_worker = WebWorker("sync-empty-replace-db")
        db_conn = SqliteWorkerConnection(db_worker, storage_key="sync-empty-replace.db", schema_sql=_PRODUCTS_SCHEMA)
        db_conn.bind_table_sync(
            APPLY_SYNC,
            dataset="products",
            table="products",
            columns=("id", "name", "price"),
            mode="replace",
            result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
        )

        @db_conn.bind_query(LIST_LOCAL_PRODUCTS)
        def _list_local(conn: Any, _params: EmptyParams) -> ProductList:
            rows = conn.execute("SELECT id, name, price FROM products ORDER BY id").fetchall()
            return ProductList(items=[ProductRow(int(r[0]), str(r[1]), int(r[2])) for r in rows])

        server_fake = FakeQueryClient(name="server")
        server_fake.on_stream(
            stream_contract, lambda _p: [ProductBatch(rows=[ProductRow(1, "Seed", 10)], deleted_ids=[], cursor="c1")]
        )

        with TestRenderer.render(
            define_component("test-sync-empty")(lambda _ctx: html.DIV({}, "sync")),
            parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb}),
        ) as r:
            cast("Any", r.worker_port).register(db_worker)
            local_ds = WorkerDataSource(db_worker, name="local", pin=True)
            with r._scope:
                provide_data_source(server_fake, name="server")
                provide_data_source(local_ds, name="local")
                engine = SyncEngine(server_source=server_fake, local_source=local_ds)
                spec = TableSyncSpec(
                    dataset="products",
                    query=stream_contract,
                    apply_worker_mutation=APPLY_SYNC,
                    mode="replace",
                    params_factory=lambda _c: CursorParams(cursor=None),
                    invalidates_tags=("products",),
                )
                await engine.sync(spec)
                assert (await local_ds.call_query(LIST_LOCAL_PRODUCTS, EmptyParams())).items == [
                    ProductRow(1, "Seed", 10)
                ]

                server_fake.on_stream(stream_contract, lambda _p: [])
                res_empty = await engine.sync(spec)
                assert res_empty.batches_applied == 0
                assert res_empty.cursor is None
                assert (await local_ds.call_query(LIST_LOCAL_PRODUCTS, EmptyParams())).items == []

                # Empty streaming replace on a fresh DB must not write "" into _webcompy_sync_meta
                from webcompy.data.testing import build_seed_bytes

                empty_seed = build_seed_bytes(_PRODUCTS_SCHEMA)
                await db_conn.import_bytes(empty_seed, persist=False)
                res_empty_fresh = await engine.sync(spec)
                assert res_empty_fresh.batches_applied == 0
                assert res_empty_fresh.cursor is None
                assert await db_conn.get_sync_cursor("products") is None

                # Authoritative None cursor from DB overrides stale in-memory _cursors
                engine._cursors["products"] = "stale-mem-cursor"
                assert await engine._read_cursor(local_ds, "products") is None
                assert engine._cursors["products"] is None

        # Verify use_table_sync immediate=True captures errors without unhandled scheduler exception
        failing_server = FakeQueryClient(name="server")
        failing_server.on_query(
            QueryContract("products.fail_sync", CursorParams, ProductBatch),
            lambda _p: (_ for _ in ()).throw(RuntimeError("initial sync boom")),
        )
        fail_spec = TableSyncSpec(
            dataset="products",
            query=QueryContract("products.fail_sync", CursorParams, ProductBatch),
            apply_worker_mutation=APPLY_SYNC,
            mode="replace",
            params_factory=lambda _c: CursorParams(cursor=None),
        )
        holder: dict[str, Any] = {}

        @define_component()
        def SyncFailView(_ctx: Any):
            provide_data_source(failing_server, name="server")
            provide_data_source(WorkerDataSource(db_worker, name="local", pin=True), name="local")
            holder["sync"] = use_table_sync(fail_spec, immediate=True)
            return html.DIV({}, "sync-fail")

        with TestRenderer.render(SyncFailView, parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb})) as r2:
            r2.worker_port.register(db_worker)
            scheduler = r2._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            assert holder["sync"].state.value == AsyncState.ERROR
            assert isinstance(holder["sync"].error.value, RuntimeError)

        db_conn.close()

    @pytest.mark.asyncio
    async def test_bind_table_sync_falls_back_to_next_cursor_when_cursor_attribute_is_none(self) -> None:
        db_worker = WebWorker("sync-next-cursor-db")
        db_conn = SqliteWorkerConnection(
            db_worker,
            storage_key="sync-next-cursor.db",
            schema_sql=_PRODUCTS_SCHEMA,
            durability="immediate",
        )
        db_conn.bind_table_sync(
            APPLY_SYNC_NEXT_CURSOR,
            dataset="products",
            table="products",
            columns=("id", "name", "price"),
            mode="upsert",
            primary_key="id",
            result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
            durability="immediate",
        )
        with TestRenderer.render(
            define_component("test-sync-next-cursor")(lambda _ctx: html.DIV({}, "sync")),
            parent_scope=DIScope({INDEXED_DB_PORT_KEY: FakeIndexedDBPort()}),
        ) as r:
            cast("Any", r.worker_port).register(db_worker)
            local_ds = WorkerDataSource(db_worker, name="local", pin=True)
            with r._scope:
                res = await local_ds.call_mutation(
                    APPLY_SYNC_NEXT_CURSOR,
                    ProductBatchWithNextCursor(
                        rows=[ProductRow(1, "Pen", 100)],
                        cursor=None,
                        next_cursor="c2",
                    ),
                )
                assert res == SyncAck(applied=1, cursor="c2")
                assert await db_conn.get_sync_cursor("products") == "c2"

                res_explicit = await local_ds.call_mutation(
                    APPLY_SYNC_NEXT_CURSOR,
                    ProductBatchWithNextCursor(
                        rows=[ProductRow(2, "Pencil", 50)],
                        cursor="c3",
                        next_cursor="c2",
                    ),
                )
                assert res_explicit == SyncAck(applied=1, cursor="c3")
                assert await db_conn.get_sync_cursor("products") == "c3"
        db_conn.close()

    @pytest.mark.asyncio
    async def test_bind_table_sync_list_tuple_params_and_streaming_list_replace(self) -> None:
        from webcompy.data import StreamingQueryContract

        idb = FakeIndexedDBPort()
        db_worker = WebWorker("sync-seq-params-db")
        db_conn = SqliteWorkerConnection(db_worker, storage_key="sync-seq-params.db", schema_sql=_PRODUCTS_SCHEMA)
        db_conn.bind_table_sync(
            APPLY_SYNC,
            dataset="products",
            table="products",
            columns=("id", "name", "price"),
            mode="replace",
            result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
        )

        @db_conn.bind_query(LIST_LOCAL_PRODUCTS)
        def _list_local(conn: Any, _params: EmptyParams) -> ProductList:
            rows = conn.execute("SELECT id, name, price FROM products ORDER BY id").fetchall()
            return ProductList(items=[ProductRow(int(r[0]), str(r[1]), int(r[2])) for r in rows])

        scope = DIScope({INDEXED_DB_PORT_KEY: idb})
        with scope:
            bound_handler = db_worker.rpc._procedures[APPLY_SYNC.name].func

            # Direct list and tuple params accepted by bind_table_sync default row extraction
            ack_list = await bound_handler([ProductRow(1, "ListA", 10), ProductRow(2, "ListB", 20)])
            assert ack_list == SyncAck(applied=2, cursor=None)
            ack_tuple = await bound_handler((ProductRow(3, "TupleC", 30),))
            assert ack_tuple == SyncAck(applied=1, cursor=None)
            ack_clear = await bound_handler([])
            assert ack_clear == SyncAck(applied=0, cursor=None)

        stream_lists = StreamingQueryContract("products.stream_lists", CursorParams, list)
        server_fake = FakeQueryClient(name="server")
        server_fake.on_stream(
            stream_lists,
            lambda _p: [
                [ProductRow(1, "ChunkA", 10)],
                [ProductRow(2, "ChunkB", 20), ProductRow(3, "ChunkC", 30)],
            ],
        )

        with TestRenderer.render(
            define_component("test-sync-list-stream")(lambda _ctx: html.DIV({}, "list-sync")),
            parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb}),
        ) as r:
            cast("Any", r.worker_port).register(db_worker)
            local_ds = WorkerDataSource(db_worker, name="local", pin=True)
            with r._scope:
                provide_data_source(server_fake, name="server")
                provide_data_source(local_ds, name="local")
                engine = SyncEngine(server_source=server_fake, local_source=local_ds)
                spec = TableSyncSpec(
                    dataset="products",
                    query=stream_lists,
                    apply_worker_mutation=APPLY_SYNC,
                    mode="replace",
                    params_factory=lambda _c: CursorParams(cursor=None),
                    apply_params_factory=lambda rows: ProductBatch(rows=rows, deleted_ids=[], cursor=""),
                )
                res_filled = await engine.sync(spec)
                assert res_filled.batches_applied == 2
                assert (await local_ds.call_query(LIST_LOCAL_PRODUCTS, EmptyParams())).items == [
                    ProductRow(1, "ChunkA", 10),
                    ProductRow(2, "ChunkB", 20),
                    ProductRow(3, "ChunkC", 30),
                ]

                server_fake.on_stream(stream_lists, lambda _p: [])
                res_empty = await engine.sync(spec)
                assert res_empty.batches_applied == 0
                assert (await local_ds.call_query(LIST_LOCAL_PRODUCTS, EmptyParams())).items == []

        db_conn.close()

    @pytest.mark.asyncio
    async def test_overlapping_engine_syncs_are_serialized_per_dataset(self) -> None:
        import asyncio

        idb = FakeIndexedDBPort()
        db_worker = WebWorker("sync-overlap-db")
        db_conn = SqliteWorkerConnection(
            db_worker, storage_key="sync-overlap.db", schema_sql=_PRODUCTS_SCHEMA, durability="immediate"
        )
        db_conn.bind_table_sync(
            APPLY_SYNC,
            dataset="products",
            table="products",
            columns=("id", "name", "price"),
            mode="upsert",
            primary_key="id",
            result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
        )

        @db_conn.bind_query(LIST_LOCAL_PRODUCTS)
        def _list_local(conn: Any, _params: EmptyParams) -> ProductList:
            rows = conn.execute("SELECT id, name, price FROM products ORDER BY id").fetchall()
            return ProductList(items=[ProductRow(int(r[0]), str(r[1]), int(r[2])) for r in rows])

        gate = asyncio.Event()
        started = asyncio.Event()
        fetch_cursors: list[str | None] = []

        async def _fetch(params: CursorParams) -> ProductBatch:
            fetch_cursors.append(params.cursor)
            if params.cursor is None:
                started.set()
                await gate.wait()
                return ProductBatch(rows=[ProductRow(2, "Beta-v1", 20)], deleted_ids=[], cursor="c1")
            return ProductBatch(rows=[ProductRow(2, "Beta-v2", 25)], deleted_ids=[], cursor="c2")

        server_fake = FakeQueryClient(name="server")
        server_fake.on_query(FETCH_DELTA, _fetch)
        spec = TableSyncSpec(
            dataset="products",
            query=FETCH_DELTA,
            apply_worker_mutation=APPLY_SYNC,
            mode="upsert",
            params_factory=lambda cursor: CursorParams(cursor=cursor),
        )

        @define_component()
        def OverlapHost(context: ComponentContext[None]):
            return html.DIV({}, "host")

        with TestRenderer.render(OverlapHost, parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb})) as r:
            cast("Any", r.worker_port).register(db_worker)
            local_ds = WorkerDataSource(db_worker, name="local", pin=True)
            with r._scope:
                provide_data_source(server_fake, name="server")
                provide_data_source(local_ds, name="local")
                engine = SyncEngine(server_source=server_fake, local_source=local_ds)
                task1 = asyncio.create_task(engine.sync(spec))
                await started.wait()
                task2 = asyncio.create_task(engine.sync(spec))
                await asyncio.sleep(0)
                await asyncio.sleep(0)
                assert fetch_cursors == [None]
                gate.set()
                res1, res2 = await asyncio.gather(task1, task2)
                assert res1.cursor == "c1"
                assert res2.cursor == "c2"
                assert fetch_cursors == [None, "c1"]
                assert (await local_ds.call_query(LIST_LOCAL_PRODUCTS, EmptyParams())) == ProductList(
                    items=[ProductRow(2, "Beta-v2", 25)]
                )
                assert await db_conn.get_sync_cursor("products") == "c2"

        db_conn.close()

    @pytest.mark.asyncio
    async def test_use_table_sync_concurrent_calls_serialize_and_settle_on_cancellation(self) -> None:
        import asyncio

        from webcompy.aio import AsyncState

        idb = FakeIndexedDBPort()
        db_worker = WebWorker("sync-hook-overlap-db")
        db_conn = SqliteWorkerConnection(
            db_worker, storage_key="sync-hook-overlap.db", schema_sql=_PRODUCTS_SCHEMA, durability="immediate"
        )
        db_conn.bind_table_sync(
            APPLY_SYNC,
            dataset="products",
            table="products",
            columns=("id", "name", "price"),
            mode="upsert",
            primary_key="id",
            result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
        )

        gate = asyncio.Event()
        started = asyncio.Event()
        fetch_cursors: list[str | None] = []

        async def _fetch(params: CursorParams) -> ProductBatch:
            fetch_cursors.append(params.cursor)
            started.set()
            await gate.wait()
            if params.cursor is None:
                return ProductBatch(rows=[ProductRow(1, "Alpha", 10)], deleted_ids=[], cursor="c1")
            if params.cursor == "c1":
                return ProductBatch(rows=[ProductRow(2, "Beta", 20)], deleted_ids=[], cursor="c2")
            return ProductBatch(rows=[ProductRow(3, "Gamma", 30)], deleted_ids=[], cursor="c3")

        server_fake = FakeQueryClient(name="server")
        server_fake.on_query(FETCH_DELTA, _fetch)
        spec = TableSyncSpec(
            dataset="products",
            query=FETCH_DELTA,
            apply_worker_mutation=APPLY_SYNC,
            mode="upsert",
            params_factory=lambda cursor: CursorParams(cursor=cursor),
        )
        holder: dict[str, Any] = {}

        @define_component()
        def HookOverlapView(context: ComponentContext[None]):
            provide_data_source(server_fake, name="server")
            provide_data_source(WorkerDataSource(db_worker, name="local", pin=True), name="local")
            holder["sync"] = use_table_sync(spec, server_source="server", local_source="local", immediate=False)
            return html.DIV({}, "sync")

        with TestRenderer.render(HookOverlapView, parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb})) as r:
            cast("Any", r.worker_port).register(db_worker)
            with r._scope:
                task1 = asyncio.create_task(holder["sync"].sync())
                await started.wait()
                task2 = asyncio.create_task(holder["sync"].sync())
                await asyncio.sleep(0)
                await asyncio.sleep(0)
                assert fetch_cursors == [None]
                gate.set()
                res1, res2 = await asyncio.gather(task1, task2)
                assert res1 is not None and res2 is not None
                assert res1.cursor == "c1"
                assert res2.cursor == "c2"
                assert fetch_cursors == [None, "c1"]
                assert holder["sync"].cursor.value == "c2"
                assert holder["sync"].state.value == AsyncState.SUCCESS
                assert holder["sync"].is_syncing.value is False

                started.clear()
                gate.clear()
                first_cancel = asyncio.create_task(holder["sync"].sync())
                await started.wait()
                queued = asyncio.create_task(holder["sync"].sync())
                await asyncio.sleep(0)
                first_cancel.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await first_cancel
                assert holder["sync"].is_syncing.value is True
                gate.set()
                res3 = await queued
                assert res3 is not None and res3.cursor == "c3"
                assert holder["sync"].state.value == AsyncState.SUCCESS
                assert holder["sync"].is_syncing.value is False

                started.clear()
                gate.clear()
                sole = asyncio.create_task(holder["sync"].sync())
                await started.wait()
                sole.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await sole
                assert holder["sync"].state.value == AsyncState.SUCCESS
                assert holder["sync"].is_syncing.value is False
                assert holder["sync"].cursor.value == "c3"

        db_conn.close()

    @pytest.mark.asyncio
    async def test_use_table_sync_cancel_after_error_restores_error_signal(self) -> None:
        import asyncio

        from webcompy.aio import AsyncState

        idb = FakeIndexedDBPort()
        db_worker = WebWorker("sync-hook-cancel-after-error-db")
        db_conn = SqliteWorkerConnection(
            db_worker,
            storage_key="sync-hook-cancel-after-error.db",
            schema_sql=_PRODUCTS_SCHEMA,
            durability="immediate",
        )
        db_conn.bind_table_sync(
            APPLY_SYNC,
            dataset="products",
            table="products",
            columns=("id", "name", "price"),
            mode="upsert",
            primary_key="id",
            result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
        )
        gate = asyncio.Event()
        started = asyncio.Event()
        fetch_count = [0]

        async def _fetch(_params: CursorParams) -> ProductBatch:
            fetch_count[0] += 1
            if fetch_count[0] == 1:
                raise RuntimeError("boom-1")
            started.set()
            await gate.wait()
            return ProductBatch(rows=[ProductRow(1, "Alpha", 10)], deleted_ids=[], cursor="c1")

        server_fake = FakeQueryClient(name="server")
        server_fake.on_query(FETCH_DELTA, _fetch)
        spec = TableSyncSpec(
            dataset="products",
            query=FETCH_DELTA,
            apply_worker_mutation=APPLY_SYNC,
            mode="upsert",
            params_factory=lambda cursor: CursorParams(cursor=cursor),
        )
        holder: dict[str, Any] = {}

        @define_component()
        def HookCancelAfterErrorView(context: ComponentContext[None]):
            provide_data_source(server_fake, name="server")
            provide_data_source(WorkerDataSource(db_worker, name="local", pin=True), name="local")
            holder["sync"] = use_table_sync(spec, server_source="server", local_source="local", immediate=False)
            return html.DIV({}, "sync")

        with TestRenderer.render(HookCancelAfterErrorView, parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb})) as r:
            cast("Any", r.worker_port).register(db_worker)
            with r._scope:
                with pytest.raises(RuntimeError, match="boom-1"):
                    await holder["sync"].sync()
                assert holder["sync"].state.value == AsyncState.ERROR
                first_error = holder["sync"].error.value
                assert isinstance(first_error, RuntimeError)

                sole = asyncio.create_task(holder["sync"].sync())
                await started.wait()
                sole.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await sole
                assert holder["sync"].state.value == AsyncState.ERROR
                assert holder["sync"].error.value is first_error
                assert holder["sync"].is_syncing.value is False

                gate.set()
                res = await holder["sync"].sync()
                assert res is not None and res.cursor == "c1"
                assert holder["sync"].state.value == AsyncState.SUCCESS
                assert holder["sync"].error.value is None

        db_conn.close()

    @pytest.mark.asyncio
    async def test_use_table_sync_cancel_then_immediate_retry_settles_to_retry_result(self) -> None:
        import asyncio

        from webcompy.aio import AsyncState

        idb = FakeIndexedDBPort()
        db_worker = WebWorker("sync-hook-cancel-retry-db")
        db_conn = SqliteWorkerConnection(
            db_worker, storage_key="sync-hook-cancel-retry.db", schema_sql=_PRODUCTS_SCHEMA, durability="immediate"
        )
        db_conn.bind_table_sync(
            APPLY_SYNC,
            dataset="products",
            table="products",
            columns=("id", "name", "price"),
            mode="upsert",
            primary_key="id",
            result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
        )
        gate = asyncio.Event()
        started = asyncio.Event()
        fetch_count = [0]

        async def _fetch(params: CursorParams) -> ProductBatch:
            fetch_count[0] += 1
            started.set()
            await gate.wait()
            if params.cursor is None:
                return ProductBatch(rows=[ProductRow(1, "Alpha", 10)], deleted_ids=[], cursor="c1")
            return ProductBatch(rows=[ProductRow(2, "Beta", 20)], deleted_ids=[], cursor="c2")

        server_fake = FakeQueryClient(name="server")
        server_fake.on_query(FETCH_DELTA, _fetch)
        spec = TableSyncSpec(
            dataset="products",
            query=FETCH_DELTA,
            apply_worker_mutation=APPLY_SYNC,
            mode="upsert",
            params_factory=lambda cursor: CursorParams(cursor=cursor),
        )
        holder: dict[str, Any] = {}

        @define_component()
        def HookCancelRetryView(context: ComponentContext[None]):
            provide_data_source(server_fake, name="server")
            provide_data_source(WorkerDataSource(db_worker, name="local", pin=True), name="local")
            holder["sync"] = use_table_sync(spec, server_source="server", local_source="local", immediate=False)
            return html.DIV({}, "sync")

        with TestRenderer.render(HookCancelRetryView, parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb})) as r:
            cast("Any", r.worker_port).register(db_worker)
            with r._scope:
                first = asyncio.create_task(holder["sync"].sync())
                await started.wait()
                gate.set()
                res1 = await first
                assert res1 is not None and res1.cursor == "c1"

                started.clear()
                gate.clear()
                sole = asyncio.create_task(holder["sync"].sync())
                await started.wait()
                sole.cancel()
                retry = asyncio.create_task(holder["sync"].sync())
                gate.set()
                res_retry = await retry
                assert res_retry is not None and res_retry.cursor == "c2"
                assert holder["sync"].state.value == AsyncState.SUCCESS
                assert holder["sync"].cursor.value == "c2"
                assert holder["sync"].is_syncing.value is False
                with pytest.raises(asyncio.CancelledError):
                    await sole

        db_conn.close()

    def test_dataset_locks_prune_closed_loop_entries(self) -> None:
        import asyncio

        from webcompy.data import ClientQueryCache

        server_fake = FakeQueryClient(name="server")
        server_fake.on_query(
            FETCH_DELTA,
            ProductBatch(rows=[ProductRow(1, "Alpha", 10)], deleted_ids=[], cursor="c1"),
        )
        local_fake = FakeQueryClient(name="local")
        local_fake.on_mutation(APPLY_SYNC, SyncAck(applied=1, cursor="c1"))
        spec = TableSyncSpec(
            dataset="products",
            query=FETCH_DELTA,
            apply_worker_mutation=APPLY_SYNC,
            mode="upsert",
            params_factory=lambda cursor: CursorParams(cursor=cursor),
        )
        engine = SyncEngine(server_source=server_fake, local_source=local_fake, cache=ClientQueryCache())

        asyncio.run(engine.sync(spec))
        assert len(engine._dataset_locks) == 1

        asyncio.run(engine.sync(spec))
        assert len(engine._dataset_locks) == 1
        assert not next(iter(engine._dataset_locks))[0].is_closed()

    @pytest.mark.asyncio
    async def test_queued_engine_sync_skips_fetch_when_cancelled_while_waiting(self) -> None:
        import asyncio

        idb = FakeIndexedDBPort()
        db_worker = WebWorker("sync-queued-cancel-db")
        db_conn = SqliteWorkerConnection(
            db_worker, storage_key="sync-queued-cancel.db", schema_sql=_PRODUCTS_SCHEMA, durability="immediate"
        )
        db_conn.bind_table_sync(
            APPLY_SYNC,
            dataset="products",
            table="products",
            columns=("id", "name", "price"),
            mode="upsert",
            primary_key="id",
            result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
        )
        gate = asyncio.Event()
        started = asyncio.Event()
        fetch_cursors: list[str | None] = []

        async def _fetch(params: CursorParams) -> ProductBatch:
            fetch_cursors.append(params.cursor)
            if params.cursor is None:
                started.set()
                await gate.wait()
                return ProductBatch(rows=[ProductRow(1, "Alpha", 10)], deleted_ids=[], cursor="c1")
            return ProductBatch(rows=[ProductRow(2, "Beta", 20)], deleted_ids=[], cursor="c2")

        server_fake = FakeQueryClient(name="server")
        server_fake.on_query(FETCH_DELTA, _fetch)
        spec = TableSyncSpec(
            dataset="products",
            query=FETCH_DELTA,
            apply_worker_mutation=APPLY_SYNC,
            mode="upsert",
            params_factory=lambda cursor: CursorParams(cursor=cursor),
        )

        @define_component()
        def QueuedCancelHost(context: ComponentContext[None]):
            return html.DIV({}, "host")

        with TestRenderer.render(QueuedCancelHost, parent_scope=DIScope({INDEXED_DB_PORT_KEY: idb})) as r:
            cast("Any", r.worker_port).register(db_worker)
            local_ds = WorkerDataSource(db_worker, name="local", pin=True)
            with r._scope:
                provide_data_source(server_fake, name="server")
                provide_data_source(local_ds, name="local")
                engine = SyncEngine(server_source=server_fake, local_source=local_ds)
                task1 = asyncio.create_task(engine.sync(spec))
                await started.wait()
                cancelled_flag = [False]
                task2 = asyncio.create_task(engine.sync(spec, is_cancelled=lambda: cancelled_flag[0]))
                await asyncio.sleep(0)
                await asyncio.sleep(0)
                cancelled_flag[0] = True
                gate.set()
                res1, res2 = await asyncio.gather(task1, task2)
                assert res1.cursor == "c1"
                assert res2.cursor == "c1"
                assert res2.batches_applied == 0
                assert fetch_cursors == [None]

        db_conn.close()
