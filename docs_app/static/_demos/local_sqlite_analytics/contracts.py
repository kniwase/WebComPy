from dataclasses import dataclass

from webcompy.worker import WebWorker
from webcompy_data import MutationContract, QueryContract

REGIONS = ("all", "americas", "emea", "apac")


@dataclass(frozen=True)
class EmptyParams:
    pass


@dataclass(frozen=True)
class SalesFilter:
    region: str = "all"


@dataclass(frozen=True)
class SaleRow:
    id: int
    region: str
    product: str
    amount_cents: int
    updated_at: str


@dataclass(frozen=True)
class SalesList:
    items: list[SaleRow]


@dataclass(frozen=True)
class AddSaleParams:
    region: str
    product: str
    amount_cents: int


@dataclass(frozen=True)
class BumpSaleParams:
    id: int
    delta_cents: int


@dataclass(frozen=True)
class MutationAck:
    applied: int = 0
    cursor: str | None = None


@dataclass(frozen=True)
class SyncCursorParams:
    cursor: str | None = None


@dataclass(frozen=True)
class SalesSyncBatch:
    rows: list[SaleRow]
    deleted_ids: list[int]
    cursor: str | None = None


@dataclass(frozen=True)
class RegionAggregate:
    region: str
    order_count: int
    total_cents: int


@dataclass(frozen=True)
class DbSnapshotBytes:
    data: bytes


list_sales = QueryContract("demo.sales.list", SalesFilter, SalesList, tags=("sales",))
add_sale = MutationContract("demo.sales.add", AddSaleParams, MutationAck, invalidates_tags=("sales",))
bump_sale = MutationContract("demo.sales.bump", BumpSaleParams, MutationAck, invalidates_tags=("sales",))
region_summary = QueryContract("demo.sales.region_summary", SalesFilter, RegionAggregate, tags=("sales",))

export_db = QueryContract("demo.sales.export_db", EmptyParams, DbSnapshotBytes)
import_db = MutationContract("demo.sales.import_db", DbSnapshotBytes, MutationAck, invalidates_tags=("sales",))

server_replace_sales = QueryContract("demo.server.replace_sales", SyncCursorParams, SalesSyncBatch)
server_delta_sales = QueryContract("demo.server.delta_sales", SyncCursorParams, SalesSyncBatch)
apply_replace_sales = MutationContract("demo.local.apply_replace_sales", SalesSyncBatch, MutationAck)
apply_upsert_sales = MutationContract("demo.local.apply_upsert_sales", SalesSyncBatch, MutationAck)

sales_db_worker = WebWorker(
    "sales-db",
    script="/_demos/local_sqlite_analytics/db_worker.py",
    config={"packages": ["sqlite3"], "interpreter": None, "lockFileURL": None},
)
