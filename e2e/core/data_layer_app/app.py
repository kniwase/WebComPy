from __future__ import annotations

import asyncio
import time
from typing import Any

from data_layer_app.compute_tasks import p2p_insert_and_sum
from data_layer_app.contracts import (
    AddNoteParams,
    BumpNoteParams,
    EmptyParams,
    NoteFilter,
    SyncBatch,
    SyncCursorParams,
    db_worker,
    local_add_note,
    local_apply_replace,
    local_apply_upsert,
    local_build_seed,
    local_bump_note,
    local_list_notes,
    server_arrow_seed,
    server_delta_sync,
)
from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.data import (
    IndexedDBCachePersistence,
    ServerDataSource,
    SyncEngine,
    TableSyncSpec,
    WorkerDataSource,
    get_query_cache,
    inject_data_source,
    provide_cache_persistence,
    provide_data_source,
    use_mutation,
    use_query,
)
from webcompy.data.testing import SqliteTestHarness
from webcompy.elements import raw as html
from webcompy.elements import repeat
from webcompy.files import download_bytes
from webcompy.signal import use_computed, use_state
from webcompy.worker import WorkerPoolExecutor

REPLACE_SPEC = TableSyncSpec(
    dataset="notes",
    query=server_arrow_seed,
    apply_worker_mutation=local_apply_replace,
    mode="replace",
    params_factory=lambda cursor: SyncCursorParams(cursor=cursor),
    apply_params_factory=lambda payload: SyncBatch(rows=payload.rows, deleted_ids=[], cursor=payload.cursor),
    cursor_extractor=lambda payload, _ack: payload.cursor,
    invalidates_tags=("notes",),
)

UPSERT_SPEC = TableSyncSpec(
    dataset="notes",
    query=server_delta_sync,
    apply_worker_mutation=local_apply_upsert,
    mode="upsert",
    params_factory=lambda cursor: SyncCursorParams(cursor=cursor),
    invalidates_tags=("notes",),
)


@define_component()
def DataLayerE2EPage(context: ComponentContext[None]):
    context.set_title("Data Layer Dual-Mode E2E")

    min_score = use_state(lambda: 0)
    local_src = inject_data_source("local")
    server_src = inject_data_source("server")
    cache = get_query_cache()
    sync_engine = SyncEngine(server_source=server_src, local_source=local_src, cache=cache)

    notes_q = use_query(local_list_notes, lambda: NoteFilter(min_score=min_score.value), source="local")
    add_mut = use_mutation(local_add_note, source="local")
    bump_mut = use_mutation(local_bump_note, source="local")

    sync_status = use_state(lambda: "idle")
    arrow_status = use_state(lambda: "none")
    p2p_status = use_state(lambda: "idle")
    reset_status = use_state(lambda: "idle")
    export_status = use_state(lambda: "idle")
    error_text = use_state(lambda: "")
    seed_cache: dict[str, bytes | None] = {"bytes": None}

    async def _sync_from_server(_ev: Any) -> None:
        sync_status.value = "running"
        error_text.value = ""
        try:
            arrow_payload = await server_src.call_query(server_arrow_seed, SyncCursorParams())
            arrow_status.value = (
                f"{len(arrow_payload.arrow.data)}:{arrow_payload.arrow.row_count}:{arrow_payload.arrow.data[:5]!r}"
            )
            r1 = await sync_engine.sync(REPLACE_SPEC)
            r2 = await sync_engine.sync(UPSERT_SPEC)
            sync_status.value = f"done:{r1.cursor}:{r2.cursor}"
        except Exception as exc:
            error_text.value = repr(exc)
            sync_status.value = "error"

    async def _run_p2p_flush(_ev: Any) -> None:
        p2p_status.value = "running"
        error_text.value = ""
        try:
            executor = WorkerPoolExecutor(max_workers=2, min_workers=0, idle_timeout=2.0)
            try:
                sums = await asyncio.gather(
                    executor.submit(p2p_insert_and_sum, "p2p-one", 15),
                    executor.submit(p2p_insert_and_sum, "p2p-two", 25),
                )
            finally:
                await executor.shutdown()

            await local_src.flush()
            after_shutdown = await local_src.call_query(local_list_notes, NoteFilter(min_score=0))
            cache.invalidate(tags=("notes",))
            p2p_status.value = f"done:{len(sums)}:{after_shutdown.total_score}:{len(after_shutdown.items)}"
        except Exception as exc:
            error_text.value = repr(exc)
            p2p_status.value = "error"

    async def _create_row(_ev: Any) -> None:
        await add_mut.mutate(AddNoteParams(label="manual-item", score=50))
        await local_src.flush()

    def _filter_high(_ev: Any) -> None:
        min_score.value = 25

    def _filter_all(_ev: Any) -> None:
        min_score.value = 0

    async def _mutate_first(_ev: Any) -> None:
        items = notes_q.data.value.items if notes_q.data.value is not None else []
        if items:
            await bump_mut.mutate(BumpNoteParams(id=items[0].id, delta=20))
            await local_src.flush()

    async def _reset_seed(_ev: Any) -> None:
        reset_status.value = "running"
        error_text.value = ""
        try:
            if seed_cache["bytes"] is None:
                seed_img = await local_src.call_query(local_build_seed, EmptyParams())
                seed_cache["bytes"] = seed_img.data
            assert isinstance(local_src, WorkerDataSource)
            assert seed_cache["bytes"] is not None
            harness = SqliteTestHarness(local_src, seed_cache["bytes"])
            started = time.perf_counter()
            await harness.reset(persist=True)
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            cache.invalidate(tags=("notes",))
            reset_status.value = f"reset_ok:{elapsed_ms:.2f}"
        except Exception as exc:
            error_text.value = repr(exc)
            reset_status.value = "error"

    async def _export_db(_ev: Any) -> None:
        error_text.value = ""
        try:
            assert isinstance(local_src, WorkerDataSource)
            harness = SqliteTestHarness(local_src, seed_cache["bytes"] or b"SQLite format 3\x00" + b"\x00" * 84)
            raw = await harness.export_bytes()
            download_bytes(raw, filename="e2e-data-layer.db", mime_type="application/x-sqlite3")
            export_status.value = f"exported:{len(raw)}"
        except Exception as exc:
            error_text.value = repr(exc)
            export_status.value = "error"

    rows = use_computed(lambda: notes_q.data.value.items if notes_q.data.value is not None else [])
    total_score = use_computed(lambda: notes_q.data.value.total_score if notes_q.data.value is not None else 0)

    return html.DIV(
        {"data-testid": "data-layer-page"},
        html.H1({}, "Data Layer Dual-Mode E2E"),
        html.DIV(
            {},
            html.BUTTON({"data-testid": "sync-server-arrow", "@click": _sync_from_server}, "Sync Arrow + Delta"),
            html.BUTTON({"data-testid": "run-p2p-flush", "@click": _run_p2p_flush}, "Run P2P + Flush"),
            html.BUTTON({"data-testid": "create-row", "@click": _create_row}, "Create Row"),
            html.BUTTON({"data-testid": "filter-high", "@click": _filter_high}, "Filter >= 25"),
            html.BUTTON({"data-testid": "filter-all", "@click": _filter_all}, "Filter All"),
            html.BUTTON({"data-testid": "mutate-first", "@click": _mutate_first}, "Mutate First +20"),
            html.BUTTON({"data-testid": "reset-seed", "@click": _reset_seed}, "Reset Seed"),
            html.BUTTON({"data-testid": "export-db", "@click": _export_db}, "Export .db"),
        ),
        html.DIV({"data-testid": "sync-status"}, sync_status),
        html.DIV({"data-testid": "arrow-status"}, arrow_status),
        html.DIV({"data-testid": "p2p-status"}, p2p_status),
        html.DIV({"data-testid": "reset-status"}, reset_status),
        html.DIV({"data-testid": "export-status"}, export_status),
        html.DIV({"data-testid": "total-score"}, use_computed(lambda: str(total_score.value))),
        html.DIV({"data-testid": "row-count"}, use_computed(lambda: str(len(rows.value)))),
        html.DIV({"data-testid": "error-text"}, error_text),
        html.UL(
            {"data-testid": "notes-list"},
            repeat(
                rows,
                lambda r, _k: html.LI({"data-testid": "note-item"}, f"{r.id}:{r.label}:{r.score}"),
                key=lambda r: r.id,
            ),
        ),
    )


app = WebComPyApp(
    root_component=DataLayerE2EPage,
    config=WebComPyAppConfig(),
)
app.workers.register(db_worker)
provide_data_source(ServerDataSource(name="server", transport="http"), name="server", app=app)
provide_data_source(WorkerDataSource(db_worker, name="local", pin=True), name="local", app=app)
provide_cache_persistence(IndexedDBCachePersistence(prefix="e2e-data-cache:", max_entries=64), app=app)
