from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import pytest

from webcompy.data import (
    MutationContract,
    QueryContract,
    SqliteWorkerConnection,
    WorkerDataSource,
    provide_data_source,
)
from webcompy.di import DIScope
from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY
from webcompy.ports._keys import INDEXED_DB_PORT_KEY, WORKER_PORT_KEY
from webcompy.rpc import RpcError
from webcompy.storage import StorageQuotaError
from webcompy.worker import WebWorker, WorkerPoolExecutor, inject_worker_peer, leaf_worker_guard, use_worker_executor
from webcompy.worker._composable import _WorkerClientPool
from webcompy_testing import FakeIndexedDBPort, InProcessWorkerPort


@dataclass(frozen=True)
class EmptyParams:
    pass


@dataclass(frozen=True)
class AddItemParams:
    name: str
    qty: int


@dataclass(frozen=True)
class NameParams:
    name: str


@dataclass(frozen=True)
class ItemCount:
    total: int


@dataclass(frozen=True)
class RecursiveSumResult:
    total: int


ADD_ITEM = MutationContract("items.add", AddItemParams, ItemCount, invalidates_tags=("items",))
COUNT_ITEMS = QueryContract("items.count", EmptyParams, ItemCount, tags=("items",))
COUNT_BY_NAME = QueryContract("items.count_by_name", NameParams, ItemCount, tags=("items",))
ADD_ITEM_SQL = MutationContract("items.add_sql", AddItemParams, ItemCount, invalidates_tags=("items",))
RECURSIVE_QUERY = QueryContract("items.recursive", EmptyParams, RecursiveSumResult)
BAD_INSERT_QUERY = QueryContract("items.bad_insert", EmptyParams, ItemCount)
BAD_DDL_QUERY = QueryContract("items.bad_ddl", EmptyParams, ItemCount)
BAD_ATTACH_QUERY = QueryContract("items.bad_attach", EmptyParams, ItemCount)
NESTED_POOL_QUERY = QueryContract("items.nested_pool", EmptyParams, ItemCount)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    qty INTEGER NOT NULL
);
"""

_P2P_DB_WORKER = WebWorker("test-sqlite-p2p")
_P2P_DB_CONN = SqliteWorkerConnection(
    _P2P_DB_WORKER,
    storage_key="p2p-items.db",
    schema_sql=_SCHEMA,
    durability="debounced",
    debounce_ms=5000,
)


@_P2P_DB_CONN.bind_mutation(ADD_ITEM)
def _p2p_add(conn: Any, params: AddItemParams) -> ItemCount:
    conn.execute("INSERT INTO items (name, qty) VALUES (?, ?)", (params.name, params.qty))
    row = conn.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()
    return ItemCount(total=int(row[0]))


@_P2P_DB_CONN.bind_query(COUNT_ITEMS)
def _p2p_count(conn: Any, _params: EmptyParams) -> ItemCount:
    row = conn.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()
    return ItemCount(total=int(row[0]))


async def _executor_insert_batch(prefix: str, count: int) -> int:
    peer = inject_worker_peer(_P2P_DB_WORKER, shared=True)
    last = 0
    for idx in range(count):
        res = await ADD_ITEM.procedure(peer, AddItemParams(name=f"{prefix}-{idx}", qty=1))
        last = res.total
    return last


def _executor_double(value: int) -> int:
    return value * 2


def _make_scope_and_worker(
    worker_name: str,
    *,
    idb: FakeIndexedDBPort | None = None,
    durability: str = "immediate",
    debounce_ms: int = 250,
) -> tuple[DIScope, FakeIndexedDBPort, _WorkerClientPool, WebWorker, SqliteWorkerConnection, WorkerDataSource]:
    scope = DIScope()
    idb_port = idb if idb is not None else FakeIndexedDBPort()
    port = InProcessWorkerPort(parent_scope=scope)
    pool = _WorkerClientPool(di_scope=scope)
    scope.provide(INDEXED_DB_PORT_KEY, idb_port)
    scope.provide(WORKER_PORT_KEY, port)
    scope.provide(_WORKER_CLIENT_POOL_KEY, pool)

    worker = WebWorker(worker_name)
    conn = SqliteWorkerConnection(
        worker,
        storage_key=f"{worker_name}.db",
        schema_sql=_SCHEMA,
        durability=durability,  # type: ignore[arg-type]
        debounce_ms=debounce_ms,
    )
    port.register(worker)
    ds = WorkerDataSource(worker, name="local", pin=True)
    return scope, idb_port, pool, worker, conn, ds


class TestSqliteWorkerDefenseAndDurability:
    @pytest.mark.asyncio
    async def test_readonly_authorizer_denies_writes_ddl_attach_and_allows_recursive_cte(self) -> None:
        scope, _idb, pool, _worker, conn, ds = _make_scope_and_worker("sqlite-defense")

        @conn.bind_mutation(ADD_ITEM)
        def _add(db: Any, params: AddItemParams) -> ItemCount:
            db.execute("INSERT INTO items (name, qty) VALUES (?, ?)", (params.name, params.qty))
            return ItemCount(total=int(db.execute("SELECT COUNT(*) FROM items").fetchone()[0]))

        @conn.bind_query(RECURSIVE_QUERY)
        def _recursive(db: Any, _params: EmptyParams) -> RecursiveSumResult:
            row = db.execute(
                "WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM cnt WHERE x < 5) SELECT SUM(x) FROM cnt"
            ).fetchone()
            return RecursiveSumResult(total=int(row[0]))

        caught: list[BaseException] = []

        @conn.bind_query(BAD_INSERT_QUERY)
        def _bad_insert(db: Any, _params: EmptyParams) -> ItemCount:
            try:
                db.execute("INSERT INTO items (name, qty) VALUES ('evil', 1)")
            except BaseException as err:
                caught.append(err)
                raise
            return ItemCount(total=0)

        @conn.bind_query(BAD_DDL_QUERY)
        def _bad_ddl(db: Any, _params: EmptyParams) -> ItemCount:
            try:
                db.execute("DROP TABLE items")
            except BaseException as err:
                caught.append(err)
                raise
            return ItemCount(total=0)

        @conn.bind_query(BAD_ATTACH_QUERY)
        def _bad_attach(db: Any, _params: EmptyParams) -> ItemCount:
            try:
                db.execute("ATTACH DATABASE ':memory:' AS extra")
            except BaseException as err:
                caught.append(err)
                raise
            return ItemCount(total=0)

        @conn.bind_query(COUNT_ITEMS)
        def _count(db: Any, _params: EmptyParams) -> ItemCount:
            return ItemCount(total=int(db.execute("SELECT COUNT(*) FROM items").fetchone()[0]))

        with scope:
            provide_data_source(ds)
            assert (await ds.call_query(RECURSIVE_QUERY, EmptyParams())) == RecursiveSumResult(total=15)

            with pytest.raises(RpcError):
                await ds.call_query(BAD_INSERT_QUERY, EmptyParams())
            with pytest.raises(RpcError):
                await ds.call_query(BAD_DDL_QUERY, EmptyParams())
            with pytest.raises(RpcError):
                await ds.call_query(BAD_ATTACH_QUERY, EmptyParams())

            assert len(caught) == 3
            assert all("not authorized" in str(err).lower() for err in caught)

            assert (await ds.call_query(COUNT_ITEMS, EmptyParams())) == ItemCount(total=0)
            assert (await ds.call_mutation(ADD_ITEM, AddItemParams("apple", 3))) == ItemCount(total=1)
            assert (await ds.call_query(COUNT_ITEMS, EmptyParams())) == ItemCount(total=1)

        conn.close()
        pool.dispose()
        scope.dispose()

    @pytest.mark.asyncio
    async def test_leaf_worker_guard_blocks_nested_worker_pool_executor(self) -> None:
        with leaf_worker_guard("SqliteWorkerConnection"), pytest.raises(RuntimeError, match="SqliteWorkerConnection"):
            WorkerPoolExecutor(max_workers=1)

        scope, _idb, pool, _worker, conn, ds = _make_scope_and_worker("sqlite-leaf-guard")
        with scope:
            preexisting = WorkerPoolExecutor(max_workers=1)
            with (
                leaf_worker_guard("SqliteWorkerConnection"),
                pytest.raises(RuntimeError, match="SqliteWorkerConnection"),
            ):
                preexisting.map(int, [])
            await preexisting.shutdown()
        caught: list[BaseException] = []

        @conn.bind_query(NESTED_POOL_QUERY)
        def _nested(_db: Any, _params: EmptyParams) -> ItemCount:
            try:
                WorkerPoolExecutor(max_workers=1)
            except BaseException as err:
                caught.append(err)
                raise
            return ItemCount(total=0)

        with scope:
            provide_data_source(ds)
            with pytest.raises(RpcError):
                await ds.call_query(NESTED_POOL_QUERY, EmptyParams())
            assert len(caught) == 1
            assert isinstance(caught[0], RuntimeError)
            assert "SqliteWorkerConnection" in str(caught[0])

        conn.close()
        pool.dispose()
        scope.dispose()

    @pytest.mark.asyncio
    async def test_leaf_worker_guard_blocks_preexisting_submit_and_use_worker_executor(self) -> None:
        scope, _idb, pool, _worker, conn, _ds = _make_scope_and_worker("sqlite-leaf-guard-submit")
        with scope:
            preexisting = WorkerPoolExecutor(max_workers=1)
            with (
                leaf_worker_guard("SqliteWorkerConnection"),
                pytest.raises(RuntimeError, match="SqliteWorkerConnection"),
            ):
                preexisting.submit(_executor_double, 21)
            with (
                leaf_worker_guard("SqliteWorkerConnection"),
                pytest.raises(RuntimeError, match="SqliteWorkerConnection"),
            ):
                use_worker_executor()
            assert await preexisting.submit(_executor_double, 21) == 42
            await preexisting.shutdown()

        conn.close()
        pool.dispose()
        scope.dispose()

    @pytest.mark.asyncio
    async def test_reset_seed_and_import_bytes_recover_from_corrupt_persisted_snapshot(self) -> None:
        from webcompy.data.testing import build_seed_bytes

        corrupt = b"SQLite format 3\x00" + b"\xff" * 200

        def _bind(conn: SqliteWorkerConnection) -> None:
            @conn.bind_mutation(ADD_ITEM)
            def _add(db: Any, params: AddItemParams) -> ItemCount:
                db.execute("INSERT INTO items (name, qty) VALUES (?, ?)", (params.name, params.qty))
                return ItemCount(total=int(db.execute("SELECT COUNT(*) FROM items").fetchone()[0]))

            @conn.bind_query(COUNT_ITEMS)
            def _count(db: Any, _params: EmptyParams) -> ItemCount:
                return ItemCount(total=int(db.execute("SELECT COUNT(*) FROM items").fetchone()[0]))

        seed = build_seed_bytes(_SCHEMA)

        idb_reset = FakeIndexedDBPort()
        scope, _idb, pool, _worker, conn, ds = _make_scope_and_worker("sqlite-corrupt-reset", idb=idb_reset)
        _bind(conn)
        with scope:
            await idb_reset.put("sqlite-corrupt-reset.db", corrupt)
            with pytest.raises(ValueError, match="Corrupt SQLite database image"):
                await conn.reset_seed(corrupt, persist=False)
            await conn.reset_seed(seed, persist=False)
            provide_data_source(ds)
            assert await ds.call_mutation(ADD_ITEM, AddItemParams("recovered", 1)) == ItemCount(total=1)
            assert await ds.call_query(COUNT_ITEMS, EmptyParams()) == ItemCount(total=1)
        conn.close()
        pool.dispose()
        scope.dispose()

        idb_import = FakeIndexedDBPort()
        scope2, _idb2, pool2, _worker2, conn2, ds2 = _make_scope_and_worker("sqlite-corrupt-import", idb=idb_import)
        _bind(conn2)
        with scope2:
            await idb_import.put("sqlite-corrupt-import.db", corrupt)
            await conn2.import_bytes(seed, persist=True)
            provide_data_source(ds2)
            assert await ds2.call_mutation(ADD_ITEM, AddItemParams("imported", 1)) == ItemCount(total=1)
            persisted = await idb_import.get("sqlite-corrupt-import.db")
            assert persisted is not None
            assert persisted[:16] == b"SQLite format 3\x00"
        conn2.close()
        pool2.dispose()
        scope2.dispose()

    @pytest.mark.asyncio
    async def test_debounced_persist_failure_warns_and_flush_retries(self) -> None:
        import warnings as warnings_mod

        class _TogglePutPort(FakeIndexedDBPort):
            def __init__(self) -> None:
                super().__init__()
                self.fail_put = True

            async def put(self, key: str, value: Any) -> None:
                if self.fail_put:
                    raise StorageQuotaError("quota exceeded")
                await super().put(key, value)

        idb = _TogglePutPort()
        scope, _idb, pool, _worker, conn, ds = _make_scope_and_worker(
            "sqlite-debounce-fail-warn", idb=idb, durability="debounced", debounce_ms=20
        )

        @conn.bind_mutation(ADD_ITEM)
        def _add(db: Any, params: AddItemParams) -> ItemCount:
            db.execute("INSERT INTO items (name, qty) VALUES (?, ?)", (params.name, params.qty))
            return ItemCount(total=int(db.execute("SELECT COUNT(*) FROM items").fetchone()[0]))

        with scope:
            provide_data_source(ds)
            assert await ds.call_mutation(ADD_ITEM, AddItemParams("apple", 1)) == ItemCount(total=1)
            with warnings_mod.catch_warnings(record=True) as caught:
                warnings_mod.simplefilter("always")
                await asyncio.sleep(0.15)
            assert any(
                issubclass(w.category, RuntimeWarning) and "sqlite-debounce-fail-warn.db" in str(w.message)
                for w in caught
            )
            assert conn._persisted_gen < conn._snapshot_gen

            idb.fail_put = False
            await conn.flush()
            assert conn._persisted_gen == conn._snapshot_gen
            assert await idb.get("sqlite-debounce-fail-warn.db") is not None

        conn.close()
        pool.dispose()
        scope.dispose()

    @pytest.mark.asyncio
    async def test_concurrent_executor_p2p_writes_debounced_and_flush_durability_barrier(self) -> None:
        scope = DIScope()
        idb = FakeIndexedDBPort()
        port = InProcessWorkerPort(parent_scope=scope)
        port.register(_P2P_DB_WORKER)
        pool = _WorkerClientPool(di_scope=scope)
        scope.provide(INDEXED_DB_PORT_KEY, idb)
        scope.provide(WORKER_PORT_KEY, port)
        scope.provide(_WORKER_CLIENT_POOL_KEY, pool)

        with scope:
            ds = WorkerDataSource(_P2P_DB_WORKER, name="local", pin=True)
            provide_data_source(ds)
            async with WorkerPoolExecutor(max_workers=2, min_workers=0, idle_timeout=1.0) as executor:
                f1 = executor.submit(_executor_insert_batch, "a", 5)
                f2 = executor.submit(_executor_insert_batch, "b", 5)
                await asyncio.gather(f1, f2)

            assert (await ds.call_query(COUNT_ITEMS, EmptyParams())) == ItemCount(total=10)
            await ds.flush()

            persisted = await idb.get("p2p-items.db")
            assert persisted is not None
            assert persisted[:16] == b"SQLite format 3\x00"

        _P2P_DB_CONN.close()
        pool.dispose()
        scope.dispose()

        scope2, _idb2, pool2, _w2, conn2, ds2 = _make_scope_and_worker("sqlite-reopen", idb=idb)
        conn2._storage_key = "p2p-items.db"

        @conn2.bind_query(COUNT_ITEMS)
        def _count2(db: Any, _params: EmptyParams) -> ItemCount:
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        with scope2:
            provide_data_source(ds2)
            assert (await ds2.call_query(COUNT_ITEMS, EmptyParams())) == ItemCount(total=10)

        conn2.close()
        pool2.dispose()
        scope2.dispose()

    @pytest.mark.asyncio
    async def test_export_import_validation_and_storage_quota_error_propagation(self) -> None:
        scope1, _idb1, pool1, _w1, conn1, ds1 = _make_scope_and_worker("sqlite-export")

        @conn1.bind_mutation(ADD_ITEM)
        def _add1(db: Any, params: AddItemParams) -> ItemCount:
            db.execute("INSERT INTO items (name, qty) VALUES (?, ?)", (params.name, params.qty))
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        with scope1:
            provide_data_source(ds1)
            await ds1.call_mutation(ADD_ITEM, AddItemParams("pear", 7))
            exported = await conn1.export_bytes()
            assert exported[:16] == b"SQLite format 3\x00"

        scope2, idb2, pool2, _w2, conn2, ds2 = _make_scope_and_worker("sqlite-import")

        @conn2.bind_query(COUNT_ITEMS)
        def _count2(db: Any, _params: EmptyParams) -> ItemCount:
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        with scope2:
            provide_data_source(ds2)
            with pytest.raises(ValueError, match="SQLite format 3"):
                await conn2.import_bytes(b"not a sqlite file")
            await conn2.import_bytes(exported, persist=True)
            assert (await ds2.call_query(COUNT_ITEMS, EmptyParams())) == ItemCount(total=7)
            assert await idb2.get("sqlite-import.db") is not None

        tiny_idb = FakeIndexedDBPort(quota_bytes=16)
        scope3, _idb3, pool3, _w3, conn3, ds3 = _make_scope_and_worker("sqlite-quota", idb=tiny_idb)

        @conn3.bind_mutation(ADD_ITEM)
        def _add3(db: Any, params: AddItemParams) -> ItemCount:
            db.execute("INSERT INTO items (name, qty) VALUES (?, ?)", (params.name, params.qty))
            return ItemCount(total=1)

        with scope3:
            provide_data_source(ds3)
            with pytest.raises((StorageQuotaError, RpcError)):
                await ds3.call_mutation(ADD_ITEM, AddItemParams("fail", 1))

        for c in (conn1, conn2, conn3):
            c.close()
        for p in (pool1, pool2, pool3):
            p.dispose()
        for s in (scope1, scope2, scope3):
            s.dispose()

    @pytest.mark.asyncio
    async def test_authorizer_denies_writefile_function_and_reopen_resets_closed_and_warmup_guard(self) -> None:
        from webcompy.worker import leaf_worker_guard

        scope, _idb, pool, _worker, conn, ds = _make_scope_and_worker("sqlite-func-reopen")
        BAD_FUNC = QueryContract("sqlite.bad_func", EmptyParams, ItemCount)

        @conn.bind_query(BAD_FUNC)
        def _bad_func(db: Any, _params: EmptyParams) -> ItemCount:
            db.execute("SELECT writefile('/tmp/pwn.txt', 'x')")
            return ItemCount(total=0)

        @conn.bind_mutation(ADD_ITEM)
        def _add(db: Any, params: AddItemParams) -> ItemCount:
            db.execute("INSERT INTO items (name, qty) VALUES (?, ?)", (params.name, params.qty))
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        @conn.bind_query(COUNT_ITEMS)
        def _count(db: Any, _params: EmptyParams) -> ItemCount:
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        with scope:
            provide_data_source(ds)
            with pytest.raises(RpcError):
                await ds.call_query(BAD_FUNC, EmptyParams())

            await ds.call_mutation(ADD_ITEM, AddItemParams("reopen", 3))
            conn.close()
            assert conn._closed is True
            assert (await ds.call_query(COUNT_ITEMS, EmptyParams())) == ItemCount(total=3)
            assert conn._closed is False

            preexisting = WorkerPoolExecutor(max_workers=1)
            with (
                leaf_worker_guard("SqliteWorkerConnection"),
                pytest.raises(RuntimeError, match="SqliteWorkerConnection"),
            ):
                await preexisting.warm_up(1)
            await preexisting.shutdown()

        conn.close()
        pool.dispose()
        scope.dispose()

    @pytest.mark.asyncio
    async def test_bind_table_sync_missing_rows_rolls_back_and_debounced_flush_persists_before_close(self) -> None:
        @dataclass(frozen=True)
        class _ItemsBatch:
            items: list[str]
            cursor: str

        @dataclass(frozen=True)
        class _SyncAck:
            applied: int = 0
            cursor: str | None = None

        BAD_APPLY = MutationContract("sqlite.bad_items_apply", _ItemsBatch, _SyncAck)
        idb = FakeIndexedDBPort()
        scope, _idb, pool, _worker, conn, ds = _make_scope_and_worker("sqlite-missing-rows", idb=idb)
        conn._durability = "debounced"

        @conn.bind_mutation(ADD_ITEM)
        def _add(db: Any, params: AddItemParams) -> ItemCount:
            db.execute("INSERT INTO items (name, qty) VALUES (?, ?)", (params.name, params.qty))
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        @conn.bind_query(COUNT_ITEMS)
        def _count(db: Any, _params: EmptyParams) -> ItemCount:
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        conn.bind_table_sync(
            BAD_APPLY,
            dataset="items",
            table="items",
            columns=("name", "qty"),
            mode="replace",
            result_factory=lambda count, cursor: _SyncAck(applied=count, cursor=cursor),
        )

        with scope:
            provide_data_source(ds)
            await ds.call_mutation(ADD_ITEM, AddItemParams("seed", 5))
            with pytest.raises(RpcError):
                await ds.call_mutation(BAD_APPLY, _ItemsBatch(items=["x"], cursor="c1"))
            assert (await ds.call_query(COUNT_ITEMS, EmptyParams())) == ItemCount(total=5)
            assert await conn.get_sync_cursor("items") is None

            await ds.flush()

        conn.close()
        pool.dispose()
        scope.dispose()

        # Reopen over same IDB and verify debounced write persisted via flush() before close()
        scope2, _idb2, pool2, _w2, conn2, ds2 = _make_scope_and_worker("sqlite-missing-rows-reopen", idb=idb)
        conn2._storage_key = "sqlite-missing-rows.db"

        @conn2.bind_query(COUNT_ITEMS)
        def _count2(db: Any, _params: EmptyParams) -> ItemCount:
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        with scope2:
            provide_data_source(ds2)
            assert (await ds2.call_query(COUNT_ITEMS, EmptyParams())) == ItemCount(total=5)

        conn2.close()
        pool2.dispose()
        scope2.dispose()

    @pytest.mark.asyncio
    async def test_debounced_close_then_reopen_preserves_retained_snapshot(self) -> None:
        idb = FakeIndexedDBPort()
        scope, _idb, pool, _worker, conn, ds = _make_scope_and_worker("sqlite-reopen-debounced", idb=idb)
        conn._durability = "debounced"
        conn._debounce_ms = 60_000

        @conn.bind_mutation(ADD_ITEM)
        def _add(db: Any, params: AddItemParams) -> ItemCount:
            db.execute("INSERT INTO items (name, qty) VALUES (?, ?)", (params.name, params.qty))
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        @conn.bind_query(COUNT_ITEMS)
        def _count(db: Any, _params: EmptyParams) -> ItemCount:
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        with scope:
            provide_data_source(ds)
            await ds.call_mutation(ADD_ITEM, AddItemParams("persisted", 2))
            await ds.flush()

            await ds.call_mutation(ADD_ITEM, AddItemParams("unpersisted", 5))
            with pytest.warns(RuntimeWarning, match="unpersisted debounced writes"):
                conn.close()

            assert (await ds.call_query(COUNT_ITEMS, EmptyParams())) == ItemCount(total=7)
            await ds.flush()

        conn.close()
        pool.dispose()
        scope.dispose()

        scope2, _idb2, pool2, _w2, conn2, ds2 = _make_scope_and_worker("sqlite-reopen-debounced-verify", idb=idb)
        conn2._storage_key = "sqlite-reopen-debounced.db"

        @conn2.bind_query(COUNT_ITEMS)
        def _count2(db: Any, _params: EmptyParams) -> ItemCount:
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        with scope2:
            provide_data_source(ds2)
            assert (await ds2.call_query(COUNT_ITEMS, EmptyParams())) == ItemCount(total=7)

        conn2.close()
        pool2.dispose()
        scope2.dispose()

    def test_readonly_authorizer_denies_denied_functions_passed_in_arg2(self) -> None:
        import sqlite3

        from webcompy.data.sqlite_worker import _DENIED_READONLY_FUNCTIONS, _make_readonly_authorizer

        authorizer = _make_readonly_authorizer(sqlite3)
        for func_name in sorted(_DENIED_READONLY_FUNCTIONS):
            assert authorizer(sqlite3.SQLITE_FUNCTION, None, func_name, None, None) == sqlite3.SQLITE_DENY
            assert authorizer(sqlite3.SQLITE_FUNCTION, None, func_name.upper(), None, None) == sqlite3.SQLITE_DENY
        assert authorizer(sqlite3.SQLITE_FUNCTION, None, "abs", None, None) == sqlite3.SQLITE_OK
        assert authorizer(sqlite3.SQLITE_FUNCTION, "writefile", None, None, None) == sqlite3.SQLITE_OK
        assert authorizer(sqlite3.SQLITE_SELECT, None, None, None, None) == sqlite3.SQLITE_OK

    @pytest.mark.asyncio
    async def test_sql_string_binds_named_placeholders_with_row_factory(self) -> None:
        scope, idb, pool, _worker, conn, ds = _make_scope_and_worker("sqlite-sql-string")
        conn.bind_mutation(
            ADD_ITEM_SQL,
            "INSERT INTO items (name, qty) VALUES (:name, :qty) RETURNING qty",
            row_factory=lambda rows: ItemCount(total=sum(int(row[0]) for row in rows)),
        )
        conn.bind_query(
            COUNT_BY_NAME,
            "SELECT COUNT(*) FROM items WHERE name = :name",
            row_factory=lambda rows: ItemCount(total=int(rows[0][0])),
        )

        @conn.bind_query(COUNT_ITEMS)
        def _count(db: Any, _params: EmptyParams) -> ItemCount:
            return ItemCount(total=int(db.execute("SELECT COUNT(*) FROM items").fetchone()[0]))

        with scope:
            provide_data_source(ds)
            assert await ds.call_mutation(ADD_ITEM_SQL, AddItemParams("apple", 3)) == ItemCount(total=3)
            assert await ds.call_query(COUNT_BY_NAME, NameParams(name="apple")) == ItemCount(total=1)
            assert await ds.call_query(COUNT_BY_NAME, NameParams(name="pear")) == ItemCount(total=0)
            assert await ds.call_query(COUNT_ITEMS, EmptyParams()) == ItemCount(total=1)
            assert conn._latest_snapshot is not None
            persisted = await idb.get("sqlite-sql-string.db")
            assert persisted is not None
            assert persisted[:16] == b"SQLite format 3\x00"

        conn.close()
        pool.dispose()
        scope.dispose()

    @pytest.mark.asyncio
    async def test_reset_seed_and_import_bytes_cancel_pending_debounced_persist(self) -> None:
        from webcompy.data.testing import build_seed_bytes

        idb = FakeIndexedDBPort()
        worker_name = "sqlite-cancel-debounce"
        scope, _idb, pool, _worker, conn, ds = _make_scope_and_worker(
            worker_name, idb=idb, durability="debounced", debounce_ms=80
        )

        @conn.bind_mutation(ADD_ITEM)
        def _add(db: Any, params: AddItemParams) -> ItemCount:
            db.execute("INSERT INTO items (name, qty) VALUES (?, ?)", (params.name, params.qty))
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        @conn.bind_query(COUNT_ITEMS)
        def _count(db: Any, _params: EmptyParams) -> ItemCount:
            return ItemCount(total=int(db.execute("SELECT COALESCE(SUM(qty), 0) FROM items").fetchone()[0]))

        storage_key = f"{worker_name}.db"
        with scope:
            provide_data_source(ds)
            await ds.call_mutation(ADD_ITEM, AddItemParams("baseline", 1))
            await ds.flush()
            baseline = await idb.get(storage_key)
            assert baseline is not None

            await ds.call_mutation(ADD_ITEM, AddItemParams("pending-reset", 5))
            await conn.reset_seed(build_seed_bytes(_SCHEMA), persist=False)
            await asyncio.sleep(0.18)
            assert await idb.get(storage_key) == baseline
            assert await ds.call_query(COUNT_ITEMS, EmptyParams()) == ItemCount(total=0)

            await ds.call_mutation(ADD_ITEM, AddItemParams("pending-import", 7))
            await conn.import_bytes(baseline, persist=False)
            await asyncio.sleep(0.18)
            assert await idb.get(storage_key) == baseline
            assert await ds.call_query(COUNT_ITEMS, EmptyParams()) == ItemCount(total=1)

        conn.close()
        pool.dispose()
        scope.dispose()
