# Design

## Context

WebComPy's hybrid runtime track (Changes 1–5) completes a clean 3-tier execution architecture alongside the existing `pyodide` mode:
- **Changes 1–2 (`#352`, `#353`, merged)**: `is_live_client()`, O(1) `DIScope` child detachment, `WorkerServer` multi-channel multiplexing + per-call child `DIScope` / `AsyncExitStack`, `_WorkerClientPool.acquire_dedicated()`, `_PeerWorkerPort._spawn_dedicated()`, `wc_peer_request(shared=False)` / `wc_peer_release`, and `InProcessWorkerPort` dedicated server isolation.
- **Changes 3–5 (`feat-remote-dom-protocol-and-ports`, `feat-micropython-main-thread-renderer`, `feat-hybrid-runtime-mode-cli-and-server`)**: `WorkerAppRenderContext` + `BrokeredWorkerPort`, MicroPython main-thread `wc_peer_*` broker with `wc-manifest["app_worker"]` Pyodide Layer-1 inheritance, `runtime_mode="pyodide" | "micropython-worker"`, and `browser-dualrun` dual-mode E2E testing.

Scheduling `feat-worker-pool-executor` **immediately after Change 5** eliminates all forward-compatibility assumptions and CLI rework: `WorkerPoolExecutor` is designed, built, and E2E-verified against both `pyodide` and `micropython-worker` modes in a single pass.

- **Clear Differentiation**: Contract-based `WebWorker` handles isolated dependencies (`WorkerBuildConfig`), external packages (`package_path`), and streaming services. `WorkerPoolExecutor` enforces a **same-code, same-dependencies as the calling Pyodide application runtime** constraint—every executor worker inherits the exact Pyodide runtime, `files` zip archives, and `packages` of the app (`<script type="py" config>` in `pyodide` mode; `wc-manifest["app_worker"]` Layer-1 config in `micropython-worker` mode).
- **3-Tier Parallelism in Hybrid Mode**: MicroPython Main Thread (60fps UI rendering + `wc_peer_*` brokering) ↔ Pyodide App Worker (responsive Signal/Component/Router orchestration) ↔ Pyodide Executor Pool (multi-core CPU execution & hard `terminate()` cancellation via direct P2P `MessageChannel`s, with zero MicroPython binary relay).

## Goals / Non-Goals

**Goals:**
- Provide an async-first, CPython `concurrent.futures`-inspired API (`WorkerPoolExecutor`, `WorkerFuture`, `as_completed`, `use_worker_executor`) requiring zero `WebWorker` / `Procedure` / `app.workers.register()` boilerplate.
- Isolate pool scheduling logic in an internal `_WorkerPool` module so future contract-based multi-worker pooling can reuse the same scheduler without code duplication.
- Enforce 1-task-per-worker-slot exclusive execution with lazy scale-up (`min_workers=0`), `idle_timeout` reclamation, crash recovery, and `WorkerFuture.cancel(force=True)` hard termination via `py_worker.terminate()` / `wc_peer_release`.
- Support zero-copy `Transferable` binary transport in both `"codec"` (default, with dataclass round-trip) and `"pickle"` (opt-in) serialization modes across both `pyodide` and `micropython-worker` modes.
- Always automatically emit `/_webcompy-worker/_wc_executor-{hash8}.py` in `webcompy-cli` across both runtime modes without adding any build configuration flag, without importing `webcompy.worker` at build time, and without breaking strict CSP (`worker-src 'self'`).
- Provide full deterministic CPython unit testing via `InProcessWorkerPort` and dual-mode (`pyodide` + `micropython-worker`) real Chromium E2E verification.

**Non-Goals:**
- Blocking synchronous `.result()` calls on the browser main thread or App Worker.
- Closure / `<locals>` / `lambda` serialization (`cloudpickle`).
- Allowing `WorkerBuildConfig` dependency overrides on `"__webcompy_executor__"` (users needing isolated dependencies must use contract-based `WebWorker`).
- Exposing a build configuration flag to disable or toggle built-in executor script emission.
- Changing `WorkerPort` abstract method signatures or adding new `wc_peer_*` message types.

## Decisions

### 1. Reserved Built-In Worker `"__webcompy_executor__"` (`webcompy.worker._executor_worker`)
- **Decision**: Define `EXECUTOR_WORKER_NAME = "__webcompy_executor__"` and a module-level `WebWorker`:
  ```python
  executor_worker = WebWorker(
      EXECUTOR_WORKER_NAME,
      entrypoint="webcompy.worker._executor_worker:executor_worker",
      inherit_config=True,
  )
  ```
  Bind one internal `Procedure` (`"_webcompy.exec_callable"`) taking an execution request envelope and returning an execution result envelope.
- **Collision Protection**: `WorkerRegistry.register()` rejects user-registered workers named `"__webcompy_executor__"` with `ValueError` so application workers cannot shadow the built-in executor.
- **Rationale**: Reusing `WebWorker` + `WorkerServer` + `run_worker()` automatically inherits Change 2's per-call child `DIScope` + `AsyncExitStack` cleanup, `worker/_codec.py` binary sidecar framing, and `wc_peer_*` P2P brokering (including automatic self-target rejection preventing recursive executor fork-bombs).

### 2. Internal Pool Scheduler `_WorkerPool` (`webcompy.worker._pool`)
- **Decision**: Implement `_WorkerPool` managing `_PoolSlot` instances (`IDLE`, `SPAWNING`, `BUSY`, `CLOSING`, `DEAD`):
  - **Slot Allocation via Dedicated Leases**:
    - Inside a `RenderContext` (`BrowserRenderContext` in `pyodide` mode, `WorkerAppRenderContext` in `micropython-worker` mode, or `TestRenderer`), allocate each slot via `_WorkerClientPool.acquire_dedicated(executor_worker, port)`. Because Change 2's `_WorkerClientPool._new_session(..., dedicated=True)` automatically attaches `on_peer_request` / `on_peer_release` (and calls `_spawn_dedicated` on `InProcessWorkerPort`), every slot gets an isolated `PyWorker` / `WorkerServer` **and** functions running inside Executor Workers can even call `inject_worker_peer()` out of the box.
    - Inside a `WorkerServer` (Compute Worker using `WorkerPoolExecutor` directly), allocate each slot via `_PeerClientPool.acquire(executor_worker, shared=False)`.
    - In `micropython-worker` mode, `BrokeredWorkerPort` translates each dedicated slot into `wc_peer_request(target="__webcompy_executor__", shared=False)`, the MicroPython broker spawns a dedicated `PyWorker` inheriting `wc-manifest["app_worker"]`'s Layer-1 Pyodide config, and transfers a P2P `MessageChannel` directly between App Worker and Executor Worker. Closing a slot emits `wc_peer_release`, terminating that dedicated `PyWorker`.
  - **1-Task-Per-Slot Exclusivity**: CPU-bound synchronous functions block a Pyodide worker's event loop. Each `_PoolSlot` runs at most one task at a time; overflow tasks wait in a FIFO `collections.deque`.
  - **Lazy Scale-Up**: Start with `min_workers` (default `0`). On task enqueue, if no `IDLE` slot exists and `len(active_slots) < max_workers`, spawn a new `_PoolSlot`.
  - **Safe Default `max_workers`**: When `max_workers=None`, read `navigator.hardwareConcurrency` (available directly on both `window.navigator` in `pyodide` mode and `DedicatedWorkerGlobalScope.self.navigator` in `micropython-worker` mode without main-thread IPC) and compute `max(1, min(4, hw - 1))`, falling back to `2` when unavailable. Explicit positive integers override the cap; values `< 1` raise `ValueError`.
  - **Idle Reclamation**: When a slot returns to `IDLE` and `len(active_slots) > min_workers`, schedule an `asyncio.TimerHandle` (or `asyncio.Task` sleeping `idle_timeout` seconds). If the slot remains `IDLE` when the timer fires, close its dedicated lease/connection and remove the slot.
  - **Hard Cancellation (`cancel(force=True)`)**:
    - Queued task: remove from deque, mark `WorkerFuture` cancelled, return `True` without touching any worker.
    - Running task with `force=False`: return `False` (matching CPython `concurrent.futures.Future.cancel()`).
    - Running task with `force=True`: mark slot `CLOSING`, mark `WorkerFuture` cancelled, close the slot's dedicated lease (`py_worker.terminate()` / `wc_peer_release`), remove the slot, and immediately pump the queue to spawn a replacement slot if pending tasks exist.
  - **Crash Recovery**: If a slot errors while `BUSY`, fail only that slot's active `WorkerFuture` with `RpcError` (or `WorkerExecutionError`), mark the slot `DEAD`, close/discard it, and pump the queue so remaining queued tasks run on healthy slots.

### 3. Callable Validation, Serialization & Exception Propagation (`webcompy.worker._executor`, `webcompy.worker._executor_worker`)
- **Callable Validation (Synchronous at `submit()` time)**:
  - Accept top-level module functions (`def` and `async def`), classmethods, staticmethods, and `functools.partial` (unwrapping nested partials into `(base_fn, bound_args, bound_kwargs)`).
  - Verify `module = getattr(fn, "__module__", None)` and `qualname = getattr(fn, "__qualname__", None)`: reject `None`, `"__main__"`, `"<locals>" in qualname`, or `"<lambda>" in qualname` with a clear `TypeError` before enqueueing.
- **Serialization Modes**:
  - **`"codec"` (default)**: Encode `args` (list) and `kwargs` (dict) through `webcompy.worker._codec._FrameBuilder`. Record lightweight `(module, qualname)` class markers for dataclass instances in an auxiliary sidecar map (`dc_types`) and reconstruct them on receipt. All `bytes`, `bytearray`, and `memoryview` leaves are automatically offloaded as zero-copy Transferable `ArrayBuffer`s.
  - **`"pickle"` (opt-in)**: Serialize `(args, kwargs)` / `result` with `pickle.dumps(..., protocol=pickle.HIGHEST_PROTOCOL)` and pass the resulting `bytes` through `_FrameBuilder`, so the pickled payload travels as a zero-copy Transferable `ArrayBuffer` without base64 overhead.
- **Exception Propagation**:
  - Catch exceptions raised by the user callable inside `_executor_worker`, capture `exc_type`, `message`, and formatted traceback (`traceback.format_exc()`), and return a structured error response.
  - On the caller side, reject the `WorkerFuture` with `WorkerExecutionError(RpcError)` exposing `.remote_type`, `.remote_message`, and `.remote_traceback`.

### 4. Lifecycle Integration (`use_worker_executor` & `RenderContext`)
- **Decision**:
  - Scope shared `use_worker_executor(shared=True)` pools to the active `RenderContext` DI (`BrowserRenderContext` or `WorkerAppRenderContext`) so `RenderContext.dispose()` synchronously calls `shutdown_sync()` on all active executor pools.
  - `use_worker_executor(*, max_workers=None, min_workers=0, idle_timeout=60.0, serializer="codec", shared=True) -> WorkerPoolExecutor`:
    - When `not is_live_client() and getattr(port, "noop", False)` (SSR): warn and return a closed no-op `WorkerPoolExecutor` (matching `use_worker()`).
    - When `shared=True`: return a ref-counted lease over a `RenderContext`-scoped `WorkerPoolExecutor` (rejecting conflicting `serializer` values with `ValueError`), releasing via `_register_before_destroy_chained` and shutting down when ref-count hits `0`.
    - When `shared=False`: create a dedicated `WorkerPoolExecutor` torn down on component destroy.
  - Standalone `async with WorkerPoolExecutor(...) as executor:` resolves `WORKER_PORT_KEY` (or `_WORKER_PEER_POOL_KEY`) from the active DI scope (or uses an explicit `port=`) and calls `await executor.shutdown(wait=True)` on `__aexit__`.

### 5. Unconditional CLI Auto-Emission Across Both Runtime Modes (`webcompy-cli`)
- **Decision**:
  - Do not add a build configuration toggle to `WebComPyBuildConfig`; `WorkerPoolExecutor` is a built-in framework primitive that is always available across all builds.
  - In `resolve_worker_scripts()` (`webcompy_cli/_workers.py`), unconditionally generate `_wc_executor-{hash8}.py` using `generate_worker_bootstrap_source("webcompy.worker._executor_worker", "executor_worker", use_files_zip=..., extra_wheel_filenames=...)` and register `"__webcompy_executor__": filename` in `worker_script_map` across **both `runtime_mode="pyodide"` and `runtime_mode="micropython-worker"`**.
  - **Zero Build-Time Import Overhead**: Generating `_wc_executor-{hash8}.py` uses pure string formatting and never imports `webcompy.worker` on CPython during `resolve_build_artifacts()`.
  - **Config Inheritance in Both Modes**:
    - `runtime_mode="pyodide"`: `BrowserWorkerPort` merges `<script type="py" config>` as Layer-1.
    - `runtime_mode="micropython-worker"`: MicroPython main-thread broker resolves `"__webcompy_executor__"` from `<meta name="webcompy-workers">` and inherits `wc-manifest["app_worker"]` as Layer-1 Pyodide config (no `<script type="py" config>` needed).
  - **Prebuild & PWA**: Existing `PrebuildManifest.worker_scripts` and PWA `precache="auto"` automatically serve and precache the lightweight `< 1 KB` `_wc_executor-{hash8}.py` script while keeping executor Pyodide startup 100% lazy.

### 6. Browserless Testing (`InProcessWorkerPort`)
- **Decision**:
  - When `InProcessWorkerPort.spawn()` or `_spawn_dedicated()` receives a descriptor with `worker.name == "__webcompy_executor__"` and no explicit override is registered, automatically resolve `webcompy.worker._executor_worker:executor_worker` even when `resolve_entrypoints=False`.

## Risks / Trade-offs

- **[Risk] Module import side effects when worker imports a page module containing a submitted function** → **Mitigation**: Change 1's `is_live_client()` returns `False` inside Executor Workers, preventing live-client initialization. Document clearly that submitted functions should live in pure compute modules and include the failing module name in `WorkerExecutionError`.
- **[Risk] WASM memory pressure from App Worker + multiple Executor Pyodide workers on mobile/low-memory browsers** → **Mitigation**: Default `min_workers=0` (lazy), default `max_workers` capped at `min(4, max(1, hardwareConcurrency - 1))`, and default `idle_timeout=60.0` seconds to reclaim idle workers automatically via `wc_peer_release` / `terminate()`.
- **[Risk] Existing unit tests asserting that zero-worker apps omit `<meta name="webcompy-workers">` and `/_webcompy-worker/`** → **Mitigation**: Update those CLI/HTML tests to reflect the always-emitted `"__webcompy_executor__"` script and meta entry.
- **[Risk] Dataclass reconstruction in `"codec"` mode for nested or generic dataclasses** → **Mitigation**: Document supported `"codec"` types clearly and provide `serializer="pickle"` as a zero-copy Transferable opt-in for arbitrary Python objects.
