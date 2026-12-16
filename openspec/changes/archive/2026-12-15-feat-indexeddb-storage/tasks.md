# Tasks: Main-Thread and Worker-Native IndexedDB Binary Port and Reactive Composable

> **Prerequisite**: Merged PRs `#352` (`is_live_client()`), `#353` (`WorkerServer.di_scope`), and `#354` (`WorkerAppRenderContext`).

## 1. `IndexedDBPort` ABC, `StorageQuotaError`, and Multi-Environment Implementations

- [x] 1.1 Create `packages/webcompy/src/webcompy/ports/_indexed_db.py` defining `StorageQuotaError(WebComPyException)` and `IndexedDBPort` ABC (`noop`, `get`, `put`, `delete`, `keys`, `clear`, `close`), add `INDEXED_DB_PORT_KEY` in `ports/_keys.py`, and re-export from `webcompy.ports`.
- [x] 1.2 Implement `BrowserIndexedDBPort` in `packages/webcompy/src/webcompy/ports/_browser/_indexed_db.py` using `globalThis.indexedDB` (`IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)`), lazy DB v1 `"kv"` ObjectStore initialization, `Uint8Array` binary reads/writes, `IDBKeyRange` prefix scanning, `QuotaExceededError` → `StorageQuotaError` normalization (on both request error and transaction abort), `onversionchange` handling, and explicit `close()` cleanup.
- [x] 1.3 Implement `ServerIndexedDBPort` (`noop = True`) in `packages/webcompy-server/src/webcompy_server/ports/_indexed_db.py` and `FakeIndexedDBPort` (in-memory `dict[str, bytes]` + optional `quota_bytes` enforcement + `closed` tracking) in `packages/webcompy-testing/src/webcompy_testing/_ports.py`.

## 2. Lazy DI Provisioning & Materialized Disposal Across Main, App Worker, Compute Worker, and Testing

- [x] 2.1 Register lazy `INDEXED_DB_PORT_KEY` factories in `BrowserRenderContext._register_ports()`, `WorkerAppRenderContext._register_ports()`, `ServerRenderContext._register_ports()`, and `run_worker()` (`packages/webcompy/src/webcompy/worker/_runtime.py` on `server.di_scope`), ensuring `RenderContext.dispose()` and `WorkerServer.close()` invoke `port.close()` only when the port factory was materialized.
- [x] 2.2 Provision `FakeIndexedDBPort` in `TestRenderer` (`webcompy_testing/_renderer.py`), expose `TestRendererResult.indexed_db_port`, re-export `FakeIndexedDBPort` from `webcompy_testing`, and add unit tests verifying `FakeIndexedDBPort` CRUD, prefix scans, `quota_bytes` `StorageQuotaError`, lazy disposal, and `InProcessWorkerPort` worker-handler DI sharing.

## 3. `get_indexed_db_port` and `use_indexed_db` Composable (`webcompy.storage`)

- [x] 3.1 Create `packages/webcompy/src/webcompy/storage/_indexed_db.py` implementing `get_indexed_db_port()`, `IndexedDBState[T]` (`value`, `ready`, `saving`, `error`, `save()`, `remove()`, `reload()`), and `use_indexed_db()` with `transfer-codec` default serialization, custom `encode`/`decode` validation, generation-guarded initial load protection, serialized latest-value write coalescing, and `AsyncSchedulerPort.schedule(..., render=False)` scheduling.
- [x] 3.2 Export `IndexedDBState`, `StorageQuotaError`, `get_indexed_db_port`, and `use_indexed_db` from `webcompy/storage/__init__.py` and lazily via PEP 562 in `packages/webcompy/src/webcompy/__init__.py`.
- [x] 3.3 Add CPython unit tests for `use_indexed_db` covering initial load hydration, early user write winning over delayed initial `get()`, 10-burst mutation coalescing into minimal `put()` calls, pre-unmount `dirty_pending` final flush and post-unmount listener detachment, `auto_save=False` manual `save()`, `remove()` resetting to `default` without echo write-back, `reload()`, corrupted payload recovery, `StorageQuotaError` surfacing on `state.error`, SSR no-op behavior, and non-blocking `await_pending(only_render=True)`.

## 4. Browser Probes, Documentation, and CI Guardrails

- [x] 4.1 Add PyScript browser probe tests under `tests/browser/probes/` verifying `BrowserIndexedDBPort` binary round-trips, `keys(prefix=...)`, `clear(prefix=...)`, and persistence across both the main thread and a `PyWorker` (`inject(INDEXED_DB_PORT_KEY)` inside a worker procedure).
- [x] 4.2 Document `use_indexed_db` and `IndexedDBPort` in `docs_app/`, regenerate API reference skeletons (`python3 scripts/generate_api_reference.py`), update `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, and `docs_app/llms_preamble.md`, and verify `python3 scripts/check-docstrings.py`, `python3 scripts/check-doc-spec-refs.py`, `python3 scripts/check_llms_docs.py`, `uv run ruff check .`, `uv run pyright`, and unit/probe suites pass.
