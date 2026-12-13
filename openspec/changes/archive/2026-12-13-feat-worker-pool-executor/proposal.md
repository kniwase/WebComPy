# Proposal

## Why

WebComPy provides contract-based Web Workers (`WebWorker`, `Procedure`, `StreamingProcedure`, `use_worker()`, and `WorkerBuildConfig`) for isolating heavy third-party dependencies (such as `numpy` or `matplotlib`) and explicit application boundaries. However, developers who simply want to parallelize CPU-bound Python functions using the same application code and dependencies as the calling application runtime still must author RPC dataclasses, `Procedure` contracts, a `WebWorker` declaration, `app.workers.register(...)`, and manual fan-out across multiple dedicated connections.

In `runtime_mode="micropython-worker"` (completed in Change 5, `feat-hybrid-runtime-mode-cli-and-server`), the MicroPython main thread keeps browser rendering at 60fps, but the application itself runs on a single Pyodide App Worker thread—meaning synchronous CPU-heavy Python work still blocks Signal updates, event handlers, Router navigation, and JSONL patch emission. Executing this change **immediately after Change 5** (building on merged Changes 1–2 `#352`/`#353` plus Changes 3–5's `BrokeredWorkerPort`, MicroPython `wc_peer_*` broker, `wc-manifest["app_worker"]` Layer-1 inheritance, and `browser-dualrun` E2E harness) lets us implement and verify `WorkerPoolExecutor` across **both `pyodide` and `micropython-worker` runtime modes in one pass**, with zero forward-compatibility guesswork or CLI rework.

## What Changes

- **Internal Multi-Worker Pool Scheduler (`webcompy.worker._pool`)**: Introduce `_WorkerPool` and `_PoolSlot` managing up to `max_workers` dedicated `WorkerConnection` instances (via `_WorkerClientPool.acquire_dedicated()` / `_PeerClientPool.acquire(..., shared=False)` so slots automatically inherit `inject_worker_peer()` P2P brokering) with 1-task-per-slot exclusive CPU scheduling, lazy scale-up (`min_workers=0`), configurable `idle_timeout` teardown, crash detection with automatic slot replacement, and `force=True` task termination (`conn.close()` → `py_worker.terminate()` / `wc_peer_release`).
- **Async Executor API (`webcompy.worker._executor`)**: Add `WorkerPoolExecutor` (`submit`, `map`, `as_completed`, `warm_up`, `shutdown`, `async with`), `WorkerFuture[T]` (`await`, `done`, `running`, `cancelled`, `cancel(force=...)`, `add_done_callback`), module-level `as_completed()`, `WorkerExecutionError`, and the lifecycle-bound `use_worker_executor()` composable (lazily re-exported from `webcompy.worker` and `webcompy`).
- **Reserved Built-In Executor Worker (`webcompy.worker._executor_worker`)**: Define reserved `WebWorker("__webcompy_executor__", entrypoint="webcompy.worker._executor_worker:executor_worker", inherit_config=True)` hosting an internal `_webcompy.exec_callable` procedure. Enforce the **same-code, same-dependencies as the calling Pyodide application runtime** model (main thread `<script type="py" config>` in `pyodide` mode; `wc-manifest["app_worker"]` Pyodide Layer-1 config in `micropython-worker` mode), validate top-level functions / classmethods / staticmethods / `functools.partial` at `submit()` time (rejecting `<locals>` / `lambda` / `__main__`), and support two zero-copy Transferable serialization modes: default `"codec"` (reusing `worker/_codec.py` with dataclass reconstruction) and opt-in `"pickle"` (transporting pickled bytes as Transferable `ArrayBuffer`).
- **Unconditional CLI Auto-Emission Across Both Runtime Modes (`webcompy-cli`, `webcompy-server`)**: Always automatically emit `/_webcompy-worker/_wc_executor-{hash8}.py` and register `"__webcompy_executor__"` in `<meta name="webcompy-workers">` (with zero CPython import of `webcompy.worker` at build time and no extra build config flag), seamlessly integrated with `runtime_mode` (`"pyodide"` and `"micropython-worker"`), `wc-manifest`, `PrebuildManifest`, `standalone`, `wheel_mode="split"`, and PWA precaching.
- **Browserless Testing & Dual-Mode Browser E2E (`webcompy-testing`, `tests/`)**: Auto-resolve `"__webcompy_executor__"` in `InProcessWorkerPort` using isolated dedicated `WorkerServer` instances per pool slot, and add real Chromium dual-mode tests (`browser-dualrun` / Playwright) verifying both `pyodide` and `micropython-worker` modes (including direct App Worker ↔ Executor Worker P2P parallel execution with zero MicroPython binary relay, zero-copy Transferables, `cancel(force=True)`, and `idle_timeout` reclamation).
- **Documentation & API Sync (`docs_app/`, `scripts/`)**: Update `web_workers.md` (and hybrid runtime cross-references), regenerate API reference, update `docs_app/llms_preamble.md`, `openspec/SPEC_INDEX.md`, and review skill specs.

## Capabilities

### New Capabilities

- None (extends existing `web-workers`, `cli`, `testing-module`, `docs-site-documents`, `demo-iframe-isolation`, and `docs-e2e` capabilities cleanly).

### Modified Capabilities

- `web-workers`: Add `_WorkerPool`, `WorkerPoolExecutor`, `WorkerFuture`, `as_completed`, `WorkerExecutionError`, `use_worker_executor()`, and the reserved `"__webcompy_executor__"` worker runtime supporting both `pyodide` and `micropython-worker` modes with `"codec"` and `"pickle"` Transferable serialization.
- `cli`: Always automatically emit `/_webcompy-worker/_wc_executor-{hash8}.py` and the `"__webcompy_executor__"` entry in `<meta name="webcompy-workers">` across both `runtime_mode="pyodide"` and `runtime_mode="micropython-worker"` without importing `webcompy.worker` during build.
- `testing-module`: Support resolving and spawning isolated dedicated slots for `"__webcompy_executor__"` in `InProcessWorkerPort` without manual registration.
- `docs-site-documents`: Document `WorkerPoolExecutor`, `use_worker_executor()`, callable constraints, serialization modes, dual-runtime behavior, and differentiation from contract-based `WebWorker`.
- `demo-iframe-isolation`: Allow the built-in `"__webcompy_executor__"` entry on `docs_app` shell pages while retaining zero user-registered demo workers and isolated iframe execution.
- `docs-e2e`: Update `docs-matplotlib` shell metadata expectations to allow only built-in `"__webcompy_executor__"` with zero user-registered workers.

## Known Issues Addressed

- **Explicit proxy/listener disposal (`BrowserHistoryPort.__del__` anti-pattern)**: `WorkerPoolExecutor` and `use_worker_executor()` explicitly close all pool slots, cancel idle timers, and release `WorkerConnection` / `wc_peer_release` resources on `shutdown()` / `RenderContext.dispose()` without relying on `__del__`.
- **Module-level single-app fallbacks (`_app_di_scope`, `_app_instance`)**: Shared `use_worker_executor(shared=True)` pools are scoped to per-`RenderContext` DI (`BrowserRenderContext` / `WorkerAppRenderContext`) rather than module-level globals.
- **Unaddressed known issues**: Element-level signal granularity, component MD5 IDs, virtual DOM diffing, and `BrowserHistoryPort.__del__` itself remain unchanged.

## Non-goals

- Synchronous blocking `future.result()` on the browser main thread or App Worker (incompatible with single-threaded asyncio event loops without COOP/COEP `SharedArrayBuffer`).
- Serializing arbitrary closures, `<locals>` functions, or `lambda` expressions via `cloudpickle` or bytecode transfer.
- Per-executor custom third-party package isolation (`WorkerBuildConfig` + contract-based `WebWorker` remains the dedicated mechanism for isolated dependencies).
- Adding a build configuration flag to toggle or disable the built-in executor bootstrap script (it is always emitted unconditionally and remains 100% lazy at runtime).
- Modifying `webcompy.ports.WorkerPort` abstract methods or adding new `wc_peer_*` wire message types beyond Change 2.
- Exposing multi-worker pooling on contract-based `use_worker(worker, max_workers=...)` in this change (enabled as a clean follow-up by reusing internal `_WorkerPool`).

## Impact

- **Prerequisite**: Change 5 (`feat-hybrid-runtime-mode-cli-and-server`) completed (in addition to already-merged Changes 1–2 `#352`/`#353` and Changes 3–4). Does not depend on Change 6 or Change 7.
- `packages/webcompy`: New `worker/_pool.py`, `worker/_executor.py`, `worker/_executor_worker.py`; updates to `worker/__init__.py`, `worker/_composable.py`, `worker/_definition.py`, `di/_keys.py`, `app/_render_context.py`, and `__init__.py`.
- `packages/webcompy-cli`: Updates to `_workers.py`, `_build.py`, `_prebuild.py`, `_generate.py`, and `_browser_test_harness.py`.
- `packages/webcompy-server`: Verify HTML `<meta name="webcompy-workers">` and `PrebuildManifest` handling in both `runtime_mode`s.
- `packages/webcompy-testing`: Updates to `_worker.py` for built-in `"__webcompy_executor__"` auto-resolution.
- `docs_app/`, `tests/`, `e2e/`, & `scripts/`: Updated Web Workers guide, API reference sync, `llms_preamble.md` update, docs E2E shell assertions, and unit + dual-mode Chromium E2E tests.
