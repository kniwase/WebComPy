---
title: Local SQLite Worker & Table Sync
description: Run a browser-resident Single-Writer SQLite database via SqliteWorkerConnection with read-only authorizer guards, IndexedDB durability and flush barriers, WorkerPoolExecutor P2P pinning, TableSyncSpec delta sync, and SqliteTestHarness resets.
---

# Local SQLite Worker & Table Sync

`SqliteWorkerConnection` runs a real SQLite 3 database inside a dedicated PyScript `WebWorker` with zero server round trips for local queries, offline-first edits, and client-side analytics. All SQL stays encapsulated inside the worker behind typed `QueryContract` and `MutationContract` endpoints, snapshots persist into `IndexedDBPort` with synchronous `COMMIT`-turn serialization, and `TableSyncSpec` / `use_table_sync()` synchronize server datasets atomically via `replace` or watermark `upsert`.

## When to use

- **Offline-capable or high-frequency relational UIs** — query thousands of local rows with joins, indexes, and aggregations in milliseconds without server round trips.
- **Single-Writer SQLite shared across main thread & compute pools** — combine root `WorkerDataSource(db_worker, pin=True)` with `WorkerPoolExecutor` tasks calling `inject_worker_peer(db_worker, shared=True)` over P2P `MessageChannel`s.
- **Atomic server-to-client dataset replication** — pull full snapshots (`mode="replace"`) or watermark delta batches with tombstones (`mode="upsert"`) into local SQLite.
- **When simple key-value state suffices** — use [Storage](/documents/basic/storage) (`use_indexed_db` / `use_local_storage`) or [Data Contracts & SWR Cache](/documents/advanced/data-contracts-and-cache) (`IndexedDBCachePersistence`) instead.

## Setup

Define pure-Python contracts in a shared module, bind SQL handlers onto `SqliteWorkerConnection` in your worker module, and register `db_worker` on `WebComPyApp` with root `WorkerDataSource` pinning:

```python
# my_app/db_contracts.py — pure-Python shared contracts
from dataclasses import dataclass

from webcompy.worker import WebWorker
from webcompy_data import MutationContract, QueryContract


@dataclass(frozen=True)
class RegionFilter:
    region: str = "all"


@dataclass(frozen=True)
class SaleRow:
    id: int
    region: str
    total_cents: int


@dataclass(frozen=True)
class SaleList:
    items: list[SaleRow]


@dataclass(frozen=True)
class AddSaleParams:
    id: int
    region: str
    total_cents: int


@dataclass(frozen=True)
class MutationAck:
    applied: int = 0
    cursor: str | None = None


list_sales = QueryContract("sales.list", RegionFilter, SaleList, tags=("sales",))
add_sale = MutationContract("sales.add", AddSaleParams, MutationAck, invalidates_tags=("sales",))

db_worker = WebWorker(
    "sales-db",
    entrypoint="my_app.db_worker:db_worker",
)
```

In `db_worker.py`, `SqliteWorkerConnection` imports `sqlite3` lazily inside the worker, restores any persisted snapshot from `IndexedDBPort` before running `schema_sql`, and binds typed handlers:

```python
# my_app/db_worker.py — runs only inside the Pyodide Web Worker
from typing import Any

from webcompy_data import SqliteWorkerConnection

from my_app.db_contracts import AddSaleParams, MutationAck, RegionFilter, SaleList, SaleRow, add_sale, db_worker, list_sales

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY,
    region TEXT NOT NULL,
    total_cents INTEGER NOT NULL
);
"""

db_conn = SqliteWorkerConnection(
    db_worker,
    storage_key="my-app-sales.db",
    schema_sql=SCHEMA_SQL,
    durability="debounced",
    debounce_ms=250,
)


@db_conn.bind_query(list_sales)
def _list_sales(conn: Any, params: RegionFilter) -> SaleList:
    if params.region == "all":
        rows = conn.execute("SELECT id, region, total_cents FROM sales ORDER BY id").fetchall()
    else:
        rows = conn.execute(
            "SELECT id, region, total_cents FROM sales WHERE region = ? ORDER BY id",
            (params.region,),
        ).fetchall()
    return SaleList(items=[SaleRow(int(r[0]), str(r[1]), int(r[2])) for r in rows])


@db_conn.bind_mutation(add_sale)
def _add_sale(conn: Any, params: AddSaleParams) -> MutationAck:
    conn.execute(
        "INSERT INTO sales (id, region, total_cents) VALUES (?, ?, ?)",
        (params.id, params.region, params.total_cents),
    )
    return MutationAck(applied=1)
```

Pin `WorkerDataSource(db_worker, pin=True)` on the root `WebComPyApp` so the shared Single-Writer worker stays alive for the `RenderContext` lifetime:

```python
# my_app/app.py
from webcompy.app import WebComPyApp
from webcompy_data import ServerDataSource, WorkerDataSource, provide_data_source

from my_app.db_contracts import db_worker

app = WebComPyApp(root_component=Root)
app.workers.register(db_worker)
provide_data_source(ServerDataSource(name="server", transport="http"), name="server", app=app)
provide_data_source(WorkerDataSource(db_worker, name="local", pin=True), name="local", app=app)
```

PyScript's standard library (`python_stdlib.zip` in PyScript `2026.7.3` / Pyodide `314.0.3`) already bundles `sqlite3`, so your SQLite worker needs zero extra PyPI or `micropip` packages and runs cleanly even with `wasm_serving="local"` or `standalone=True`. (On older Pyodide runtimes where `sqlite3` was unvendored from stdlib, pass `config={"packages": ["sqlite3"], "interpreter": None, "lockFileURL": None}` on `WebWorker`.)

## Recipes

### 1. Three-layer SQLite read-only & DAG isolation

`SqliteWorkerConnection` enforces three independent safeguards:

1. **Worker-isolated SQL & zero raw-SQL RPC**: Only typed `QueryContract` / `MutationContract` handlers bind onto `worker.rpc`.
2. **Engine-level read-only authorizer**: Every `bind_query()` call enables `PRAGMA query_only = ON` and installs a `sqlite3` `set_authorizer` callback inside `_conn_lock` that denies `INSERT`, `UPDATE`, `DELETE`, `CREATE`, `DROP`, `ALTER`, `ATTACH`, `DETACH`, `VACUUM`, `REINDEX`, write pragmas, and dangerous functions (`load_extension`, `fts3_tokenizer`, `readfile`, `writefile`, `edit`) before restoring normal state in `finally:`.
3. **Leaf-Worker DAG rule**: Both `bind_query` and `bind_mutation` execute inside `leaf_worker_guard("SqliteWorkerConnection")`, rejecting nested `WorkerPoolExecutor` or `use_worker_executor()` calls inside SQLite handlers with `RuntimeError` so worker-pool deadlock cycles are impossible.

### 2. Root `shared=True` Pinning & `WorkerPoolExecutor` P2P aggregation

When ephemeral `WorkerPoolExecutor` tasks need to read or write the local database, call `inject_worker_peer(db_worker, shared=True)` inside the top-level pool function (which connects directly over a P2P `MessageChannel`, avoiding main-thread binary relays):

```python
# my_app/compute_tasks.py — runs in "__webcompy_executor__" pool workers
from webcompy.worker import inject_worker_peer

from my_app.db_contracts import RegionFilter, db_worker, list_sales


async def sum_region_cents(region: str) -> int:
    peer = inject_worker_peer(db_worker, shared=True)
    res = await list_sales.procedure(peer, RegionFilter(region=region))
    return sum(item.total_cents for item in res.items)
```

Because `provide_data_source(WorkerDataSource(db_worker, pin=True), app=app)` holds a `RenderContext`-lifetime pinned lease (`refs >= 1`) on `_WorkerClientPool`, calling `executor.shutdown()`, hitting `idle_timeout`, or cancelling a task with `cancel(force=True)` never terminates `db_worker` collaterally.

### 3. Two-tier durability (`immediate` / `debounced`), `COMMIT`-turn snapshots & `flush()`

All queries, mutations, imports, and resets acquire an `asyncio.Lock` (`_conn_lock`) so connection-global authorizer toggles and `BEGIN IMMEDIATE ... COMMIT` transactions never interleave across `await` boundaries. On `COMMIT`, `SqliteWorkerConnection` captures `conn.serialize()` (or temp-file `backup()`) **synchronously before releasing `_conn_lock`**, then persists to `IndexedDBPort`:

- `durability="immediate"` (default): awaits coalesced `IndexedDBPort.put()` before returning from the mutation.
- `durability="debounced"`: returns immediately after `COMMIT` + synchronous in-memory snapshot and schedules persistence after `debounce_ms` (coalescing bursts). Call `await local_source.flush()` (or `await db_conn.flush()`) as a durability barrier before critical checkpoints or page navigation:

```python
local_src = inject_data_source("local")
await local_src.call_mutation(add_sale, AddSaleParams(id=10, region="eu", total_cents=4900))
await local_src.flush()  # cancels debounce timer and awaits full IndexedDB persistence
```

### 4. Atomic `TableSyncSpec` (`replace` & watermark `upsert`)

Bind a sync receiver on `SqliteWorkerConnection` with `bind_table_sync()` and drive synchronization from a component via `use_table_sync()` (or `SyncEngine`):

```python
# In db_contracts.py
@dataclass(frozen=True)
class SyncRequest:
    cursor: str | None = None


@dataclass(frozen=True)
class SalesSyncBatch:
    rows: list[SaleRow]
    deleted_ids: list[int]
    cursor: str | None = None


fetch_sales_delta = QueryContract("server.sales_delta", SyncRequest, SalesSyncBatch)
apply_sales_sync = MutationContract("local.apply_sales_sync", SalesSyncBatch, MutationAck)
```

```python
# In db_worker.py
db_conn.bind_table_sync(
    apply_sales_sync,
    dataset="sales",
    table="sales",
    columns=("id", "region", "total_cents"),
    mode="upsert",
    primary_key="id",
    result_factory=lambda count, cursor: MutationAck(applied=count, cursor=cursor),
)
```

```python
# In a component
sync_handle = use_table_sync(
    TableSyncSpec(
        dataset="sales",
        query=fetch_sales_delta,
        apply_worker_mutation=apply_sales_sync,
        mode="upsert",
        params_factory=lambda cursor: SyncRequest(cursor=cursor),
        invalidates_tags=("sales",),
    ),
    server_source="server",
    local_source="local",
    immediate=False,
)
# Trigger sync: await sync_handle.sync()
```

- `mode="replace"` deletes existing rows and inserts the fetched rows inside a single `BEGIN IMMEDIATE ... COMMIT` transaction.
- `mode="upsert"` reads the persisted cursor from `_webcompy_sync_meta(dataset, cursor, synced_at)`, applies `ON CONFLICT(primary_key) DO UPDATE` rows, deletes `deleted_ids` tombstones, and updates `_webcompy_sync_meta` atomically — rolling back both rows and cursor if any step fails, then calling `await local_source.flush()` and invalidating `invalidates_tags` in `ClientQueryCache`.

### 5. Export and import `.db` snapshots with `webcompy.files`

`export_bytes()` returns a clean SQLite 3 byte image for [`download_bytes()`](/documents/basic/files-and-blobs), while `import_bytes(data)` validates the 16-byte `"SQLite format 3\x00"` header and runs `PRAGMA quick_check(1)` on a temporary connection before touching live state or persisting to `IndexedDBPort`:

```python
from webcompy.files import download_bytes

# Inside a worker RPC handler:
raw_db = await db_conn.export_bytes()
# On the main thread:
download_bytes(raw_db, filename="sales-snapshot.db", mime_type="application/x-sqlite3")
```

## Testing

WebComPy structures data-layer testing across four complementary layers:

1. **Layer 1 (Server unit)** — `FakeConnection` / `InMemorySQLiteConnection` from `webcompy_data_server.testing`.
2. **Layer 2 (Server ASGI + `WCPB`)** — `create_test_data_plugin()` + `test_rpc_context()` + `httpx.AsyncClient(ASGITransport)`.
3. **Layer 3 (Client component unit)** — `TestRenderer` + `FakeQueryClient` (no workers), or `TestRenderer` + `InProcessWorkerPort(parent_scope=..., shared=True)` + `FakeIndexedDBPort` executing real `SqliteWorkerConnection` handlers in CPython.
4. **Layer 4 (Playwright E2E with `<1ms` resets)** — `SqliteTestHarness` + `build_seed_bytes()` pre-build a binary seed image once per session and reset live SQLite worker state in `<1ms` between stateful tests via `deserialize()`, plus `dump_to()` for inspecting failing `.db` artifacts with the `sqlite3` CLI:

```python
from webcompy_data.testing import SqliteTestHarness, build_seed_bytes

SEED_BYTES = build_seed_bytes(
    SCHEMA_SQL,
    lambda conn: conn.execute("INSERT INTO sales (id, region, total_cents) VALUES (1, 'jp', 1000)"),
)

harness = SqliteTestHarness(local_source, SEED_BYTES)
# Between tests:
await harness.reset()
# On failure:
await harness.dump_to(".tmp/failed-test.db")
```

## Behavior notes

- **No-op `IndexedDBPort` during SSR/unit tests**: When `IndexedDBPort` is absent or `noop=True`, `SqliteWorkerConnection` operates purely in memory without failing and executes `schema_sql` cleanly.
- **`reset_seed()` and `import_bytes()` bypass stale debounce timers**: Both methods cancel any pending debounce task before probing and restoring the image so an earlier write cannot overwrite the reset database.
- **Read-only authorizer restores in `finally:`**: Even when a `bind_query` raises `sqlite3.DatabaseError` (`not authorized`), `set_authorizer(None)` and `PRAGMA query_only = OFF` always run before releasing `_conn_lock`.

## Pitfalls

- **Standard-library `sqlite3` inside PyScript**: `SqliteWorkerConnection` imports `sqlite3` lazily inside the worker. PyScript's `python_stdlib.zip` already includes `sqlite3` with zero `micropip` packages required (older unvendored Pyodide releases require `WebWorker(..., config={"packages": ["sqlite3"]})`).
- **Spawning `WorkerPoolExecutor` inside a `SqliteWorkerConnection` handler**: Triggering `use_worker_executor()` or `WorkerPoolExecutor` inside `bind_query` / `bind_mutation` hits `leaf_worker_guard` and raises `RuntimeError`. Run pool orchestration from the main thread / App Worker and let pool tasks call `inject_worker_peer(db_worker, shared=True)`.
- **Using `WorkerPoolExecutor.shutdown()` without root `WorkerDataSource(pin=True)`**: Without a root pinned lease, shutting down an executor pool or hitting `idle_timeout` after P2P calls can drop the shared worker reference count to `0` and terminate the SQLite worker.
- **Closing `SqliteWorkerConnection` with unpersisted debounced writes**: Calling `db_conn.close()` before `await db_conn.flush()` emits a `RuntimeWarning` and leaves the newest debounced snapshot unpersisted in `IndexedDBPort`.

## Next steps

- Interact with a live browser `SqliteWorkerConnection` + `WorkerPoolExecutor` + `TableSyncSpec` demo in [Local SQLite & Parallel Analytics](/documents/examples/local-sqlite-analytics).
- Revisit contracts, SWR caching, and L2 `IndexedDBCachePersistence` in [Data Contracts & SWR Cache](/documents/advanced/data-contracts-and-cache).
- Configure server connectors and `connections.toml` secrets in [Database Connections](/documents/server/database-connections).
- Review testing tiers and headless worker doubles in [Testing](/documents/server/testing).
- Review worker P2P channels and `WorkerPoolExecutor` internals in [Web Workers](/documents/advanced/web-workers) and storage fundamentals in [Storage](/documents/basic/storage) and [Persistence Patterns](/documents/advanced/persistence-patterns).
- Full API: [Data Packages API](/documents/api/data-packages).
