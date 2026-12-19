from dataclasses import dataclass

from webcompy.worker import WebWorker
from webcompy_data import ArrowTableBytes, QueryContract, StreamingQueryContract


@dataclass(frozen=True)
class WarehouseQuery:
    region: str = "APAC"


@dataclass(frozen=True)
class BatchSummary:
    batches: int
    total_rows: int
    total_bytes: int


stream_warehouse_arrow = StreamingQueryContract(
    "warehouse.stream_arrow",
    WarehouseQuery,
    ArrowTableBytes,
    tags=("warehouse",),
)

summarize_arrow_batch = QueryContract(
    "warehouse.summarize_batch",
    ArrowTableBytes,
    BatchSummary,
)

arrow_worker = WebWorker("arrow-calc", entrypoint="warehouse_app.analytics_worker:arrow_worker")
