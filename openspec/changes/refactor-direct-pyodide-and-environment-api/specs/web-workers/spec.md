# Delta Specification: web-workers

## MODIFIED Requirements

### Requirement: Worker entrypoint runtime shall dispatch single, batch, notify, and stream calls

`webcompy.worker` SHALL expose a worker entrypoint runtime (`run_worker` / `WorkerServer`) that owns a worker-lifetime `DIScope` (`server.di_scope`), supports multiplexing multiple logical channels via `server.attach_channel(send) -> int` and `server.detach_channel(channel_id) -> None` (with optional constructor `send` attached as channel `0`), attaches directly to `globalThis.__webcompy_worker_host__.controlPort` (and handles peer `MessagePort` attachments via `wc_peer_attach`) inside direct Pyodide workers, processes incoming framed single requests, batch arrays, notifications, streaming calls, and `STREAM_CANCEL_METHOD` notifications per `channel_id` using `webcompy.rpc._dispatch` inside a per-call child `DIScope` providing `contextlib.AsyncExitStack`, keys active streams by `(channel_id, req_id)`, and posts framed responses with extracted transfer buffers back solely to the originating channel's sender.

#### Scenario: Multiplexed channels preserve isolated stream IDs and clean up on detach
- **WHEN** two channels both start streaming requests with `req_id=1` on a single `WorkerServer`
- **THEN** each channel SHALL receive only its own stream frames
- **AND** calling `server.detach_channel(ch_a)` SHALL cancel only channel A's active streams without interrupting channel B

### Requirement: BrowserWorkerPort SHALL resolve omitted script URLs from HTML worker metadata

When `worker.script` is non-empty, `BrowserWorkerPort.spawn()` SHALL use it directly. When `worker.script` is `None` or empty, `BrowserWorkerPort.spawn()` SHALL rely on `WorkerHost` resolving `worker.name` from `#wc-manifest.workers.entries` (falling back to `<meta name="webcompy-workers">` only when present), raising `WebComPyException` if neither supplies a script URL or entrypoint for `worker.name`.

#### Scenario: Omitted script resolved from manifest worker entries
- **WHEN** `worker.script` is `None`
- **AND** `#wc-manifest` includes `workers.entries.math.script_url = "/_webcompy-worker/math-1234abcd.py"`
- **THEN** `BrowserWorkerPort.spawn()` SHALL delegate to `globalThis.__webcompy_host__.workerHost.spawn()` so the worker boots that script URL

#### Scenario: Explicit script overrides manifest worker metadata
- **WHEN** `worker.script` is `"/custom/worker.py"`
- **THEN** `BrowserWorkerPort.spawn()` SHALL spawn using `/custom/worker.py` regardless of `#wc-manifest`

### Requirement: BrowserWorkerPort SHALL merge base, metadata, and explicit worker configurations by default

When spawning a worker whose `inherit_config` is `True` (or omitted on a custom `WorkerDescriptor`), `BrowserWorkerPort.spawn()` SHALL forward merged config layers (from legacy `<meta name="webcompy-worker-configs">` when present and `worker.config` when non-`None`) to `WorkerHost.spawn()`, which merges them over the page `#wc-manifest.pyodide` base configuration. Root-relative leading-`/` URLs (excluding protocol-relative `//` URLs) in `interpreter`, `index_url`, `lockFileURL`, `lockfile_url`, `packages` entries, `files` mapping keys, and `js_modules` sub-mapping keys SHALL be resolved against `window.location.origin`. Legacy `interpreter` values SHALL normalize to `index_url` (stripping a trailing `pyodide.mjs`), and explicit `None` values for `lockfile_url` / `lockFileURL` SHALL clear the inherited base lockfile URL.

#### Scenario: Worker overrides index_url and clears lockfile_url
- **WHEN** a worker specifies `config={"index_url": "https://cdn.jsdelivr.net/pyodide/v314.0.3/full/", "lockFileURL": None}` while the page runs with local runtime assets
- **THEN** `WorkerHost` SHALL boot the worker from the overridden CDN `index_url` without the inherited local `lockfile_url`

### Requirement: BrowserWorkerPort SHALL support full config replacement and decoupled base config discovery

When `inherit_config=False`, `BrowserWorkerPort.spawn()` SHALL pass an explicit isolated `pyodide` configuration built only from `worker.config` (plus the page's `index_url` fallback when neither `index_url` nor `interpreter` is supplied in `worker.config`), skipping inherited packages, files, and lockfile URLs from `#wc-manifest.pyodide`.

#### Scenario: Isolated worker omits inherited page packages and files
- **WHEN** `worker.inherit_config` is `False` and `worker.config` specifies only `{"packages": ["numpy"]}`
- **THEN** `BrowserWorkerPort.spawn()` SHALL pass `spawn_opts["pyodide"]` containing `index_url` and `packages: ["numpy"]` without inheriting page `files` or `lockfile_url`

### Requirement: Build-isolated worker dependencies shall reach workers without polluting main runtime state

Resolved worker `packages`, archive `files` (using clean extraction dirs such as `"./_wc_worker_deps"` without trailing `/*`), and `lockfile_url` SHALL be emitted inside `#wc-manifest.workers.entries[name].config`, leaving eligible main builds in zero-`micropip` `.zip` mode. `WorkerHost` SHALL pass the merged `pyodide` config to `worker-entry.js` so SSR, SSG, prebuilt, and `standalone=True` workers resolve local runtimes and wheels cleanly.

#### Scenario: Worker dependency archive stays isolated from main preload
- **WHEN** a worker declares pure-Python dependencies bundled into `worker_chart_deps-0+sha.<hash>.zip`
- **THEN** `#wc-manifest.workers.entries.chart.config.files` SHALL map that archive to `"./_wc_worker_deps"`
- **AND** the page `<head>` SHALL NOT emit a `<link rel="preload">` for that archive

### Requirement: Reserved built-in executor worker SHALL execute top-level callables using the calling runtime's code and dependencies

`webcompy.worker` SHALL define reserved `EXECUTOR_WORKER_NAME = "__webcompy_executor__"` (`webcompy.worker._executor_worker:executor_worker`), rejected by `WorkerRegistry.register()` with `ValueError`. `webcompy_server/_html.py` SHALL register `"__webcompy_executor__": {"role": "executor"}` directly in `#wc-manifest.workers.entries`, and `worker-entry.js` SHALL execute the built-in executor entrypoint without emitting a separate `_wc_executor-<hash8>.py` bootstrap file.

#### Scenario: Zero-worker build exposes built-in executor via manifest only
- **WHEN** an app registers no user `WebWorker` instances
- **THEN** `#wc-manifest.workers.entries` SHALL contain `"__webcompy_executor__": {"role": "executor"}`
- **AND** no `_wc_executor-*.py` file SHALL be emitted under `_webcompy-worker/`
