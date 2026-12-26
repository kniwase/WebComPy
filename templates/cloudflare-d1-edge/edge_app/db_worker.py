from typing import Any

from edge_app.contracts import (
    CatalogItem,
    CatalogList,
    EmptyParams,
    SyncAck,
    apply_catalog_delta,
    edge_db_worker,
    list_local_catalog,
)
from webcompy.data import SqliteWorkerConnection

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS catalog (
    id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL,
    title TEXT NOT NULL,
    price_cents INTEGER NOT NULL
);
"""

edge_db_conn = SqliteWorkerConnection(
    edge_db_worker,
    storage_key="edge-catalog-v1",
    schema_sql=SCHEMA_SQL,
    durability="debounced",
)


@edge_db_conn.bind_query(list_local_catalog)
def _list_local(conn: Any, _params: EmptyParams) -> CatalogList:
    rows = conn.execute("SELECT id, sku, title, price_cents FROM catalog ORDER BY id").fetchall()
    return CatalogList(
        items=[CatalogItem(id=int(r[0]), sku=str(r[1]), title=str(r[2]), price_cents=int(r[3])) for r in rows]
    )


edge_db_conn.bind_table_sync(
    apply_catalog_delta,
    dataset="catalog",
    table="catalog",
    columns=("id", "sku", "title", "price_cents"),
    mode="upsert",
    primary_key="id",
    result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
)
