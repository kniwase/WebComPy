import sys

if "." not in sys.path:
    sys.path.insert(0, ".")

from datetime import UTC, datetime
from typing import Any

from webcompy.data import SqliteWorkerConnection
from webcompy.utils import IS_WORKER
from webcompy.worker import run_worker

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
