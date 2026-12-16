# Web Workers Specification

## Purpose

Define the core `webcompy.worker` runtime for declaring dedicated Python Web Workers, executing RPC and streaming calls across worker boundaries with zero-copy `Transferable` binary framing, running worker entrypoints, and managing per-`RenderContext` pooled worker lifetimes.

## Requirements

### Requirement: WebWorker declarations and WorkerRegistry shall organize worker handlers

`webcompy.worker` SHALL expose `WebWorker` and `WorkerRegistry` (lazily re-exported from `webcompy`). `WebWorker(name, *, script=None, entrypoint="", config=None, inherit_config=True)` SHALL own a dedicated `ProcedureRegistry` (`worker.rpc` and `worker.bind`) supporting `Procedure` and `StreamingProcedure` contracts, expose `worker.inherit_config`, default `inherit_config` to `True`, and raise `TypeError` when `inherit_config` is not a `bool`. `WorkerRegistry` SHALL register uniquely named non-empty workers, resolve workers by name, and reject duplicate names.

#### Scenario: Binding contracts to a WebWorker

- **WHEN** a `WebWorker("math")` is created and `Procedure` or `StreamingProcedure` implementations are bound via `worker.bind(contract, impl)` or `@worker.bind(contract)`
- **THEN** the implementations SHALL register on `worker.rpc` with contract signature validation

#### Scenario: WorkerRegistry enforces unique non-empty names

- **WHEN** two `WebWorker` instances sharing the same `name` or an empty `name` are registered on a `WorkerRegistry`
- **THEN** `WorkerRegistry.register()` SHALL raise `ValueError`

#### Scenario: inherit_config defaults to True and validates boolean input

- **WHEN** a `WebWorker("math")` is created without passing `inherit_config`
- **THEN** `worker.inherit_config` SHALL be `True`
- **WHEN** `WebWorker("math", inherit_config=False)` is created
- **THEN** `worker.inherit_config` SHALL be `False`
- **WHEN** a non-boolean value such as `inherit_config="yes"` or `inherit_config=1` is passed
- **THEN** `WebWorker(...)` SHALL raise `TypeError`

### Requirement: WorkerClient shall implement RpcTransport over WorkerConnection

`WorkerClient` SHALL implement `RpcTransport` backed by a `WorkerConnection`. It SHALL execute `Procedure`, `StreamingProcedure`, `batch()`, and `notify()` calls by encoding envelopes via `webcompy.rpc._envelope`, framing outbound payloads over the connection, correlating responses by request `id`, and decoding typed results and stream items. `WorkerClient.subscribe()` SHALL raise `RpcError`, and `RpcStream.close()` SHALL emit `STREAM_CANCEL_METHOD`.

#### Scenario: Unary Procedure call over WorkerClient

- **WHEN** a `Procedure` is invoked against a connected `WorkerClient`
- **THEN** the framed JSON-RPC request SHALL be posted to the worker and the decoded typed result SHALL resolve the awaited call

#### Scenario: StreamingProcedure and early cancellation

- **WHEN** a `StreamingProcedure` is iterated over `WorkerClient` and the caller closes the `RpcStream` early
- **THEN** yielded items SHALL decode to the contract element type and closing the stream SHALL send `STREAM_CANCEL_METHOD` to cancel worker generation

#### Scenario: Subscription is rejected on WorkerClient

- **WHEN** a `Subscription` contract is invoked with `WorkerClient`
- **THEN** `WorkerClient.subscribe()` SHALL raise `RpcError` indicating subscriptions are unsupported on worker transports

### Requirement: Worker framing shall offload binary leaves via Transferable sidecar buffers

`webcompy.worker._codec` SHALL delegate `_FrameBuilder`, `pack_frame`, and `unpack_frame` to `webcompy.rpc._binary_codec`, extracting `bytes`, `bytearray`, and `memoryview` leaves into ordered sidecar buffers paired with an RFC 6901 JSON Pointer `"bin"` map (`{"rpc": ..., "bin": ...}`) without mutating `BUILTIN_META_TAGS`, enabling zero-copy `Transferable` relay of server WCPB `bytes` from an App Worker directly to peer workers without MicroPython main-thread binary relay.

#### Scenario: Binary payloads avoid base64 overhead and round-trip with preserved types

- **WHEN** parameters or return values contain `bytes`, `bytearray`, or `memoryview` values at top-level or nested inside containers or dataclasses
- **THEN** the shared codec SHALL extract each binary value into the transfer buffer list with a JSON Pointer entry and rehydrate it on receipt without base64 encoding

#### Scenario: Non-binary payloads pass empty transfer buffer lists

- **WHEN** a request or response contains no `bytes`, `bytearray`, or `memoryview` leaves
- **THEN** the transfer buffer list SHALL be empty and `BUILTIN_META_TAGS` metadata SHALL remain unchanged

#### Scenario: Hybrid App Worker relays WCPB binary payloads zero-copy to peer workers without MicroPython main-thread involvement

- **WHEN** an application running in `runtime_mode="micropython-worker"` receives a binary `WCPB` response in the Pyodide App Worker and passes its `bytes` payload to a `WebWorker` or `WorkerPoolExecutor`
- **THEN** the binary payload SHALL transfer directly over the P2P `MessageChannel` as a `Transferable` `ArrayBuffer` without traversing the MicroPython main thread

### Requirement: Worker entrypoint runtime shall dispatch single, batch, notify, and stream calls

`webcompy.worker` SHALL expose a worker entrypoint runtime (`run_worker` / `WorkerServer`) that owns a worker-lifetime `DIScope` (`server.di_scope`), supports multiplexing multiple logical channels via `server.attach_channel(send) -> int` and `server.detach_channel(channel_id) -> None` (with optional constructor `send` attached as channel `0`), negotiates the main-thread `MessageChannel` handoff (`wc_init`) and peer `MessagePort` attachments (`wc_peer_attach`) in PyScript workers, processes incoming framed single requests, batch arrays, notifications, streaming calls, and `STREAM_CANCEL_METHOD` notifications per `channel_id` using `webcompy.rpc._dispatch` inside a per-call child `DIScope` providing `contextlib.AsyncExitStack`, keys active streams by `(channel_id, req_id)`, and posts framed responses with extracted transfer buffers back solely to the originating channel's sender.

#### Scenario: Dispatching single, batch, and notification frames in a worker

- **WHEN** the worker runtime receives framed single-request, batch-array, or id-less notification messages on an attached channel
- **THEN** it SHALL enter a per-call child `DIScope` with an `AsyncExitStack`, invoke `dispatch_payload` against the worker's `ProcedureRegistry`, emit no response for notifications, post framed results with transferables solely to that channel's sender for requests and batches, and await `AsyncExitStack.aclose()` before disposing the child `DIScope`

#### Scenario: Streaming dispatch honors STREAM_CANCEL_METHOD

- **WHEN** a worker starts a `StreamingProcedure` task via `run_stream_call` and subsequently receives `STREAM_CANCEL_METHOD` for that request `id`
- **THEN** the worker runtime SHALL cancel the active stream task and clean up its tracking entry

#### Scenario: Multi-channel multiplexing isolates overlapping request IDs and stream cancellation

- **WHEN** two independent `WorkerClient` channels attached via `attach_channel` concurrently send unary or `StreamingProcedure` requests sharing the same integer `req_id` (e.g. `1`) and one channel emits `STREAM_CANCEL_METHOD` for `id=1` or detaches via `detach_channel`
- **THEN** `WorkerServer` SHALL track streams by `(channel_id, req_id)`, deliver responses and stream items exclusively to each requester's channel, and cancel only the cancelling or detaching channel's stream while the other channel's stream continues uninterrupted

### Requirement: use_worker shall pool connections per RenderContext and degrade safely in SSR

`use_worker(worker, *, shared=True)` SHALL resolve `WORKER_PORT_KEY` from the active `RenderContext`. With `shared=True`, it SHALL share ref-counted connections via DI-scoped `_WorkerClientPool` (`_WORKER_CLIENT_POOL_KEY`) and release leases via `_register_before_destroy_chained`; with `shared=False`, it SHALL close dedicated connections on unmount. During SSR with `port.noop == True`, it SHALL return a closed SSR handle.

#### Scenario: Sibling components share one pooled worker connection per RenderContext

- **WHEN** two components inside the same `RenderContext` call `use_worker(worker, shared=True)` and the first unmounts
- **THEN** both components SHALL share one underlying `WorkerConnection` until the second component unmounts or the `RenderContext` is disposed

#### Scenario: SSR skips worker spawning via noop port

- **WHEN** `use_worker(worker)` runs during SSR with `ServerWorkerPort` (`noop == True`)
- **THEN** no worker SHALL be spawned and the returned `WorkerClient` SHALL report a closed/SSR state while raising `RpcError` if RPC methods are awaited during SSR

### Requirement: Worker failures and teardown shall fail pending requests cleanly

When a worker throws an uncaught runtime error, disconnects unexpectedly, or is closed explicitly, `WorkerClient` SHALL transition to a closed state, cancel active streams, reject all pending RPC futures with `RpcError`, and refuse subsequent calls immediately with `RpcError`.

#### Scenario: Pending futures fail on worker crash or premature close

- **WHEN** an in-flight RPC request is awaiting a worker response and the worker emits an error event or closes
- **THEN** the pending future SHALL reject with `RpcError` and subsequent `call()` attempts SHALL fail immediately without hanging

### Requirement: CLI-bundled WebWorker entrypoints SHALL use dotted module:attr notation

`WebWorker.entrypoint` for CLI-bundled workers SHALL use dotted `<module>:<attr>` notation referencing the exported `WebWorker` instance (for example, `myapp.workers.math:worker`). Worker modules using CLI bundling SHALL NOT execute `run_worker()` at module import time because the generated bootstrap script imports the target and invokes `run_worker()` after configuring runtime paths.

#### Scenario: Bundled worker module exports WebWorker without top-level run_worker

- **WHEN** a worker module defines `worker = WebWorker("math", entrypoint="myapp.workers.math:worker")` and binds contracts without calling `run_worker(worker)` at top level
- **THEN** the main application imports `worker` safely on main thread and server without side effects while the CLI-generated bootstrap script invokes `run_worker(worker)` inside the PyWorker

### Requirement: BrowserWorkerPort SHALL resolve omitted script URLs from HTML worker metadata

When `worker.script` is non-empty, `BrowserWorkerPort.spawn()` SHALL use it directly. When `worker.script` is `None` or empty, `BrowserWorkerPort.spawn()` SHALL parse `<meta name="webcompy-workers">` in the document and resolve the URL for `worker.name`, raising `WebComPyException` if the metadata element or worker entry is absent.

#### Scenario: Auto-resolving script URL from worker metadata on spawn

- **WHEN** `BrowserWorkerPort.spawn(worker)` runs for `WebWorker("math", entrypoint="myapp.workers.math:worker")` where `script=None`
- **AND** the document includes `<meta name="webcompy-workers" content='{"math": "/_webcompy-worker/math-1234abcd.py"}'>`
- **THEN** `BrowserWorkerPort.spawn()` SHALL spawn `PyWorker` using that resolved URL

#### Scenario: Explicit script overrides metadata and missing metadata fails clearly

- **WHEN** `worker.script` is explicitly set (e.g. `"/custom/worker.py"`)
- **THEN** `BrowserWorkerPort.spawn()` SHALL spawn using `/custom/worker.py` regardless of `<meta name="webcompy-workers">`
- **WHEN** `worker.script` is `None` and `<meta name="webcompy-workers">` is missing or lacks `worker.name`
- **THEN** `BrowserWorkerPort.spawn()` SHALL raise `WebComPyException` naming `worker.name`

### Requirement: BrowserWorkerPort SHALL merge base, metadata, and explicit worker configurations by default

When spawning a worker whose `inherit_config` is `True` (or omitted on a custom `WorkerDescriptor`), `BrowserWorkerPort.spawn()` SHALL assemble the worker PyScript configuration by merging up to three layers in ascending precedence: (1) the decoupled base runtime configuration discovered from the page, (2) the per-worker entry for `worker.name` in `<meta name="webcompy-worker-configs">` if present, and (3) `worker.config` if not `None`. Before merging, root-relative leading-`/` URLs (excluding protocol-relative `//` URLs) in `interpreter`, `lockFileURL`, `packages` entries, `files` mapping keys, and `js_modules` sub-mapping keys SHALL be resolved against `window.location.origin`. Across layers, `files` mappings SHALL be shallow-merged, nested mappings such as `js_modules` SHALL shallow-merge their sub-mappings, `packages` SHALL form an ordered deduplicated union, scalar keys (`interpreter`, `lockFileURL`, `sync_main_only`, `experimental_create_proxy`, and other scalars) SHALL be overridden by higher layers (with an explicit `None` value clearing an inherited key), empty `packages` lists SHALL be omitted rather than serialized as `[]` so workers without external packages preserve zero-`micropip` startup, and `sync_main_only` / `experimental_create_proxy` SHALL default to `True` / `"auto"` when unset. If `<meta name="webcompy-worker-configs">` is present and non-empty, malformed JSON, non-object top-level JSON, or a non-mapping entry for `worker.name` SHALL raise `WebComPyException` naming `worker.name`.

#### Scenario: WebWorker config adds packages while inheriting page files and runtime settings

- **WHEN** the page's `<script type="py" config>` specifies `"interpreter"`, `"lockFileURL"`, and `"files": {"/_webcompy-app-package/app.zip": "./*"}` without `"packages"`
- **AND** `WebWorker("compute", script="/workers/compute.py", config={"packages": ["numpy"]})` (with default `inherit_config=True`) is spawned
- **THEN** `BrowserWorkerPort.spawn()` SHALL pass PyWorker a config retaining the page's normalized `"interpreter"`, `"lockFileURL"`, and `"files"` alongside `"packages": ["numpy"]`

#### Scenario: Worker config metadata layers between page config and WebWorker config

- **WHEN** the document contains `<meta name="webcompy-worker-configs" content='{"compute":{"packages":["numpy","/_webcompy-assets/packages/numpy.whl"],"files":{"/_webcompy-app-package/worker_compute_deps.zip":"./_wc_worker_deps/*"},"lockFileURL":"/_pyscript/worker-lock.json"}}'>`
- **AND** `WebWorker("compute", script="/workers/compute.py", config={"packages": ["/_webcompy-assets/packages/numpy.whl", "scipy"], "files": {"/extra.py": "./extra.py"}})` is spawned
- **THEN** `BrowserWorkerPort.spawn()` SHALL pass merged `files` containing base, metadata, and `WebWorker.config` entries, deduplicated normalized `packages` preserving order, the metadata `lockFileURL`, and explicit `worker.script` precedence without requiring `<meta name="webcompy-workers">`

#### Scenario: Malformed worker config metadata fails with worker name while unrelated entries are ignored

- **WHEN** `<meta name="webcompy-worker-configs">` is absent or lacks an entry for `worker.name`
- **THEN** `BrowserWorkerPort.spawn()` SHALL proceed cleanly using the remaining layers
- **WHEN** `<meta name="webcompy-worker-configs">` contains invalid JSON, a non-object JSON payload, or a non-object value for `worker.name`
- **THEN** `BrowserWorkerPort.spawn()` SHALL raise `WebComPyException` naming `worker.name`

#### Scenario: Workers without external packages omit the packages key

- **WHEN** neither the base runtime config, `<meta name="webcompy-worker-configs">`, nor `worker.config` provides non-empty `packages` (or when explicit `packages=[]` yields an empty list)
- **THEN** the normalized PyWorker config dictionary SHALL NOT contain a `"packages"` key

### Requirement: BrowserWorkerPort SHALL support full config replacement and decoupled base config discovery

When `inherit_config=False`, `BrowserWorkerPort.spawn()` SHALL skip both base runtime config discovery and `<meta name="webcompy-worker-configs">` lookup, normalizing only `worker.config` (or `{}` when `None`) with origin URL resolution and `sync_main_only=True` / `experimental_create_proxy="auto"` defaults while still resolving omitted `worker.script` via `<meta name="webcompy-workers">`. Base runtime config discovery SHALL query only `script[type="py"][config]` (ignoring non-Pyodide script elements such as `type="mpy"`) and SHALL fall back cleanly to `{}` when absent so workers configured through `<meta name="webcompy-worker-configs">` or `WebWorker.config` continue to spawn.

#### Scenario: inherit_config False replaces page and metadata config while preserving script resolution

- **WHEN** the page contains `<script type="py" config>` and `<meta name="webcompy-worker-configs">` entries for `"isolated"` alongside `<meta name="webcompy-workers">`
- **AND** `WebWorker("isolated", entrypoint="app.workers:isolated", config={"files": {"/only.py": "./only.py"}}, inherit_config=False)` is spawned
- **THEN** `BrowserWorkerPort.spawn()` SHALL resolve the script URL from `<meta name="webcompy-workers">`
- **AND** SHALL pass only the normalized `worker.config` (`files`, `sync_main_only`, `experimental_create_proxy`) to `PyWorker` without inheriting page `files`, `packages`, `interpreter`, `lockFileURL`, or metadata entries

#### Scenario: Absent Pyodide page config degrades to empty base configuration

- **WHEN** the document contains no `script[type="py"][config]` element (for example, a non-Pyodide page or config-less document)
- **AND** a worker provides configuration via `<meta name="webcompy-worker-configs">` or `WebWorker.config`
- **THEN** `BrowserWorkerPort.spawn()` SHALL treat the base config as `{}` and spawn `PyWorker` without raising

### Requirement: Build-isolated worker dependencies shall reach workers without polluting main runtime state
Resolved worker `packages`, archive `files`, and `lockFileURL` SHALL reach `BrowserWorkerPort.spawn()` via `<meta name="webcompy-worker-configs">`, leaving eligible main builds in zero-`micropip` `.zip` mode. `BrowserWorkerPort.spawn()` SHALL forward resolved `version` or `interpreter` via `pyscript.PyWorker(..., version=...)` so SSR, SSG, prebuilt, and `standalone=True` workers resolve local runtimes and wheels cleanly.

#### Scenario: End-to-end zero-micropip main thread and lazy worker computation in browser
- **WHEN** an application uses an isolated worker depending on a third-party package in `WebComPyBuildConfig.workers` while leaving main `dependencies` empty and runs in Chromium (`prod`, `generate`, and `prebuild`)
- **THEN** page load SHALL initialize the main thread with zero `"micropip"` import in `sys.modules` and without downloading worker WASM/archive files eagerly
- **THEN** clicking to call `use_worker()` SHALL spawn the worker, import the worker-only dependency inside the worker, and return binary/structured results without error

#### Scenario: Standalone offline worker execution with zero external requests
- **WHEN** the application is built and served with `standalone=True` (`wasm_serving="local"`, `runtime_serving="local"`) and `base_url` configured
- **THEN** `BrowserWorkerPort.spawn()` SHALL forward the local `interpreter` URL to `PyWorker(..., version=...)` and both initial page load and lazy worker activation with third-party packages SHALL succeed with zero network requests to external CDN origins

### Requirement: External worker package entrypoints shall run in isolation across deployment modes
An application registering a `WebWorker(name, entrypoint="<ext_pkg>.<mod>:<attr>")` backed by `WorkerBuildConfig(package_path=...)` SHALL execute the external worker entrypoint inside the browser `PyWorker` across live SSR, `generate` SSG, `prebuild`, and `standalone=True` non-root `base_url` deployments while keeping the main thread free of external worker code and packages.

#### Scenario: Executing external worker package in browser across SSR, SSG, prebuild, and standalone modes
- **WHEN** a main app with empty main `dependencies` registers an external worker package depending on third-party WASM/pure-Python packages and renders in Chromium
- **THEN** main-thread startup SHALL preserve zero-`micropip` `.zip` boot without downloading external worker archives or packages eagerly
- **THEN** invoking `use_worker()` SHALL fetch `worker_{slug}_deps-*.zip`, import the external worker entrypoint and its dependencies inside the `PyWorker`, and return RPC results with zero external CDN requests when `standalone=True`

### Requirement: inject_worker_peer shall establish main-brokered direct P2P MessageChannel transports between workers

`webcompy.worker` SHALL expose `inject_worker_peer(target: str | WebWorker, *, shared: bool = True) -> WorkerClient` (lazily re-exported from top-level `webcompy`). `inject_worker_peer` SHALL validate `target` (non-empty `str` or `WebWorker`) and `shared` (`bool`), reject direct self-targeting (`target_name == self_worker_name`) synchronously with `WebComPyException`, and return a lazy-connecting `WorkerClient` synchronously. Inside a worker runtime, the first RPC transmission on a peer session SHALL send `wc_peer_request` over the caller's control channel so the main-thread broker resolves/spawns the target worker (sharing the single pooled target instance with `use_worker(target, shared=True)` when `shared=True`, or allocating a releasable `lease_id` session released via `wc_peer_release` when `shared=False`) and transfers a dedicated `MessageChannel` (`wc_peer_attach` to target, `wc_peer_ready` to caller, or `wc_peer_error` on failure). Subsequent RPC frames and `Transferable` binary buffers SHALL flow directly peer-to-peer over that `MessageChannel` without main-thread RPC relay, and `shared=True` peer sessions SHALL be pooled per target name on the caller worker's `di_scope` across repeated handler invocations.

#### Scenario: Worker-to-worker P2P RPC shares a Single-Writer worker with main-thread use_worker
- **WHEN** a UI component acquires `use_worker(db_worker, shared=True)` and a separate compute worker calls `peer = inject_worker_peer("local-db")` (or `inject_worker_peer(db_worker)`) and invokes typed `Procedure` or `StreamingProcedure` calls carrying `bytes` / `bytearray` payloads
- **THEN** the broker SHALL attach a new `MessageChannel` to the single running `db_worker` instance (`WorkerServer.attach_channel`) rather than spawning a duplicate worker
- **AND** after handshake, RPC frames and zero-copy `Transferable` buffers SHALL travel directly between the compute worker and `db_worker` without main-thread RPC relay

#### Scenario: Self-targeting and target spawn failures fail deterministically without deadlocking
- **WHEN** code running inside worker `"alpha"` calls `inject_worker_peer("alpha")` or `inject_worker_peer(WebWorker("alpha"))`
- **THEN** `inject_worker_peer()` SHALL immediately raise `WebComPyException` synchronously
- **WHEN** `inject_worker_peer("missing-worker")` is invoked and the broker cannot resolve or spawn `"missing-worker"`
- **THEN** the broker SHALL return `wc_peer_error` and the awaited RPC call SHALL reject with `RpcError` without hanging

### Requirement: BrokeredWorkerPort shall spawn and bridge workers from inside an App Worker via wc_peer protocol

Inside `WorkerAppRenderContext`, `WORKER_PORT_KEY` SHALL resolve to `BrokeredWorkerPort` backed by the active `RemoteTransport`. `BrokeredWorkerPort` SHALL translate `use_worker(worker, shared=...)` and `inject_worker_peer(target, shared=...)` connection requests into `wc_peer_request` envelopes (`shared=True` for pooled spawns and `shared=False` for dedicated spawns, emitting `wc_peer_release` when a dedicated connection closes), accept the transferred `MessagePort` (or in-process `WorkerConnection` in headless tests) via `wc_peer_ready`, propagate `wc_peer_error` failures as `WebComPyException` / `RpcError`, and exchange subsequent `wc_rpc` frames and `Transferable` binary buffers directly peer-to-peer with the target worker without main-thread RPC relay.

#### Scenario: App Worker component use_worker shares a Single-Writer worker with a sibling Compute Worker
- **WHEN** a component mounted inside `WorkerAppRenderContext` calls `use_worker(db_worker, shared=True)` and a sibling compute worker calls `inject_worker_peer("local-db")`
- **THEN** `BrokeredWorkerPort` and `inject_worker_peer` SHALL both negotiate via `wc_peer_request` / `wc_peer_ready` to attach independent channels onto the single shared `db_worker` `WorkerServer` instance and exchange binary payloads directly peer-to-peer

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

### Requirement: webcompy.worker SHALL provide a generic leaf_worker_guard ContextVar hook checked by WorkerPoolExecutor

`webcompy.worker` SHALL expose a `ContextVar`-backed context manager `leaf_worker_guard(reason: str = "leaf worker")` so leaf workers (such as Single-Writer storage workers) can mark their execution scope as a DAG terminal without coupling `webcompy` to downstream packages. While `leaf_worker_guard` is active in the current context, instantiating or submitting work to `WorkerPoolExecutor` (including via `use_worker_executor`) SHALL raise `RuntimeError` immediately.

#### Scenario: WorkerPoolExecutor rejects nested invocation inside an active leaf_worker_guard

- **WHEN** a worker handler runs inside `with leaf_worker_guard("SqliteWorkerConnection"):` and attempts to instantiate `WorkerPoolExecutor` or call `executor.submit(...)`
- **THEN** a `RuntimeError` naming the active leaf-worker guard SHALL be raised immediately before spawning or dispatching to any pool slot
- **AND** once the `with leaf_worker_guard(...)` block exits, subsequent `WorkerPoolExecutor` calls outside the leaf context SHALL proceed normally
