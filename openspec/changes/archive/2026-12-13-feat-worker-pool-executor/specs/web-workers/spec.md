## ADDED Requirements

### Requirement: Reserved built-in executor worker SHALL execute top-level callables using the calling runtime's code and dependencies

`webcompy.worker` SHALL define reserved `EXECUTOR_WORKER_NAME = "__webcompy_executor__"` (`webcompy.worker._executor_worker:executor_worker`, `inherit_config=True`), rejected by `WorkerRegistry.register()` with `ValueError`. It SHALL inherit the calling Pyodide runtime's config (`<script type="py" config>` or `wc-manifest["app_worker"]`), resolve `(module, qualname)` callables inside a per-call `DIScope` + `AsyncExitStack`, and return results or `WorkerExecutionError`.

#### Scenario: Executing a top-level function and functools.partial in the executor worker

- **WHEN** a caller submits a module-level `def`/`async def` function, `classmethod`, `staticmethod`, or nested `functools.partial` (such as `my_app.compute:score_chunk`) to `WorkerPoolExecutor`
- **THEN** the executor worker SHALL import `my_app.compute` via `importlib.import_module`, resolve `score_chunk`, invoke it with the unpacked arguments, and resolve the caller's `WorkerFuture` with the return value

#### Scenario: Rejecting non-importable callables synchronously at submit time

- **WHEN** a caller passes a `lambda`, nested `<locals>` closure, or `__main__`-defined function to `WorkerPoolExecutor.submit()`
- **THEN** `submit()` SHALL raise `TypeError` synchronously without enqueueing a task or spawning a worker

#### Scenario: User registration cannot shadow the reserved executor name

- **WHEN** application code calls `app.workers.register(WebWorker("__webcompy_executor__", entrypoint="my_app.w:w"))`
- **THEN** `WorkerRegistry.register()` SHALL raise `ValueError`

#### Scenario: Remote exceptions surface structured WorkerExecutionError metadata

- **WHEN** a submitted callable raises an unhandled exception inside the executor worker
- **THEN** the caller's `WorkerFuture` SHALL reject with `WorkerExecutionError` exposing `remote_type`, `remote_message`, and `remote_traceback`

### Requirement: WorkerPoolExecutor SHALL manage dedicated multi-worker slots with lazy scale-up, idle reclamation, and hard cancellation

`webcompy.worker` SHALL expose `WorkerPoolExecutor`, `WorkerFuture`, `WorkerExecutionError`, and `as_completed` over `_WorkerPool`. Each slot SHALL acquire a dedicated `WorkerConnection` (`acquire_dedicated()`, `_PeerClientPool.acquire(..., shared=False)`, or `wc_peer_request(shared=False)`), run one task at a time with FIFO queueing, scale lazily (`min_workers=0`, `max_workers` capped by `hardwareConcurrency`), reclaim idle slots, and honor `cancel(force=True)`.

#### Scenario: Parallel execution respects max_workers and lazy scale-up across both runtime modes

- **WHEN** `WorkerPoolExecutor()` is created with `max_workers=None`, it SHALL default `max_workers` to `max(1, min(4, hardwareConcurrency - 1))` (falling back to `2`)
- **WHEN** a `WorkerPoolExecutor(max_workers=2, min_workers=0)` is created in either `pyodide` or `micropython-worker` mode
- **THEN** zero workers SHALL be spawned until the first `submit()` or `warm_up()` call
- **WHEN** 4 tasks are submitted concurrently
- **THEN** at most 2 dedicated worker connections SHALL be spawned simultaneously (over direct P2P `MessageChannel`s in `micropython-worker` mode) and the remaining 2 tasks SHALL execute from the FIFO queue as slots become idle

#### Scenario: Hard cancellation terminates an in-flight CPU task without breaking other slots

- **WHEN** two long-running tasks are executing concurrently on a 2-worker pool and `fut1.cancel(force=False)` is called
- **THEN** `cancel(force=False)` SHALL return `False` and leave `fut1` running
- **WHEN** `fut1.cancel(force=True)` is called on the in-flight task
- **THEN** `fut1` SHALL transition to cancelled, its backing `WorkerConnection` SHALL be closed/terminated immediately (`py_worker.terminate()` / `wc_peer_release`), `fut2` SHALL complete normally, and subsequent queued tasks SHALL spawn a fresh replacement slot

#### Scenario: Idle workers above min_workers are reclaimed after idle_timeout

- **WHEN** a pool with `min_workers=0` and `idle_timeout=0.5` finishes all tasks and remains idle for longer than `0.5` seconds
- **THEN** the idle worker connections SHALL be closed automatically to release WASM memory

#### Scenario: Worker crash fails only the active task and preserves pool health

- **WHEN** an executor worker crashes unexpectedly while running a task and additional tasks remain queued
- **THEN** the active task's `WorkerFuture` SHALL fail with `RpcError` (or `WorkerExecutionError`), the dead slot SHALL be discarded, and queued tasks SHALL continue on healthy replacement slots

### Requirement: WorkerPoolExecutor SHALL support Transferable codec and opt-in pickle serialization modes

`WorkerPoolExecutor` SHALL default to `serializer="codec"`, encoding payloads via `_FrameBuilder` with zero-copy `Transferable` offloading (`bytes`, `bytearray`, `memoryview`) and dataclass reconstruction. With `serializer="pickle"`, payloads SHALL be pickled and transported via `_FrameBuilder` as zero-copy `Transferable` `ArrayBuffer`s without base64. In `micropython-worker` mode, binaries SHALL travel directly via P2P `MessageChannel`s without main-thread relay.

#### Scenario: Binary and dataclass payloads round-trip zero-copy in default codec mode

- **WHEN** a `dataclass` containing a `bytes` field is passed to and returned from a function via `WorkerPoolExecutor(serializer="codec")`
- **THEN** the binary payload SHALL be transferred via sidecar `Transferable` buffers without base64 encoding and the caller SHALL receive a reconstructed instance of the original `dataclass`

#### Scenario: Arbitrary picklable objects round-trip in opt-in pickle mode

- **WHEN** a custom picklable Python object is submitted to `WorkerPoolExecutor(serializer="pickle")`
- **THEN** the pickled bytes SHALL be transferred via `_FrameBuilder` binary buffers and the caller SHALL receive an equal unpickled instance

### Requirement: use_worker_executor SHALL bind executor pool lifecycles to RenderContext and degrade safely in SSR

`use_worker_executor(*, max_workers=None, min_workers=0, idle_timeout=60.0, serializer="codec", shared=True)` SHALL resolve `WORKER_PORT_KEY` from `RenderContext`. With `shared=True`, sibling components SHALL share a ref-counted pool (rejecting `serializer` conflicts with `ValueError`) disposed on last unmount or `RenderContext.dispose()`. With `shared=False`, disposal occurs on unmount. In SSR (`not is_live_client()`, `port.noop`), it SHALL warn and return a closed executor.

#### Scenario: Shared executor pool shuts down on last component unmount or RenderContext disposal

- **WHEN** two components in the same `RenderContext` call `use_worker_executor(shared=True)` and the first unmounts
- **THEN** the pool SHALL remain active for the second component until the second unmounts or `RenderContext.dispose()` closes all worker slots

#### Scenario: SSR returns a closed no-op executor without spawning workers

- **WHEN** `use_worker_executor()` runs during SSR with `ServerWorkerPort` (`noop == True`)
- **THEN** no workers SHALL be spawned and calling `submit()` on the returned executor SHALL raise `RpcError`
