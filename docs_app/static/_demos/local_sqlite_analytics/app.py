from typing import Any

from webcompy.aio import AsyncWrapper
from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.elements import DOMEvent, html, repeat, switch
from webcompy.files import download_bytes, extract_files
from webcompy.rpc import RpcStream
from webcompy.signal import use_computed, use_state
from webcompy.worker import as_completed, use_worker_executor
from webcompy_data import (
    DataSource,
    MutationContract,
    QueryContract,
    StreamingQueryContract,
    SyncEngine,
    TableSyncSpec,
    WorkerDataSource,
    get_query_cache,
    inject_data_source,
    provide_data_source,
    use_mutation,
    use_query,
)

try:
    from local_sqlite_analytics.compute_tasks import aggregate_region_via_peer
    from local_sqlite_analytics.contracts import (
        REGIONS,
        AddSaleParams,
        BumpSaleParams,
        DbSnapshotBytes,
        EmptyParams,
        RegionAggregate,
        SaleRow,
        SalesFilter,
        SalesSyncBatch,
        SyncCursorParams,
        add_sale,
        apply_replace_sales,
        apply_upsert_sales,
        bump_sale,
        export_db,
        import_db,
        list_sales,
        sales_db_worker,
        server_delta_sales,
        server_replace_sales,
    )
except ImportError:
    from static._demos.local_sqlite_analytics.compute_tasks import (  # type: ignore[import-not-found]
        aggregate_region_via_peer,
    )
    from static._demos.local_sqlite_analytics.contracts import (  # type: ignore[import-not-found]
        REGIONS,
        AddSaleParams,
        BumpSaleParams,
        DbSnapshotBytes,
        EmptyParams,
        RegionAggregate,
        SaleRow,
        SalesFilter,
        SalesSyncBatch,
        SyncCursorParams,
        add_sale,
        apply_replace_sales,
        apply_upsert_sales,
        bump_sale,
        export_db,
        import_db,
        list_sales,
        sales_db_worker,
        server_delta_sales,
        server_replace_sales,
    )


class MockServerSalesSource(DataSource):
    def __init__(self) -> None:
        super().__init__(name="server")
        self._delta_step = 0

    async def call_query(self, contract: QueryContract[Any, Any], params: Any) -> Any:
        if contract.name == server_replace_sales.name:
            return SalesSyncBatch(
                rows=[
                    SaleRow(1, "americas", "Cloud Edge Pro", 12500, "09:00:00"),
                    SaleRow(2, "emea", "SQLite Sync Pack", 8400, "09:05:00"),
                    SaleRow(3, "apac", "WCPB Streamer", 15900, "09:10:00"),
                    SaleRow(4, "americas", "Telemetry Kit", 6200, "09:15:00"),
                ],
                deleted_ids=[],
                cursor="c1",
            )
        if contract.name == server_delta_sales.name:
            self._delta_step += 1
            if self._delta_step % 2 == 1:
                return SalesSyncBatch(
                    rows=[
                        SaleRow(2, "emea", "SQLite Sync Pack", 9600, "10:00:00"),
                        SaleRow(5, "apac", "Worker Pool Add-on", 11200, "10:00:00"),
                    ],
                    deleted_ids=[4],
                    cursor=f"c{self._delta_step + 1}",
                )
            return SalesSyncBatch(
                rows=[
                    SaleRow(4, "americas", "Telemetry Kit v2", 7800, "10:30:00"),
                ],
                deleted_ids=[],
                cursor=f"c{self._delta_step + 1}",
            )
        raise KeyError(f"Unsupported mock server query: {contract.name}")

    async def call_mutation(self, contract: MutationContract[Any, Any], params: Any) -> Any:
        raise NotImplementedError("Mock server is read-only for sync demos")

    def stream_query(self, contract: StreamingQueryContract[Any, Any], params: Any) -> RpcStream[Any]:
        raise NotImplementedError("Mock server does not stream")


REPLACE_SPEC = TableSyncSpec(
    dataset="sales",
    query=server_replace_sales,
    apply_worker_mutation=apply_replace_sales,
    mode="replace",
    params_factory=lambda cursor: SyncCursorParams(cursor=cursor),
    invalidates_tags=("sales",),
)

UPSERT_SPEC = TableSyncSpec(
    dataset="sales",
    query=server_delta_sales,
    apply_worker_mutation=apply_upsert_sales,
    mode="upsert",
    params_factory=lambda cursor: SyncCursorParams(cursor=cursor),
    invalidates_tags=("sales",),
)


def _format_usd(cents: int) -> str:
    return f"${cents / 100:,.2f}"


@define_component()
def LocalSqliteAnalyticsDemo(_: ComponentContext[None]):
    selected_region = use_state(lambda: "all")
    new_region = use_state(lambda: "americas")
    new_product = use_state(lambda: "Analytics Pack")
    new_amount = use_state(lambda: "75")

    local_src = inject_data_source("local")
    server_src = inject_data_source("server")
    sync_engine = SyncEngine(server_source=server_src, local_source=local_src, cache=get_query_cache())
    sales_q = use_query(list_sales, lambda: SalesFilter(region=selected_region.value), source="local")
    add_mut = use_mutation(add_sale, source="local")
    bump_mut = use_mutation(bump_sale, source="local")
    import_mut = use_mutation(import_db, source="local")

    executor = use_worker_executor(max_workers=2, min_workers=0, idle_timeout=30.0)
    aggregates = use_state(lambda: [])
    agg_status = use_state(lambda: "Run parallel P2P aggregation to query regional totals via WorkerPoolExecutor.")
    durability_status = use_state(lambda: "Ready (durability='debounced' + flush barrier).")

    @AsyncWrapper()
    async def _on_replace_sync(_ev: Any) -> None:
        res = await sync_engine.sync(REPLACE_SPEC)
        durability_status.value = (
            f"Replaced snapshot ({res.batches_applied} batch, cursor={res.cursor or 'none'}) & flushed to IndexedDB."
        )

    @AsyncWrapper()
    async def _on_upsert_sync(_ev: Any) -> None:
        res = await sync_engine.sync(UPSERT_SPEC)
        durability_status.value = f"Applied delta upsert (cursor={res.cursor or 'none'}) & flushed to IndexedDB."

    @AsyncWrapper()
    async def _on_add_row(_ev: Any) -> None:
        raw_product = new_product.value.strip() or "Custom License"
        try:
            dollars = float(new_amount.value.strip() or "49.00")
        except ValueError:
            dollars = 49.0
        cents = max(100, round(dollars * 100))
        await add_mut.mutate(AddSaleParams(region=new_region.value, product=raw_product, amount_cents=cents))
        await local_src.flush()
        durability_status.value = f"Inserted '{raw_product}' and flushed to IndexedDB."

    @AsyncWrapper()
    async def _on_bump_row(row_id: int) -> None:
        await bump_mut.mutate(BumpSaleParams(id=row_id, delta_cents=1000))
        await local_src.flush()
        durability_status.value = f"Updated row #{row_id} (+$10.00) and flushed to IndexedDB."

    @AsyncWrapper()
    async def _on_parallel_agg(_ev: Any) -> None:
        agg_status.value = "Running 3 regional queries in parallel via WorkerPoolExecutor P2P channels..."
        targets = ("americas", "emea", "apac")
        futures = [executor.submit(aggregate_region_via_peer, region) for region in targets]
        results: list[RegionAggregate] = [await fut async for fut in as_completed(futures)]
        results.sort(key=lambda r: targets.index(r.region))
        aggregates.value = results
        total_all = sum(r.total_cents for r in results)
        agg_status.value = f"Parallel P2P aggregation complete — grand total {_format_usd(total_all)}."

    @AsyncWrapper()
    async def _on_export_db(_ev: Any) -> None:
        snap = await local_src.call_query(export_db, EmptyParams())
        download_bytes(snap.data, filename="sales-snapshot.db", mime_type="application/x-sqlite3")
        durability_status.value = f"Exported {len(snap.data):,} bytes (.db SQLite 3 image)."

    @AsyncWrapper()
    async def _on_import_file(ev: DOMEvent) -> None:
        files = extract_files(ev)
        if not files:
            return
        raw = await files[0].read_bytes()
        try:
            await import_mut.mutate(DbSnapshotBytes(data=raw))
            durability_status.value = f"Imported {files[0].name} ({len(raw):,} bytes) into SqliteWorkerConnection."
        except Exception as err:
            durability_status.value = f"Import rejected: {err}"

    def _on_select_filter(region: str):
        def _handler(_ev: Any) -> None:
            selected_region.value = region

        return _handler

    def _on_new_region_change(ev: Any) -> None:
        val = str(getattr(ev.target, "value", "americas") or "americas")
        new_region.value = val

    def _on_product_input(ev: Any) -> None:
        new_product.value = str(getattr(ev.target, "value", "") or "")

    def _on_amount_input(ev: Any) -> None:
        new_amount.value = str(getattr(ev.target, "value", "") or "")

    rows_list = use_computed(lambda: sales_q.data.value.items if sales_q.data.value is not None else [])
    row_count_label = use_computed(lambda: f"Rows shown: {len(rows_list.value)}")

    return html.DIV(
        {"class": "lsa-demo"},
        html.H1({}, "Local SQLite & Parallel Analytics"),
        html.P(
            {"class": "lsa-lead"},
            "Browser-resident SqliteWorkerConnection persisted in IndexedDB, atomic TableSyncSpec sync, "
            "WorkerPoolExecutor P2P aggregation, and .db snapshot export/import — 100% static.",
        ),
        html.SECTION(
            {"class": "lsa-card"},
            html.H2({}, "1. Server Sync & Durability"),
            html.DIV(
                {"class": "lsa-row"},
                html.BUTTON(
                    {"type": "button", "class": "primary-btn sync-replace-btn", "@click": _on_replace_sync},
                    "Sync Seed (Replace)",
                ),
                html.BUTTON(
                    {"type": "button", "class": "sync-upsert-btn", "@click": _on_upsert_sync},
                    "Apply Delta Batch (Upsert)",
                ),
                html.BUTTON(
                    {"type": "button", "class": "export-db-btn", "@click": _on_export_db},
                    "Export .db",
                ),
                html.LABEL(
                    {"class": "file-import-label"},
                    "Import .db",
                    html.INPUT(
                        {
                            "type": "file",
                            "class": "import-db-input",
                            "accept": ".db,.sqlite,.sqlite3",
                            "@change": _on_import_file,
                        }
                    ),
                ),
            ),
            html.P({"class": "lsa-status"}, durability_status),
        ),
        html.SECTION(
            {"class": "lsa-card"},
            html.H2({}, "2. Add & Query Local SQLite Rows"),
            html.DIV(
                {"class": "lsa-row"},
                html.SELECT(
                    {"class": "new-region-select", "@change": _on_new_region_change},
                    *[
                        html.OPTION({"value": reg, "selected": reg == "americas"}, reg.upper())
                        for reg in ("americas", "emea", "apac")
                    ],
                ),
                html.INPUT(
                    {
                        "type": "text",
                        "class": "product-input",
                        "placeholder": "Product name",
                        "value": new_product,
                        "@input": _on_product_input,
                    }
                ),
                html.INPUT(
                    {
                        "type": "number",
                        "class": "amount-input",
                        "placeholder": "Amount ($)",
                        "value": new_amount,
                        "@input": _on_amount_input,
                    }
                ),
                html.BUTTON(
                    {"type": "button", "class": "primary-btn add-row-btn", "@click": _on_add_row},
                    "Add Row",
                ),
            ),
            html.DIV(
                {"class": "lsa-row filter-bar"},
                html.SPAN({"class": "lsa-label"}, "Filter:"),
                *[
                    html.BUTTON(
                        {
                            "type": "button",
                            "class": use_computed(
                                lambda r=reg: (
                                    f"filter-btn filter-{r} active"
                                    if selected_region.value == r
                                    else f"filter-btn filter-{r}"
                                )
                            ),
                            "@click": _on_select_filter(reg),
                        },
                        reg.upper(),
                    )
                    for reg in REGIONS
                ],
                html.SPAN({"class": "lsa-count"}, row_count_label),
            ),
            switch(
                {
                    "case": sales_q.is_loading,
                    "generator": lambda: html.P({"class": "lsa-muted"}, "Querying SQLite worker..."),
                },
                default=lambda: html.UL(
                    {"class": "sales-list"},
                    repeat(
                        rows_list,
                        lambda row, _key: html.LI(
                            {"class": "sales-row", "data-row-id": str(row.id)},
                            html.SPAN(
                                {"class": "sales-row-text"},
                                f"#{row.id} [{row.region.upper()}] {row.product} — {_format_usd(row.amount_cents)}",
                            ),
                            html.BUTTON(
                                {
                                    "type": "button",
                                    "class": "bump-row-btn",
                                    "@click": lambda _ev, rid=row.id: _on_bump_row(rid),
                                },
                                "+$10",
                            ),
                        ),
                        key=lambda row: f"{row.id}:{row.region}:{row.product}:{row.amount_cents}:{row.updated_at}",
                    ),
                ),
            ),
        ),
        html.SECTION(
            {"class": "lsa-card"},
            html.H2({}, "3. Parallel P2P Analytics (WorkerPoolExecutor)"),
            html.DIV(
                {"class": "lsa-row"},
                html.BUTTON(
                    {"type": "button", "class": "primary-btn run-agg-btn", "@click": _on_parallel_agg},
                    "Run Parallel Aggregation",
                ),
            ),
            html.P({"class": "lsa-agg-status"}, agg_status),
            html.UL(
                {"class": "agg-list"},
                repeat(
                    aggregates,
                    lambda agg, _key: html.LI(
                        {"class": "agg-item"},
                        f"{agg.region.upper()}: {agg.order_count} order(s), {_format_usd(agg.total_cents)}",
                    ),
                    key=lambda agg: agg.region,
                ),
            ),
        ),
    )


LocalSqliteAnalyticsDemo.scoped_style = {
    ".lsa-demo": {
        "font-family": "var(--font-sans, sans-serif)",
        "padding": "var(--space-3)",
        "color": "var(--color-fg)",
        "max-width": "48rem",
    },
    ".lsa-demo h1": {
        "margin": "0 0 var(--space-2) 0",
        "font-size": "var(--font-size-xl, 1.25rem)",
    },
    ".lsa-demo h2": {
        "margin": "0 0 var(--space-2) 0",
        "font-size": "var(--font-size-base, 1rem)",
    },
    ".lsa-lead": {
        "margin": "0 0 var(--space-3) 0",
        "color": "var(--color-fg-muted)",
    },
    ".lsa-card": {
        "background": "var(--color-bg-card)",
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-md, 0.5rem)",
        "padding": "var(--space-3)",
        "margin": "0 0 var(--space-3) 0",
    },
    ".lsa-row": {
        "display": "flex",
        "flex-wrap": "wrap",
        "align-items": "center",
        "gap": "var(--space-2)",
        "margin": "0 0 var(--space-2) 0",
    },
    ".lsa-demo button": {
        "padding": "0.35rem 0.75rem",
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-sm)",
        "background": "var(--color-bg-elevated)",
        "color": "var(--color-fg)",
        "cursor": "pointer",
    },
    ".lsa-demo button.active": {
        "background": "var(--color-bg-card)",
        "border-color": "var(--color-link)",
        "color": "var(--color-link)",
        "font-weight": "600",
    },
    ".lsa-demo button.primary-btn": {
        "border-color": "var(--color-accent)",
        "background": "var(--color-accent)",
        "color": "var(--color-on-accent)",
    },
    ".lsa-demo input, .lsa-demo select": {
        "padding": "0.35rem 0.5rem",
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-sm)",
        "background": "var(--color-bg)",
        "color": "var(--color-fg)",
    },
    ".file-import-label": {
        "display": "inline-flex",
        "align-items": "center",
        "gap": "0.35rem",
        "padding": "0.35rem 0.75rem",
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-sm)",
        "background": "var(--color-bg-elevated)",
        "color": "var(--color-fg)",
        "cursor": "pointer",
        "font-size": "0.875rem",
    },
    ".file-import-label input": {
        "max-width": "13.5rem",
        "border": "none",
        "padding": "0",
        "background": "transparent",
    },
    ".lsa-status, .lsa-agg-status": {
        "margin": "var(--space-1) 0 0 0",
        "font-size": "0.875rem",
        "color": "var(--color-fg-muted)",
        "overflow-wrap": "anywhere",
    },
    ".lsa-count, .lsa-label": {
        "font-size": "0.875rem",
        "font-weight": "600",
        "color": "var(--color-fg)",
    },
    ".sales-list, .agg-list": {
        "list-style": "none",
        "padding": "0",
        "margin": "0",
        "display": "flex",
        "flex-direction": "column",
        "gap": "0.4rem",
    },
    ".sales-row, .agg-item": {
        "display": "flex",
        "justify-content": "space-between",
        "align-items": "center",
        "gap": "0.5rem",
        "padding": "0.45rem 0.65rem",
        "border": "1px solid var(--color-border-muted)",
        "border-radius": "var(--radius-sm)",
        "background": "var(--color-bg)",
        "color": "var(--color-fg)",
    },
}

app = WebComPyApp(
    root_component=LocalSqliteAnalyticsDemo,
    config=WebComPyAppConfig(hydrate=False),
)
app.workers.register(sales_db_worker)
provide_data_source(MockServerSalesSource(), name="server", app=app)
provide_data_source(WorkerDataSource(sales_db_worker, name="local", pin=True), name="local", app=app)
app.run()
