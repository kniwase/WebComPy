from typing import Any

from warehouse_app.contracts import (
    WarehouseQuery,
    arrow_worker,
    stream_warehouse_arrow,
    summarize_arrow_batch,
)
from webcompy.aio import AsyncWrapper
from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html
from webcompy.signal import use_computed, use_state
from webcompy.worker import use_worker
from webcompy_data import ServerDataSource, provide_data_source, use_streaming_query


@define_component()
def WarehouseApp(_: ComponentContext[None]):
    region = use_state(lambda: "APAC")
    stream = use_streaming_query(stream_warehouse_arrow, lambda: WarehouseQuery(region=region.value))
    worker_client = use_worker(arrow_worker)
    worker_summary = use_state(lambda: "Click Summarize Latest Batch to inspect Arrow bytes in Web Worker.")

    @AsyncWrapper()
    async def _summarize_latest(_ev: Any) -> None:
        if stream.latest.value is None:
            return
        res = await summarize_arrow_batch.procedure(worker_client, stream.latest.value)
        worker_summary.value = f"Worker verified {res.total_rows} rows ({res.total_bytes:,} Arrow IPC bytes)."

    total_bytes = use_computed(lambda: sum(len(chunk.data) for chunk in stream.chunks))

    return html.MAIN(
        {},
        html.H1({}, "SPCS Warehouse Analytics (Zero-CDN)"),
        html.P(
            {}, use_computed(lambda: f"Received {len(stream.chunks)} Arrow batch(es), {total_bytes.value:,} bytes.")
        ),
        html.BUTTON({"type": "button", "@click": _summarize_latest}, "Summarize Latest Batch"),
        html.P({}, worker_summary),
    )


app = WebComPyApp(root_component=WarehouseApp)
app.workers.register(arrow_worker)
provide_data_source(ServerDataSource(transport="http"), app=app)
