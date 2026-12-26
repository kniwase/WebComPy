from dataclasses import dataclass

from webcompy.data import MutationContract, QueryContract
from webcompy.worker import WebWorker


@dataclass(frozen=True)
class EmptyParams:
    pass


@dataclass(frozen=True)
class CatalogItem:
    id: int
    sku: str
    title: str
    price_cents: int


@dataclass(frozen=True)
class CatalogList:
    items: list[CatalogItem]


@dataclass(frozen=True)
class SyncDeltaParams:
    cursor: str | None = None


@dataclass(frozen=True)
class SyncDeltaBatch:
    rows: list[CatalogItem]
    deleted_ids: list[int]
    cursor: str | None = None


@dataclass(frozen=True)
class SyncAck:
    applied: int = 0
    cursor: str | None = None


fetch_catalog_delta = QueryContract("d1.catalog.delta", SyncDeltaParams, SyncDeltaBatch)
apply_catalog_delta = MutationContract("local.catalog.apply", SyncDeltaBatch, SyncAck)
list_local_catalog = QueryContract("local.catalog.list", EmptyParams, CatalogList, tags=("catalog",))

edge_db_worker = WebWorker("edge-db", entrypoint="edge_app.db_worker:edge_db_worker")
