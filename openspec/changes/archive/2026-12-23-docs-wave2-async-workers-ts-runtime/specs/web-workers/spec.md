# Spec Delta

## ADDED Requirements

### Requirement: WebWorker declarations and WorkerRegistry shall organize worker handlers [REQ-WORKER-001]

- **Boundary**: `api`

`WebWorker` and `WorkerRegistry` SHALL be lazily re-exported from `webcompy`. `WebWorker(name, script=None, entrypoint='', config=None, inherit_config=True)` SHALL own a procedure registry accepting `Procedure` and `StreamingProcedure` binds, default `inherit_config` to `True`, and raise `TypeError` for non-`bool` values. `WorkerRegistry` SHALL reject empty or duplicate names with `ValueError`.

#### Scenario: [API] Binding contracts to a WebWorker

- **WHEN** a `WebWorker("math")` is created and `Procedure` or `StreamingProcedure` implementations are bound via `worker.bind(contract, impl)` or `@worker.bind(contract)`
- **THEN** the implementations SHALL register on the worker procedure registry with contract signature validation
- **WHEN** a `Subscription` contract is bound
- **THEN** binding SHALL raise `WebComPyException`

#### Scenario: [API] WorkerRegistry enforces unique non-empty names

- **WHEN** two `WebWorker` instances sharing the same `name`, or an empty `name`, are registered on a `WorkerRegistry`
- **THEN** registration SHALL raise `ValueError`

#### Scenario: [API] inherit_config defaults to True and validates boolean input

- **WHEN** a `WebWorker("math")` is created without `inherit_config`, and another with `inherit_config=False`
- **THEN** `worker.inherit_config` SHALL be `True` for the first and `False` for the second
- **WHEN** a non-boolean value such as `inherit_config="yes"` or `inherit_config=1` is passed
- **THEN** construction SHALL raise `TypeError`

### Requirement: WorkerClient shall implement RpcTransport over WorkerConnection [REQ-WORKER-002]

- **Boundary**: `contract`

`WorkerClient` SHALL implement the RPC transport protocol over a `WorkerConnection`, sending framed requests for `Procedure`, `StreamingProcedure`, batch, and notify calls and correlating responses by request id. `subscribe()` SHALL raise `RpcError`; closing a stream SHALL send the stream-cancel frame for that request.

#### Scenario: [Contract] Unary Procedure call over WorkerClient

- **WHEN** a `Procedure` is invoked against a connected `WorkerClient`
- **THEN** the framed request SHALL be posted to the worker and the decoded typed result SHALL resolve the awaited call

#### Scenario: [Contract] StreamingProcedure and early cancellation

- **WHEN** a `StreamingProcedure` is iterated over `WorkerClient` and the caller closes the stream early
- **THEN** yielded items SHALL decode to the contract element type and closing SHALL send the stream-cancel frame to stop worker generation

#### Scenario: [Contract] Subscription is rejected on WorkerClient

- **WHEN** a `Subscription` contract is invoked with `WorkerClient`
- **THEN** `subscribe()` SHALL raise `RpcError` stating subscriptions are unsupported on worker transports

### Requirement: Worker entrypoint runtime shall dispatch single, batch, notify, and stream calls [REQ-WORKER-003]

- **Boundary**: `contract`

The worker entrypoint runtime (`run_worker`, `WorkerServer`) SHALL run with a worker-lifetime DI scope, multiplex channels via `attach_channel` / `detach_channel`, and attach directly to the host control port in Direct Pyodide workers. Each call SHALL dispatch in a child DI scope keyed by `(channel_id, req_id)`.

#### Scenario: [Contract] Dispatching single, batch, and notification frames in a worker

- **WHEN** the worker runtime receives framed single-request, batch-array, or id-less notification messages on an attached channel
- **THEN** it SHALL dispatch in a per-call child DI scope, emit no response for notifications, post framed results with transferables only to that channel's sender, and dispose the child scope after dispatch completes

#### Scenario: [Contract] Streaming dispatch honors stream cancellation

- **WHEN** a worker starts a `StreamingProcedure` task and subsequently receives a stream-cancel frame for that request id
- **THEN** the worker runtime SHALL cancel the active stream task and remove its tracking entry

#### Scenario: [Contract] Multi-channel multiplexing isolates overlapping request IDs and stream cancellation

- **WHEN** two channels attached via `attach_channel` concurrently send requests sharing the same integer `req_id` and one channel cancels its stream or detaches via `detach_channel`
- **THEN** streams SHALL be tracked by `(channel_id, req_id)`, responses SHALL reach only each requester's channel, and only the cancelling or detaching channel's stream SHALL stop

### Requirement: use_worker shall pool connections per RenderContext and return a closed handle in SSR [REQ-WORKER-004]

- **Boundary**: `api`

`use_worker(worker, shared=True)` SHALL resolve the worker port from the active `RenderContext`. Shared handles SHALL share one reference-counted connection until the last handle closes or the context disposes; dedicated handles SHALL close on unmount. With a no-op server port, it SHALL warn and return a closed handle without spawning.

#### Scenario: [API] Sibling components share one pooled worker connection per RenderContext

- **WHEN** two components in the same `RenderContext` call `use_worker(worker, shared=True)` and the first unmounts
- **THEN** both components SHALL share one underlying connection until the second unmounts or the `RenderContext` is disposed

#### Scenario: [API] SSR skips worker spawning via noop port

- **WHEN** `use_worker(worker)` runs during SSR with a no-op server worker port
- **THEN** no worker SHALL be spawned, the returned client SHALL report a closed SSR state, and awaiting RPC methods SHALL raise `RpcError`

### Requirement: Worker failures and teardown shall fail pending requests [REQ-WORKER-005]

- **Boundary**: `api`

When a worker errors, disconnects, or is closed, `WorkerClient` SHALL enter the closed state, cancel active streams, reject every pending request with `RpcError`, and reject later calls immediately with `RpcError`.

#### Scenario: [API] Pending futures fail on worker crash or premature close

- **WHEN** an in-flight RPC request awaits a worker response and the worker emits an error event or closes
- **THEN** the pending request SHALL reject with `RpcError` and later calls SHALL fail immediately with `RpcError`

### Requirement: CLI-bundled WebWorker entrypoints SHALL use dotted module:attr notation [REQ-WORKER-006]

- **Boundary**: `api`

`WebWorker.entrypoint` for CLI-bundled workers SHALL use dotted `<module>:<attr>` notation naming the exported `WebWorker` instance, e.g. `myapp.workers.math:worker`. Worker modules SHALL NOT call `run_worker()` at import; the generated bootstrap SHALL import the module and invoke `run_worker()` inside the worker.

#### Scenario: [API] Bundled worker module exports WebWorker without top-level run_worker

- **WHEN** a worker module defines `worker = WebWorker("math", entrypoint="myapp.workers.math:worker")` and binds contracts without a top-level `run_worker(worker)` call
- **THEN** the main application SHALL import `worker` on the main thread and server with no worker side effects, while the generated bootstrap SHALL invoke `run_worker(worker)` inside the worker

### Requirement: BrowserWorkerPort SHALL resolve omitted script URLs from HTML worker metadata [REQ-WORKER-007]

- **Boundary**: `contract`

When `worker.script` is non-empty, spawning SHALL use it directly. When it is `None` or empty, the browser worker port SHALL resolve `worker.name` through the host worker manifest, falling back to the `webcompy-workers` meta tag only when present, and SHALL raise `WebComPyException` naming the worker when no script URL is found.

#### Scenario: [Contract] Auto-resolving script URL from worker metadata on spawn

- **WHEN** `worker.script` is `None` and the page manifest worker entries map `worker.name` to a script URL
- **THEN** spawning SHALL delegate to the host worker bridge so the worker boots that script URL

#### Scenario: [Contract] Explicit script overrides metadata and missing metadata fails with worker name

- **WHEN** `worker.script` is `"/custom/worker.py"`
- **THEN** spawning SHALL use `/custom/worker.py` regardless of page metadata
- **WHEN** neither the manifest nor the meta tag provides a script URL or entrypoint for `worker.name`
- **THEN** spawning SHALL raise `WebComPyException` naming `worker.name`

### Requirement: BrowserWorkerPort SHALL merge base, metadata, and explicit worker configurations by default [REQ-WORKER-008]

- **Boundary**: `contract`

With `inherit_config=True`, spawning SHALL merge page base config, worker-config metadata, and `worker.config` in that order and pass the result to the host. Root-relative URLs SHALL resolve against the page origin; `js_modules` SHALL be a flat `{url: module_name}` map with `None` removals; an empty `packages` result SHALL omit the `packages` key.

#### Scenario: [Contract] WebWorker config adds packages while inheriting page files and runtime settings

- **WHEN** the page base config specifies `index_url`, `lockfile_url`, and `files` without `packages`, and `WebWorker("compute", script="/workers/compute.py", config={"packages": ["numpy"]})` is spawned with default `inherit_config=True`
- **THEN** the host SHALL merge `packages: ["numpy"]` onto the inherited page `index_url`, `lockfile_url`, and `files`

#### Scenario: [Contract] Worker config metadata layers between page config and WebWorker config

- **WHEN** a worker sets `config={"index_url": "https://cdn.jsdelivr.net/pyodide/v314.0.3/full/", "lockFileURL": None}` while the page runs with local runtime assets
- **THEN** the host SHALL boot the worker from the overridden `index_url` without the inherited lockfile URL

#### Scenario: [Contract] Malformed worker config metadata fails with worker name while absent metadata is ignored

- **WHEN** the worker-configs meta tag is absent or lacks an entry for `worker.name`
- **THEN** spawning SHALL proceed with the remaining layers and no error
- **WHEN** the meta tag contains invalid JSON, a non-object payload, or a non-object entry for `worker.name`
- **THEN** spawning SHALL raise `WebComPyException` naming `worker.name`

#### Scenario: [Contract] Flat js_modules merges across layers and rejects nested mappings

- **WHEN** `js_modules` is a flat `{url: module_name}` map, with optional `None` removals, across config layers
- **THEN** root-relative URL keys SHALL resolve against the page origin and entries SHALL shallow-merge, honoring `None` removals
- **WHEN** `js_modules` contains a nested mapping or a non-string, non-`None` value
- **THEN** spawning SHALL raise `WebComPyException` naming `worker.name`

#### Scenario: [Contract] Workers without external packages omit the packages key

- **WHEN** the base config, metadata, and `worker.config` provide no non-empty `packages`, or explicit `packages=[]` yields an empty list
- **THEN** the normalized worker config SHALL NOT contain a `"packages"` key

### Requirement: BrowserWorkerPort SHALL support full config replacement and decoupled base config discovery [REQ-WORKER-009]

- **Boundary**: `contract`

With `inherit_config=False`, spawning SHALL pass an isolated Pyodide config built only from `worker.config`, plus the page `index_url` fallback when `worker.config` supplies neither `index_url` nor `interpreter`. Inherited packages, files, and lockfile URLs SHALL NOT carry over.

#### Scenario: [Contract] inherit_config False replaces page and metadata config while preserving script resolution

- **WHEN** `worker.inherit_config` is `False` and `worker.config` specifies only `{"packages": ["numpy"]}`
- **THEN** the spawn options SHALL contain `index_url` and `packages: ["numpy"]` without page `files` or `lockfile_url`

#### Scenario: [Contract] Absent Pyodide page config degrades to empty base configuration

- **WHEN** the document contains no page manifest element and a worker provides config via the worker-configs meta tag or `WebWorker.config`
- **THEN** spawning SHALL fall back to origin-based defaults via the host without raising

### Requirement: Build-isolated worker dependencies shall reach workers without polluting main runtime state [REQ-WORKER-010]

- **Boundary**: `contract`

Build-resolved worker `packages`, archive `files`, and `lockfile_url` SHALL be emitted per worker in the page manifest worker entries, leaving eligible main builds in zero-`micropip` archive mode. The host SHALL pass each merged config to the worker boot entry so SSR, SSG, prebuilt, and standalone workers resolve local runtimes and wheels.

#### Scenario: [Contract] End-to-end zero-micropip main thread and lazy worker computation in browser

- **WHEN** an application uses an isolated worker dependency in its worker build config while main `dependencies` stays empty, and runs in a browser under `prod`, `generate`, or prebuild serving
- **THEN** page load SHALL initialize the main thread with zero `micropip` in `sys.modules` and SHALL NOT download worker archive files eagerly
- **WHEN** `use_worker()` is called
- **THEN** the worker SHALL spawn and import the worker-only dependency inside the worker

#### Scenario: [Contract] Standalone offline worker execution with zero external requests

- **WHEN** the application is built and served standalone with local WASM and runtime serving and a configured `base_url`
- **THEN** the host SHALL pass the local `index_url` and `lockfile_url` to the worker boot entry and worker execution SHALL succeed with zero requests to external CDN origins

### Requirement: External worker package entrypoints shall run in isolation across deployment modes [REQ-WORKER-011]

- **Boundary**: `contract`

An application registering `WebWorker(name, entrypoint="<ext_pkg>.<mod>:<attr>")` backed by an external worker build config SHALL execute that entrypoint inside the browser worker across SSR, SSG, prebuild, and standalone non-root `base_url` deployments, keeping external code and packages off the main thread.

#### Scenario: [Contract] Executing external worker package in browser across SSR, SSG, prebuild, and standalone modes

- **WHEN** a main app with empty main `dependencies` registers an external worker package depending on third-party packages and renders the UI in a browser
- **THEN** main-thread startup SHALL preserve zero-`micropip` archive boot without downloading external worker archives or packages eagerly
- **WHEN** `use_worker()` is invoked
- **THEN** the worker SHALL fetch its dependency archive, import the external entrypoint and its dependencies inside the worker, and return RPC results, with zero external CDN requests in standalone mode

### Requirement: inject_worker_peer shall establish main-brokered direct P2P MessageChannel transports between workers [REQ-WORKER-012]

- **Boundary**: `contract`

`inject_worker_peer(target, shared=True)` SHALL validate its arguments, reject self-targeting synchronously with `WebComPyException`, and return a lazy `WorkerClient`. On first transmission inside a worker, the main broker SHALL spawn or reuse the target and transfer a dedicated `MessageChannel`; later frames SHALL flow directly peer-to-peer.

#### Scenario: [Contract] Worker-to-worker P2P RPC shares a single target worker with main-thread use_worker

- **WHEN** a UI component acquires `use_worker(db_worker, shared=True)` and a separate compute worker calls `inject_worker_peer("local-db")` and invokes typed calls carrying `bytes` payloads
- **THEN** the broker SHALL attach a new channel to the single running `db_worker` instance instead of spawning a duplicate worker
- **WHEN** the handshake completes
- **THEN** RPC frames and transferable buffers SHALL travel directly between the workers without main-thread RPC relay, and shared peer sessions SHALL be pooled per target name for the caller worker's lifetime

#### Scenario: [Contract] Self-targeting and target spawn failures fail deterministically without deadlocking

- **WHEN** code inside worker `"alpha"` calls `inject_worker_peer("alpha")`
- **THEN** it SHALL raise `WebComPyException` synchronously
- **WHEN** the broker cannot resolve or spawn the target worker
- **THEN** the broker SHALL return a peer error and the awaited RPC call SHALL reject with `RpcError`

### Requirement: Reserved built-in executor worker SHALL execute top-level callables using the calling runtime's code and dependencies [REQ-WORKER-013]

- **Boundary**: `contract`

The reserved executor name `__webcompy_executor__` SHALL be rejected by `WorkerRegistry.register()` with `ValueError`, SHALL appear in the page manifest worker entries with role `executor`, and SHALL run through the built-in executor entrypoint without a generated per-app bootstrap module.

#### Scenario: [Contract] Executing a top-level function and functools.partial in the executor worker

- **WHEN** a caller submits a module-level `def` / `async def`, `classmethod`, `staticmethod`, or nested `functools.partial` to `WorkerPoolExecutor`
- **THEN** the executor worker SHALL import the target module, invoke the callable with unpacked arguments, and resolve the caller's future with the return value

#### Scenario: [Contract] Rejecting non-importable callables synchronously at submit time

- **WHEN** a caller passes a `lambda`, a nested `<locals>` closure, or a `__main__`-defined function to `submit()`
- **THEN** `submit()` SHALL raise `TypeError` synchronously without enqueueing a task or spawning a worker

#### Scenario: [Contract] User registration cannot shadow the reserved executor name

- **WHEN** application code registers `WebWorker("__webcompy_executor__", entrypoint="my_app.w:w")`
- **THEN** `WorkerRegistry.register()` SHALL raise `ValueError`

#### Scenario: [Contract] Remote exceptions surface structured WorkerExecutionError metadata

- **WHEN** a submitted callable raises an unhandled exception inside the executor worker
- **THEN** the caller's future SHALL reject with `WorkerExecutionError` exposing `remote_type`, `remote_message`, and `remote_traceback`

### Requirement: WorkerPoolExecutor SHALL support Transferable codec and opt-in pickle serialization modes [REQ-WORKER-014]

- **Boundary**: `api`

`WorkerPoolExecutor` SHALL default to `serializer="codec"`, transferring binary leaves (`bytes`, `bytearray`, `memoryview`) and dataclass values as transferable sidecar buffers without base64. With `serializer="pickle"`, payloads SHALL be pickled and carried in the same transferable buffers.

#### Scenario: [API] Binary and dataclass payloads round-trip in default codec mode

- **WHEN** a `dataclass` containing a `bytes` field is passed to and returned from a function via `WorkerPoolExecutor(serializer="codec")`
- **THEN** the binary payload SHALL be transferred via sidecar buffers without base64 and the caller SHALL receive a reconstructed `dataclass` instance

#### Scenario: [API] Arbitrary picklable objects round-trip in opt-in pickle mode

- **WHEN** a custom picklable object is submitted to `WorkerPoolExecutor(serializer="pickle")`
- **THEN** the pickled bytes SHALL be transferred via binary buffers and the caller SHALL receive an equal unpickled instance

### Requirement: use_worker_executor SHALL bind executor pool lifecycles to RenderContext and return a closed handle in SSR [REQ-WORKER-015]

- **Boundary**: `api`

`use_worker_executor(shared=True)` SHALL resolve the worker port from the `RenderContext`, share one reference-counted pool across sibling components (rejecting conflicting `serializer` values with `ValueError`), and dispose it on last unmount or context disposal. In SSR it SHALL warn and return a closed executor.

#### Scenario: [API] Shared executor pool shuts down on last component unmount or RenderContext disposal

- **WHEN** two components in the same `RenderContext` call `use_worker_executor(shared=True)` and the first unmounts
- **THEN** the pool SHALL remain active for the second component until the second unmounts or `RenderContext.dispose()` closes all worker slots

#### Scenario: [API] SSR returns a closed executor without spawning workers

- **WHEN** `use_worker_executor()` runs during SSR with a no-op server worker port
- **THEN** no workers SHALL be spawned and calling `submit()` on the returned executor SHALL raise `RpcError`

### Requirement: webcompy.worker SHALL provide a generic leaf_worker_guard ContextVar hook checked by WorkerPoolExecutor [REQ-WORKER-016]

- **Boundary**: `api`

`leaf_worker_guard(reason="leaf worker")` SHALL mark the current context as a terminal leaf scope. While active, constructing `WorkerPoolExecutor` or submitting work (including via `use_worker_executor`) SHALL raise `RuntimeError` naming the guard reason before any spawn.

#### Scenario: [API] WorkerPoolExecutor rejects nested invocation inside an active leaf_worker_guard

- **WHEN** a worker handler runs inside `with leaf_worker_guard("SqliteWorkerConnection"):` and attempts to construct `WorkerPoolExecutor` or call `submit(...)`
- **THEN** `RuntimeError` naming the active guard SHALL be raised before spawning or dispatching to any pool slot
- **WHEN** the `leaf_worker_guard` block exits
- **THEN** `WorkerPoolExecutor` calls outside the leaf context SHALL proceed normally

### Requirement: Worker framing shall offload binary leaves via Transferable sidecar buffers without base64 [REQ-WORKER-017]

- **Boundary**: `contract`

Worker framing SHALL extract `bytes`, `bytearray`, and `memoryview` leaves into ordered transferable sidecar buffers recorded by JSON Pointer in a `bin` map beside the `rpc` payload, without base64 encoding and without mutating `BUILTIN_META_TAGS`.

#### Scenario: [Contract] Binary payloads avoid base64 overhead and round-trip with preserved types

- **WHEN** parameters or return values contain `bytes`, `bytearray`, or `memoryview` values at top level or nested inside containers or dataclasses
- **THEN** each binary value SHALL be extracted into the transfer buffer list with a JSON Pointer entry and rehydrated on receipt without base64 encoding

#### Scenario: [Contract] Non-binary payloads pass empty transfer buffer lists

- **WHEN** a request or response contains no `bytes`, `bytearray`, or `memoryview` leaves
- **THEN** the transfer buffer list SHALL be empty and `BUILTIN_META_TAGS` SHALL remain unchanged

### Requirement: WorkerPoolExecutor SHALL manage dedicated Pyodide worker slots with lazy scale-up, idle reclamation, and hard cancellation [REQ-WORKER-018]

- **Boundary**: `api`

`WorkerPoolExecutor` SHALL run each task on a dedicated worker slot, one task per slot with FIFO queueing, lazy scale-up from zero, idle reclamation above `min_workers`, and hard cancellation via `cancel(force=True)`. Default `max_workers` SHALL be `max(1, min(4, hardwareConcurrency - 1))`, falling back to `2`.

#### Scenario: [API] Parallel execution respects max_workers and lazy scale-up

- **WHEN** `WorkerPoolExecutor()` is created with `max_workers=None`
- **THEN** `max_workers` SHALL default to `max(1, min(4, hardwareConcurrency - 1))`, falling back to `2`
- **WHEN** a `WorkerPoolExecutor(max_workers=2, min_workers=0)` is created and four tasks are submitted concurrently
- **THEN** zero workers SHALL exist before the first `submit()` or `warm_up()`, at most two dedicated connections SHALL run at once, and the remaining tasks SHALL run from the FIFO queue as slots free up

#### Scenario: [API] Hard cancellation terminates an in-flight CPU task without breaking other slots

- **WHEN** two long-running tasks run on a 2-worker pool and `fut1.cancel(force=False)` is called
- **THEN** the call SHALL return `False` and leave `fut1` running
- **WHEN** `fut1.cancel(force=True)` is called on the in-flight task
- **THEN** `fut1` SHALL become cancelled, its backing connection SHALL terminate immediately, `fut2` SHALL complete normally, and later queued tasks SHALL spawn a fresh replacement slot

#### Scenario: [API] Idle workers above min_workers are reclaimed after idle_timeout

- **WHEN** a pool with `min_workers=0` finishes all tasks and stays idle past `idle_timeout`
- **THEN** the idle worker connections SHALL close automatically

#### Scenario: [API] Worker crash fails only the active task and preserves pool health

- **WHEN** an executor worker crashes while running a task and additional tasks remain queued
- **THEN** the active task's future SHALL fail with `RpcError` or `WorkerExecutionError`, the dead slot SHALL be discarded, and queued tasks SHALL continue on healthy replacement slots

## REMOVED Requirements

### Requirement: WebWorker declarations and WorkerRegistry shall organize worker handlers
**Reason**: Refreshed in place with ID and boundary; body compressed and private symbols removed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-001`).

### Requirement: WorkerClient shall implement RpcTransport over WorkerConnection
**Reason**: Refreshed in place with ID and boundary; body compressed and private symbols removed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-002`).

### Requirement: Worker entrypoint runtime shall dispatch single, batch, notify, and stream calls
**Reason**: Refreshed in place with ID and boundary; body compressed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-003`).

### Requirement: use_worker shall pool connections per RenderContext and degrade safely in SSR
**Reason**: Refreshed in place with ID and boundary; vague word removed from title and body.
**Migration**: See `REQ-WORKER-004` (“use_worker shall pool connections per RenderContext and return a closed handle in SSR”).

### Requirement: Worker failures and teardown shall fail pending requests cleanly
**Reason**: Refreshed in place with ID and boundary; vague word removed from title.
**Migration**: See `REQ-WORKER-005` (“Worker failures and teardown shall fail pending requests”).

### Requirement: CLI-bundled WebWorker entrypoints SHALL use dotted module:attr notation
**Reason**: Refreshed in place with ID and boundary; body compressed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-006`).

### Requirement: BrowserWorkerPort SHALL resolve omitted script URLs from HTML worker metadata
**Reason**: Refreshed in place with ID and boundary; body compressed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-007`).

### Requirement: BrowserWorkerPort SHALL merge base, metadata, and explicit worker configurations by default
**Reason**: Refreshed in place with ID and boundary; body compressed under the length limit with detail moved to scenarios; legacy runtime term removed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-008`).

### Requirement: BrowserWorkerPort SHALL support full config replacement and decoupled base config discovery
**Reason**: Refreshed in place with ID and boundary; body compressed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-009`).

### Requirement: Build-isolated worker dependencies shall reach workers without polluting main runtime state
**Reason**: Refreshed in place with ID and boundary; body compressed and vague words removed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-010`).

### Requirement: External worker package entrypoints shall run in isolation across deployment modes
**Reason**: Refreshed in place with ID and boundary; body compressed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-011`).

### Requirement: inject_worker_peer shall establish main-brokered direct P2P MessageChannel transports between workers
**Reason**: Refreshed in place with ID and boundary; body compressed under the length limit with detail moved to scenarios.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-012`).

### Requirement: Reserved built-in executor worker SHALL execute top-level callables using the calling runtime's code and dependencies
**Reason**: Refreshed in place with ID and boundary; source path and private symbols removed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-013`).

### Requirement: WorkerPoolExecutor SHALL support Transferable codec and opt-in pickle serialization modes
**Reason**: Refreshed in place with ID and boundary; private symbols removed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-014`).

### Requirement: use_worker_executor SHALL bind executor pool lifecycles to RenderContext and degrade safely in SSR
**Reason**: Refreshed in place with ID and boundary; vague word removed from title and body.
**Migration**: See `REQ-WORKER-015` (“use_worker_executor SHALL bind executor pool lifecycles to RenderContext and return a closed handle in SSR”).

### Requirement: webcompy.worker SHALL provide a generic leaf_worker_guard ContextVar hook checked by WorkerPoolExecutor
**Reason**: Refreshed in place with ID and boundary; body compressed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-016`).

### Requirement: Worker framing shall offload binary leaves via Transferable sidecar buffers without base64
**Reason**: Refreshed in place with ID and boundary; private module paths removed, frame shape retained.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-017`).

### Requirement: WorkerPoolExecutor SHALL manage dedicated Pyodide worker slots with lazy scale-up, idle reclamation, and hard cancellation
**Reason**: Refreshed in place with ID and boundary; private symbols removed and body compressed.
**Migration**: See the ADDED requirement with the same title (`REQ-WORKER-018`).
