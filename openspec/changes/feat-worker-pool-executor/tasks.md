# Tasks

> **Prerequisite**: Execute after Change 5 (`feat-hybrid-runtime-mode-cli-and-server`) is merged (Changes 1–2 `#352`/`#353` already merged).

## 1. Reserved Executor Worker & Callable Codec

- [ ] 1.1 Create `packages/webcompy/src/webcompy/worker/_executor_worker.py` defining `EXECUTOR_WORKER_NAME = "__webcompy_executor__"`, `executor_worker = WebWorker(...)`, the internal `_webcompy.exec_callable` procedure, callable resolution (`importlib.import_module` + `qualname` + sync/async dispatch), `"codec"` dataclass marker round-tripping, `"pickle"` Transferable bytes handling, and structured remote exception capture.
- [ ] 1.2 Update `WorkerRegistry.register()` in `packages/webcompy/src/webcompy/worker/_definition.py` to reject user-registered workers using the reserved name `"__webcompy_executor__"` with `ValueError`.
- [ ] 1.3 Add unit tests for callable validation (`def`, `async def`, classmethod, staticmethod, `functools.partial`, rejection of `lambda` / `<locals>` / `__main__`), `"codec"` dataclass + binary Transferable round-trips, `"pickle"` Transferable round-trips, and remote exception formatting.

## 2. Internal Pool Scheduler (`_WorkerPool`)

- [ ] 2.1 Create `packages/webcompy/src/webcompy/worker/_pool.py` implementing `_PoolSlot` (`IDLE`, `SPAWNING`, `BUSY`, `CLOSING`, `DEAD`) and `_WorkerPool` with 1-task-per-slot exclusive scheduling, FIFO queue, lazy scale-up (`min_workers`), `idle_timeout` reclamation, `warm_up()`, crash detection with automatic slot replacement, `cancel(force=True)` hard termination, and `shutdown()` / `shutdown_sync()`.
- [ ] 2.2 Route slot acquisition through `_WorkerClientPool.acquire_dedicated()` (in `RenderContext` — covering `BrowserWorkerPort`, `BrokeredWorkerPort`, and `InProcessWorkerPort`) and `_PeerClientPool.acquire(..., shared=False)` (inside `WorkerServer`), ensuring isolated dedicated workers per slot and out-of-the-box `inject_worker_peer()` support inside executor callables.
- [ ] 2.3 Add CPython unit tests for `_WorkerPool` covering concurrency cap (`max_workers`), FIFO queueing, lazy scale-up, `idle_timeout` reclamation, `cancel(force=False)` vs `cancel(force=True)`, worker crash recovery, and clean `shutdown()` / `shutdown_sync()`.

## 3. `WorkerPoolExecutor`, `WorkerFuture` & `use_worker_executor`

- [ ] 3.1 Create `packages/webcompy/src/webcompy/worker/_executor.py` implementing `WorkerExecutionError`, `WorkerFuture[T]`, `WorkerPoolExecutor` (`submit`, `map` with `ordered` / `timeout` / `max_in_flight`, `as_completed`, `warm_up`, `shutdown`, `async with`), module-level `as_completed()`, and `navigator.hardwareConcurrency`-based default `max_workers` calculation (`max(1, min(4, hw - 1))`, fallback `2`, reading directly from `window.navigator` or `self.navigator`).
- [ ] 3.2 Add `use_worker_executor()` in `packages/webcompy/src/webcompy/worker/_composable.py` (with per-`RenderContext` ref-counted sharing for `shared=True`, dedicated cleanup for `shared=False`, `RenderContext.dispose()` teardown in both `BrowserRenderContext` and `WorkerAppRenderContext`, and SSR `noop` degradation using `is_live_client()`).
- [ ] 3.3 Export `WorkerPoolExecutor`, `WorkerFuture`, `WorkerExecutionError`, `as_completed`, and `use_worker_executor` from `packages/webcompy/src/webcompy/worker/__init__.py` and lazily from `packages/webcompy/src/webcompy/__init__.py` with complete Google-style docstrings and type annotations.

## 4. Browserless Testing Support (`webcompy-testing`)

- [ ] 4.1 Update `InProcessWorkerPort` in `packages/webcompy-testing/src/webcompy_testing/_worker.py` to auto-resolve `"__webcompy_executor__"` to `webcompy.worker._executor_worker:executor_worker` when no explicit override is registered, even when `resolve_entrypoints=False`.
- [ ] 4.2 Add component and unit tests with `TestRenderer.render()` verifying `use_worker_executor()` in components, SSR no-op handling, `map(ordered=True/False)`, `as_completed()`, `pickle` vs `codec` modes, `cancel(force=True)`, `inject_worker_peer()` from inside an executor task, and automatic pool disposal on component unmount / `RenderContext.dispose()`.

## 5. CLI Auto-Emission & Dual-Mode (`pyodide` + `micropython-worker`) E2E

- [ ] 5.1 Update `resolve_worker_scripts()` in `packages/webcompy-cli/src/webcompy_cli/_workers.py` and callers (`_build.py`, `_prebuild.py`, `_generate.py`) to unconditionally auto-emit `_wc_executor-{hash8}.py` and register `"__webcompy_executor__"` in `<meta name="webcompy-workers">` across both `runtime_mode="pyodide"` and `runtime_mode="micropython-worker"` without importing `webcompy.worker` on CPython at build time.
- [ ] 5.2 Verify MicroPython main-thread broker (Change 4/5) resolves `"__webcompy_executor__"` using `wc-manifest["app_worker"]` as Layer-1 Pyodide config and tears down dedicated slots cleanly on `wc_peer_release`.
- [ ] 5.3 Update existing CLI / HTML generation unit tests (`tests/test_worker_cli_build.py`, `tests/test_html_generation.py`, etc.) and docs E2E shell assertions (`e2e/docs/test_web_workers.py`, `e2e/docs/test_examples_web_workers.py`, `e2e/docs/test_examples_worker_matplotlib.py`) to expect built-in `"__webcompy_executor__"` only (zero user-registered workers), and add tests for `wheel_mode="split"`, `prebuild`, `standalone=True`, and PWA precaching in both runtime modes.
- [ ] 5.4 Wire `wc_peer_request` / `wc_peer_release` forwarding in `packages/webcompy-cli/src/webcompy_cli/_browser_test_harness.py` and add dual-mode real Chromium tests (`tests/browser/test_worker_executor_browser.py` and CLI-built `e2e/core/` tests) verifying parallel execution across multiple `PyWorker` slots, zero-copy `bytes` Transferable round-trip (confirming zero MicroPython binary relay in `micropython-worker` mode), `pickle` mode, `cancel(force=True)` hard termination of a long CPU loop, and `idle_timeout` reclamation in both `pyodide` and `micropython-worker` modes.

## 6. Documentation, Spec Sync & Verification

- [ ] 6.1 Update `docs_app/documents/web_workers.md` covering `WorkerPoolExecutor`, `use_worker_executor()`, callable constraints, `"codec"` vs `"pickle"` modes, `cancel(force=True)`, dual-runtime behavior, and when to choose `WorkerPoolExecutor` vs contract-based `WebWorker`.
- [ ] 6.2 Sync API reference (`python3 scripts/generate_api_reference.py`), review and update `docs_app/llms_preamble.md`, and verify `python3 scripts/check_llms_docs.py` and `python3 scripts/check-docstrings.py` pass.
- [ ] 6.3 Update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` to reflect the updated `web-workers`, `cli`, `testing-module`, `docs-site-documents`, `demo-iframe-isolation`, and `docs-e2e` specs, and run full test/typecheck/lint suites (`pytest`, `pyright`, `ruff`, dual-mode browser tests).
