# Delta Specification: web-workers

## MODIFIED Requirements

### Requirement: Worker entrypoint runtime shall dispatch single, batch, notify, and stream calls

`webcompy.worker` SHALL expose a worker entrypoint runtime (`run_worker` / `WorkerServer`) with a worker-lifetime `DIScope`, multi-channel multiplexing via `attach_channel(send)` / `detach_channel(channel_id)`, direct attachment to `globalThis.__webcompy_worker_host__.controlPort` (plus `wc_peer_attach` peer ports) in direct Pyodide workers, and per-call child `DIScope` + `AsyncExitStack` dispatch keyed by `(channel_id, req_id)`.

#### Scenario: Dispatching single, batch, and notification frames in a worker
- **WHEN** the worker runtime receives framed single-request, batch-array, or id-less notification messages on an attached channel
- **THEN** it SHALL enter a per-call child `DIScope` with an `AsyncExitStack`, invoke `dispatch_payload` against the worker's `ProcedureRegistry`, emit no response for notifications, post framed results with transferables solely to that channel's sender for requests and batches, and await `AsyncExitStack.aclose()` before disposing the child `DIScope`

#### Scenario: Streaming dispatch honors STREAM_CANCEL_METHOD
- **WHEN** a worker starts a `StreamingProcedure` task via `run_stream_call` and subsequently receives `STREAM_CANCEL_METHOD` for that request `id`
- **THEN** the worker runtime SHALL cancel the active stream task and clean up its tracking entry

#### Scenario: Multi-channel multiplexing isolates overlapping request IDs and stream cancellation
- **WHEN** two independent `WorkerClient` channels attached via `attach_channel` concurrently send unary or `StreamingProcedure` requests sharing the same integer `req_id` (e.g. `1`) and one channel emits `STREAM_CANCEL_METHOD` for `id=1` or detaches via `detach_channel`
- **THEN** `WorkerServer` SHALL track streams by `(channel_id, req_id)`, deliver responses and stream items exclusively to each requester's channel, and cancel only the cancelling or detaching channel's stream while the other channel's stream continues uninterrupted

### Requirement: BrowserWorkerPort SHALL resolve omitted script URLs from HTML worker metadata

When `worker.script` is non-empty, `BrowserWorkerPort.spawn()` SHALL use it directly. When `worker.script` is `None` or empty, `BrowserWorkerPort.spawn()` SHALL rely on `WorkerHost` resolving `worker.name` from `#wc-manifest.workers.entries` (falling back to `<meta name="webcompy-workers">` only when present), raising `WebComPyException` if neither supplies a script URL or entrypoint for `worker.name`.

#### Scenario: Auto-resolving script URL from worker metadata on spawn
- **WHEN** `worker.script` is `None`
- **AND** `#wc-manifest` includes `workers.entries.math.script_url = "/_webcompy-worker/math-1234abcd.py"`
- **THEN** `BrowserWorkerPort.spawn()` SHALL delegate to `globalThis.__webcompy_host__.workerHost.spawn()` so the worker boots that script URL

#### Scenario: Explicit script overrides metadata and missing metadata fails clearly
- **WHEN** `worker.script` is `"/custom/worker.py"`
- **THEN** `BrowserWorkerPort.spawn()` SHALL spawn using `/custom/worker.py` regardless of `#wc-manifest`
- **WHEN** neither `#wc-manifest` nor `<meta name="webcompy-workers">` provides a script URL or entrypoint for `worker.name`
- **THEN** spawning SHALL fail with an error naming `worker.name`

### Requirement: BrowserWorkerPort SHALL merge base, metadata, and explicit worker configurations by default

When spawning a worker whose `inherit_config` is `True` (or omitted on a custom `WorkerDescriptor`), `BrowserWorkerPort.spawn()` SHALL forward merged config layers (from legacy `<meta name="webcompy-worker-configs">` when present and `worker.config` when non-`None`) to `WorkerHost.spawn()`, which merges them over the page `#wc-manifest.pyodide` base configuration. Root-relative leading-`/` URLs (excluding protocol-relative `//` URLs) in `interpreter`, `index_url`, `lockFileURL`, `lockfile_url`, `packages` entries, `files` mapping keys, and `js_modules` keys/sub-mapping keys SHALL be resolved against `window.location.origin`. Legacy `interpreter` values SHALL normalize to `index_url` (stripping a trailing `pyodide.mjs`), and explicit `None` values for `lockfile_url` / `lockFileURL` SHALL clear the inherited base lockfile URL.

#### Scenario: WebWorker config adds packages while inheriting page files and runtime settings
- **WHEN** the page `#wc-manifest.pyodide` specifies `index_url`, `lockfile_url`, and `files` without `packages`
- **AND** `WebWorker("compute", script="/workers/compute.py", config={"packages": ["numpy"]})` (with default `inherit_config=True`) is spawned
- **THEN** `WorkerHost` SHALL merge `packages: ["numpy"]` onto the inherited page `index_url`, `lockfile_url`, and `files`

#### Scenario: Worker config metadata layers between page config and WebWorker config
- **WHEN** a worker specifies `config={"index_url": "https://cdn.jsdelivr.net/pyodide/v314.0.3/full/", "lockFileURL": None}` while the page runs with local runtime assets
- **THEN** `WorkerHost` SHALL boot the worker from the overridden CDN `index_url` without the inherited local `lockfile_url`

#### Scenario: Malformed worker config metadata fails with worker name while unrelated entries are ignored
- **WHEN** `<meta name="webcompy-worker-configs">` is absent or lacks an entry for `worker.name`
- **THEN** `BrowserWorkerPort.spawn()` SHALL proceed cleanly using the remaining layers
- **WHEN** `<meta name="webcompy-worker-configs">` contains invalid JSON, a non-object JSON payload, or a non-object value for `worker.name`
- **THEN** `BrowserWorkerPort.spawn()` SHALL raise `WebComPyException` naming `worker.name`

#### Scenario: Workers without external packages omit the packages key
- **WHEN** neither the base runtime config, `<meta name="webcompy-worker-configs">`, nor `worker.config` provides non-empty `packages` (or when explicit `packages=[]` yields an empty list)
- **THEN** the normalized worker config dictionary SHALL NOT contain a `"packages"` key

### Requirement: BrowserWorkerPort SHALL support full config replacement and decoupled base config discovery

When `inherit_config=False`, `BrowserWorkerPort.spawn()` SHALL pass an explicit isolated `pyodide` configuration built only from `worker.config` (plus the page's `index_url` fallback when neither `index_url` nor `interpreter` is supplied in `worker.config`), skipping inherited packages, files, and lockfile URLs from `#wc-manifest.pyodide`.

#### Scenario: inherit_config False replaces page and metadata config while preserving script resolution
- **WHEN** `worker.inherit_config` is `False` and `worker.config` specifies only `{"packages": ["numpy"]}`
- **THEN** `BrowserWorkerPort.spawn()` SHALL pass `spawn_opts["pyodide"]` containing `index_url` and `packages: ["numpy"]` without inheriting page `files` or `lockfile_url`

#### Scenario: Absent Pyodide page config degrades to empty base configuration
- **WHEN** the document contains no `#wc-manifest` element
- **AND** a worker provides configuration via `<meta name="webcompy-worker-configs">` or `WebWorker.config`
- **THEN** `BrowserWorkerPort.spawn()` SHALL fall back to origin-based defaults and spawn via `WorkerHost` without raising

### Requirement: Build-isolated worker dependencies shall reach workers without polluting main runtime state

Resolved worker `packages`, archive `files` (using clean extraction dirs such as `"./_wc_worker_deps"` without trailing `/*`), and `lockfile_url` SHALL be emitted inside `#wc-manifest.workers.entries[name].config`, leaving eligible main builds in zero-`micropip` `.zip` mode. `WorkerHost` SHALL pass the merged `pyodide` config to `worker-entry.js` so SSR, SSG, prebuilt, and `standalone=True` workers resolve local runtimes and wheels cleanly.

#### Scenario: End-to-end zero-micropip main thread and lazy worker computation in browser
- **WHEN** an application uses an isolated worker depending on a third-party package in `WebComPyBuildConfig.workers` while leaving main `dependencies` empty and runs in Chromium (`prod`, `generate`, and `prebuild`)
- **THEN** page load SHALL initialize the main thread with zero `"micropip"` import in `sys.modules` and without downloading worker WASM/archive files eagerly
- **AND** calling `use_worker()` SHALL spawn the worker and import the worker-only dependency inside the worker

#### Scenario: Standalone offline worker execution with zero external requests
- **WHEN** the application is built and served with `standalone=True` (`wasm_serving="local"`, `runtime_serving="local"`) and `base_url` configured
- **THEN** `WorkerHost` SHALL pass the local `index_url` and `lockfile_url` to `worker-entry.js` and worker execution SHALL succeed with zero requests to external CDN origins

### Requirement: Reserved built-in executor worker SHALL execute top-level callables using the calling runtime's code and dependencies

`webcompy.worker` SHALL define reserved `EXECUTOR_WORKER_NAME = "__webcompy_executor__"` (`webcompy.worker._executor_worker:executor_worker`), rejected by `WorkerRegistry.register()` with `ValueError`. `webcompy_server/_html.py` SHALL register `"__webcompy_executor__": {"role": "executor"}` directly in `#wc-manifest.workers.entries`, and `worker-entry.js` SHALL execute the built-in executor entrypoint without emitting a separate `_wc_executor-<hash8>.py` bootstrap file.

#### Scenario: Executing a top-level function and functools.partial in the executor worker
- **WHEN** a caller submits a module-level `def`/`async def` function, `classmethod`, `staticmethod`, or nested `functools.partial` to `WorkerPoolExecutor`
- **THEN** the executor worker SHALL import the target module, invoke the callable with unpacked arguments, and resolve the caller's `WorkerFuture` with the return value

#### Scenario: Rejecting non-importable callables synchronously at submit time
- **WHEN** a caller passes a `lambda`, nested `<locals>` closure, or `__main__`-defined function to `WorkerPoolExecutor.submit()`
- **THEN** `submit()` SHALL raise `TypeError` synchronously without enqueueing a task or spawning a worker

#### Scenario: User registration cannot shadow the reserved executor name
- **WHEN** application code calls `app.workers.register(WebWorker("__webcompy_executor__", entrypoint="my_app.w:w"))`
- **THEN** `WorkerRegistry.register()` SHALL raise `ValueError`

#### Scenario: Remote exceptions surface structured WorkerExecutionError metadata
- **WHEN** a submitted callable raises an unhandled exception inside the executor worker
- **THEN** the caller's `WorkerFuture` SHALL reject with `WorkerExecutionError` exposing `remote_type`, `remote_message`, and `remote_traceback`
