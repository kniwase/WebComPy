from warehouse_app.contracts import BatchSummary, arrow_worker, summarize_arrow_batch
from webcompy_data import ArrowTableBytes


@arrow_worker.bind(summarize_arrow_batch.procedure)
def _summarize(arrow_batch: ArrowTableBytes) -> BatchSummary:
    return BatchSummary(
        batches=1,
        total_rows=arrow_batch.row_count or 0,
        total_bytes=len(arrow_batch.data),
    )
