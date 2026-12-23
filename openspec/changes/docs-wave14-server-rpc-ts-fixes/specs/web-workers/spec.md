# Delta for web-workers

## REMOVED Requirements

### Requirement: BrowserWorkerPort SHALL support full config replacement and decoupled base config discovery [REQ-WORKER-009]
**Reason**: Scenario 2 incorrectly claimed absent `#wc-manifest` falls back to origin-based defaults when `inherit_config=True`; `WorkerHost.spawn()` throws when `defaultPyodide` is absent under `inherit_config=True`, and origin fallback runs only when `inherit_config=False`.
**Migration**: Replaced by `BrowserWorkerPort and WorkerHost enforce inherit_config=False isolation and origin fallback [REQ-WORKER-009]`.

## MODIFIED Requirements

### Requirement: WebWorker declarations and WorkerRegistry shall organize worker handlers [REQ-WORKER-001]

- **Boundary**: `api`

`WebWorker` and `WorkerRegistry` SHALL be lazily re-exported from `webcompy`. `WebWorker(name, *, script=None, entrypoint='', config=None, inherit_config=True)` SHALL accept keyword-only `script`, `entrypoint`, `config`, and `inherit_config`, own a `Procedure`/`StreamingProcedure` registry (rejecting `Subscription`), default `inherit_config` to `True`, and validate `bool`; `WorkerRegistry` SHALL reject empty/duplicate names.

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

### Requirement: BrowserWorkerPort SHALL merge base, metadata, and explicit worker configurations by default [REQ-WORKER-008]

- **Boundary**: `contract`

With `inherit_config=True`, `BrowserWorkerPort` SHALL merge `[meta_config, worker.config]` into `config` + `reset_fields` and forward them to `WorkerHost.spawn()`, which merges `[defaultPyodide, manifestEntry.config, reset_fields, options.config]`. Root-relative URLs resolve against origin, `js_modules` merges flat `{url: name}` with `None` removals, and empty `packages` omits the key.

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

## ADDED Requirements

### Requirement: BrowserWorkerPort and WorkerHost enforce inherit_config=False isolation and origin fallback [REQ-WORKER-009]

- **Boundary**: `contract`

With `inherit_config=False`, `BrowserWorkerPort` SHALL build an isolated `pyodide` config strictly from `worker.config`, falling back to the page/origin `index_url` only when neither `index_url` nor `interpreter` is set (inheriting no `files` or `lockfile_url`). With `inherit_config=True` and no page manifest `defaultPyodide`, `WorkerHost.spawn()` SHALL throw.

#### Scenario: [Contract] inherit_config False replaces page and metadata config while preserving script resolution

- **WHEN** `worker.inherit_config` is `False` and `worker.config` specifies only `{"packages": ["numpy"]}`
- **THEN** the spawn options SHALL contain `index_url` and `packages: ["numpy"]` without page `files` or `lockfile_url`

#### Scenario: [Contract] Absent page manifest succeeds only with inherit_config=False and throws when inherit_config=True

- **WHEN** the page manifest lacks `defaultPyodide` and a worker spawns with `inherit_config=False` vs `inherit_config=True`
- **THEN** `inherit_config=False` SHALL resolve via origin/config fallback without raising, while `inherit_config=True` SHALL fail with `No Pyodide configuration available`

### Requirement: WorkerPoolExecutor lifecycle, map, WorkerFuture, and as_completed APIs [REQ-WORKER-019]

- **Boundary**: `api`

`webcompy.worker` SHALL export `WorkerFuture` (`await`, `result(timeout=None)`, `exception(timeout=None)`, `cancel(force=False)`, `done()`, `cancelled()`, `running()`, `add_done_callback`), `as_completed(fs, *, timeout=None)`, and `WorkerPoolExecutor` methods `submit()`, `map(fn, *iterables, timeout=None, ordered=True, max_in_flight=None)`, `warm_up(count=None)`, and `shutdown(*, wait=True, cancel_futures=False)`.

#### Scenario: [API] WorkerFuture inspection, timeout, and as_completed iteration

- **WHEN** futures submitted to `WorkerPoolExecutor` complete or time out via `result(timeout=...)` and `as_completed(...)`
- **THEN** `done()`/`cancelled()`/`running()` SHALL reflect state, `as_completed` SHALL yield in completion order, and `map()` SHALL support ordered and unordered bounded execution
