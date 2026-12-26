from typing import Any

from edge_app.contracts import (
    EmptyParams,
    SyncDeltaParams,
    apply_catalog_delta,
    edge_db_worker,
    fetch_catalog_delta,
    list_local_catalog,
)
from webcompy.aio import AsyncWrapper
from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.data import (
    ServerDataSource,
    TableSyncSpec,
    WorkerDataSource,
    provide_data_source,
    use_query,
    use_table_sync,
)
from webcompy.elements import button, h1, li, main, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import use_computed

CATALOG_SYNC_SPEC = TableSyncSpec(
    dataset="catalog",
    query=fetch_catalog_delta,
    apply_worker_mutation=apply_catalog_delta,
    mode="upsert",
    params_factory=lambda cursor: SyncDeltaParams(cursor=cursor),
    invalidates_tags=("catalog",),
)


@define_component()
def EdgeCatalogApp(_: ComponentContext[None]):
    catalog = use_query(list_local_catalog, EmptyParams(), source="local")
    sync_handle = use_table_sync(CATALOG_SYNC_SPEC, server_source="server", local_source="local", immediate=False)

    @AsyncWrapper()
    async def _on_sync(_ev: Any) -> None:
        await sync_handle.sync()

    items = use_computed(lambda: catalog.data.value.items if catalog.data.value is not None else [])

    with reactive_view() as list_view:
        list_view.set(
            ul[[li(key=item.id)[f"{item.sku}: {item.title} (${item.price_cents / 100:.2f})"] for item in items.value]]
        )

    return main[
        h1["Edge Catalog (D1 + Local SQLite)"],
        button(type="button", on_click=_on_sync, disabled=sync_handle.is_syncing)["Sync from D1"],
        list_view,
    ]


app = WebComPyApp(root_component=EdgeCatalogApp)
app.workers.register(edge_db_worker)
provide_data_source(ServerDataSource(name="server", transport="http"), name="server", app=app)
provide_data_source(WorkerDataSource(edge_db_worker, name="local", pin=True), name="local", app=app)
