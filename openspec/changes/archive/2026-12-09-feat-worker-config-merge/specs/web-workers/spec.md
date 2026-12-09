# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
