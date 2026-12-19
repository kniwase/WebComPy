---
title: Local SQLite & Parallel Analytics
description: Live browser showcase executing SqliteWorkerConnection with IndexedDB persistence, simulated TableSyncSpec replace and watermark upsert sync, WorkerPoolExecutor P2P aggregation, and .db snapshot export/import on static hosting.
---

# Local SQLite & Parallel Analytics

This live showcase runs a full relational SQLite 3 database inside a background PyScript Web Worker (`SqliteWorkerConnection`), persists snapshots to `IndexedDBPort`, synchronizes simulated server batches via `TableSyncSpec`, dispatches parallel aggregations across `WorkerPoolExecutor` via `inject_worker_peer()`, and exports/imports `.db` binary files — entirely inside the browser on static hosting with zero backend database server.

## What this demonstrates

- **Single-Writer `SqliteWorkerConnection` + `IndexedDBPort` durability**: Writes run inside `BEGIN IMMEDIATE ... COMMIT` transactions with `durability="debounced"`, synchronous `COMMIT`-turn snapshots, and explicit `await local_src.flush()` durability barriers. Reload the page after adding rows or syncing — your data survives via IndexedDB (`storage_key="wcp-demo-sales-v1"`).
- **Atomic `TableSyncSpec` (`replace` & watermark `upsert`)**: Click **Sync Seed (Replace)** to populate baseline rows, then **Apply Delta Batch (Upsert)** to apply updates, tombstones, and `_webcompy_sync_meta` watermark cursor advancement in a single atomic transaction while active `use_query()` hooks refresh via `invalidates_tags=("sales",)`.
- **Root `shared=True` Pinning + `WorkerPoolExecutor` P2P aggregation**: `provide_data_source(WorkerDataSource(sales_db_worker, name="local", pin=True), app=app)` holds a context-lifetime lease on the SQLite worker while **Run Parallel Aggregation** fans three regional summary queries across `WorkerPoolExecutor` workers communicating with `sales_db_worker` over direct `MessageChannel`s (`inject_worker_peer(sales_db_worker, shared=True)`).
- **Zero-Base64 `.db` snapshot export & validated import**: **Export .db** streams raw SQLite 3 bytes to `download_bytes()`, and **Import .db** validates the 16-byte `"SQLite format 3\x00"` header and `PRAGMA quick_check(1)` before replacing live state.

## How it works

The demo runs inside an isolated iframe (`docs_app/static/_demos/local_sqlite_analytics/`), keeping the parent `docs_app` shell free of `sqlite3` or user-registered workers:

- `contracts.py`: Pure-Python `QueryContract` / `MutationContract` definitions and `WebWorker("sales-db", script=..., config={"packages": ["sqlite3"], ...})`.
- `db_worker.py`: Binds read-only `bind_query` (`set_authorizer` + `PRAGMA query_only = ON`), transactional `bind_mutation`, `bind_table_sync`, and `export_bytes()` / `import_bytes()` handlers inside the worker.
- `compute_tasks.py`: Top-level `aggregate_region_via_peer(region)` function submitted to `use_worker_executor()`.
- `app.py`: Wires `MockServerSalesSource` (`name="server"`), `WorkerDataSource(sales_db_worker, name="local", pin=True)`, and the reactive UI.

Complete `db_worker.py`:

```python
import sys

if "." not in sys.path:
    sys.path.insert(0, ".")

from datetime import UTC, datetime
from typing import Any

from webcompy.utils import IS_WORKER
from webcompy.worker import run_worker
from webcompy_data import SqliteWorkerConnection

try:
    from local_sqlite_analytics.contracts import (
        AddSaleParams,
        BumpSaleParams,
        DbSnapshotBytes,
        EmptyParams,
        MutationAck,
        RegionAggregate,
        SaleRow,
        SalesFilter,
        SalesList,
        add_sale,
        apply_replace_sales,
        apply_upsert_sales,
        bump_sale,
        export_db,
        import_db,
        list_sales,
        region_summary,
        sales_db_worker,
    )
except ImportError:
    from static._demos.local_sqlite_analytics.contracts import (  # type: ignore[import-not-found]
        AddSaleParams,
        BumpSaleParams,
        DbSnapshotBytes,
        EmptyParams,
        MutationAck,
        RegionAggregate,
        SaleRow,
        SalesFilter,
        SalesList,
        add_sale,
        apply_replace_sales,
        apply_upsert_sales,
        bump_sale,
        export_db,
        import_db,
        list_sales,
        region_summary,
        sales_db_worker,
    )

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    region TEXT NOT NULL,
    product TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);
"""

sales_db_conn = SqliteWorkerConnection(
    sales_db_worker,
    storage_key="wcp-demo-sales-v1",
    schema_sql=SCHEMA_SQL,
    durability="debounced",
    debounce_ms=200,
)


@sales_db_conn.bind_query(list_sales)
def _list_sales(conn: Any, params: SalesFilter) -> SalesList:
    if params.region == "all":
        rows = conn.execute("SELECT id, region, product, amount_cents, updated_at FROM sales ORDER BY id").fetchall()
    else:
        rows = conn.execute(
            "SELECT id, region, product, amount_cents, updated_at FROM sales WHERE region = ? ORDER BY id",
            (params.region,),
        ).fetchall()
    return SalesList(
        items=[
            SaleRow(
                id=int(r[0]),
                region=str(r[1]),
                product=str(r[2]),
                amount_cents=int(r[3]),
                updated_at=str(r[4]),
            )
            for r in rows
        ]
    )


@sales_db_conn.bind_query(region_summary)
def _region_summary(conn: Any, params: SalesFilter) -> RegionAggregate:
    if params.region == "all":
        row = conn.execute("SELECT COUNT(*), COALESCE(SUM(amount_cents), 0) FROM sales").fetchone()
    else:
        row = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(amount_cents), 0) FROM sales WHERE region = ?",
            (params.region,),
        ).fetchone()
    return RegionAggregate(
        region=params.region,
        order_count=int(row[0]) if row else 0,
        total_cents=int(row[1]) if row else 0,
    )


@sales_db_conn.bind_mutation(add_sale)
def _add_sale(conn: Any, params: AddSaleParams) -> MutationAck:
    now = datetime.now(UTC).strftime("%H:%M:%S")
    conn.execute(
        "INSERT INTO sales (region, product, amount_cents, updated_at) VALUES (?, ?, ?, ?)",
        (params.region, params.product, params.amount_cents, now),
    )
    return MutationAck(applied=1)


@sales_db_conn.bind_mutation(bump_sale)
def _bump_sale(conn: Any, params: BumpSaleParams) -> MutationAck:
    now = datetime.now(UTC).strftime("%H:%M:%S")
    cur = conn.execute(
        "UPDATE sales SET amount_cents = amount_cents + ?, updated_at = ? WHERE id = ?",
        (params.delta_cents, now, params.id),
    )
    return MutationAck(applied=int(cur.rowcount))


sales_db_conn.bind_table_sync(
    apply_replace_sales,
    dataset="sales",
    table="sales",
    columns=("id", "region", "product", "amount_cents", "updated_at"),
    mode="replace",
    primary_key="id",
    result_factory=lambda count, cursor: MutationAck(applied=count, cursor=cursor),
)

sales_db_conn.bind_table_sync(
    apply_upsert_sales,
    dataset="sales",
    table="sales",
    columns=("id", "region", "product", "amount_cents", "updated_at"),
    mode="upsert",
    primary_key="id",
    result_factory=lambda count, cursor: MutationAck(applied=count, cursor=cursor),
)


@sales_db_worker.bind(export_db.procedure)
async def _export_db(_params: EmptyParams) -> DbSnapshotBytes:
    return DbSnapshotBytes(data=await sales_db_conn.export_bytes())


@sales_db_worker.bind(import_db.procedure)
async def _import_db(params: DbSnapshotBytes) -> MutationAck:
    await sales_db_conn.import_bytes(params.data, persist=True)
    return MutationAck(applied=1)


if IS_WORKER:
    run_worker(sales_db_worker)
```

## Production CLI & `WorkerBuildConfig` wiring

In a CLI-built application, replace `script=` with `entrypoint=` and declare `"sqlite3"` in `WebComPyBuildConfig.workers` so the main bundle stays fast and `sqlite3` resolves properly even under `wasm_serving="local"` or `standalone=True`:

```python
# my_app/contracts.py
sales_db_worker = WebWorker("sales-db", entrypoint="my_app.db_worker:sales_db_worker")

# my_app/webcompy_config.py
import my_app.app as app_module
from webcompy_cli.config import WebComPyBuildConfig, WorkerBuildConfig

config = WebComPyBuildConfig(
    app_module,
    dependencies=["webcompy-data"],
    workers={"sales-db": WorkerBuildConfig(dependencies=["sqlite3"])},
)
```

## Next steps

- Learn the full `SqliteWorkerConnection`, P2P Pinning, durability, and `SqliteTestHarness` model in [Local SQLite Worker & Table Sync](/documents/advanced/local-sqlite-and-sync).
- Explore `QueryContract`, `ClientQueryCache`, and `IndexedDBCachePersistence` in [Data Contracts & SWR Cache](/documents/advanced/data-contracts-and-cache).
- Connect real server databases with `DataServerPlugin`, `DBAPIConnection`, and `AsyncClientConnection` in [Database Connections](/documents/server/database-connections).
- Review production blueprints in [Deployment Templates](/documents/server/deployment-templates).
- Full API: [Data Packages API](/documents/api/data-packages).
