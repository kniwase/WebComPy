# Delta for web-workers-testing

## MODIFIED Requirements

### Requirement: Default config merge verification [TEST-WORKER-008]

- **Traces**: `REQ-WORKER-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract — two-stage layer precedence (`BrowserWorkerPort` `[meta_config, worker.config]` -> `WorkerHost` `[defaultPyodide, manifestEntry, reset_fields, options.config]`), lockfile removal, malformed metadata, `js_modules` forms, empty `packages`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `BrowserWorkerPort` merges `meta_config` and `worker.config` into `config` + `reset_fields` with origin-resolved URLs and `WorkerHost` applies base-manifest-reset-options precedence; invalid metadata and nested `js_modules` raise `WebComPyException` naming the worker; empty `packages` omits the key.

#### Scenario: Traced requirement 008 holds

- **WHEN** each layering, metadata, `js_modules`, and `packages` case is spawned through `BrowserWorkerPort` and `WorkerHost` fakes
- **THEN** the merged config SHALL match each expectation exactly, including raised exceptions

### Requirement: Config replacement verification [TEST-WORKER-009]

- **Traces**: `REQ-WORKER-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract — `inherit_config=False` with packages only, with `index_url`, with `interpreter`, absent page manifest with `inherit_config=False` vs `inherit_config=True`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `inherit_config=False` spawn options contain only `worker.config` fields plus page/origin `index_url` fallback without inherited `files` or `lockfile_url`, and absent page manifest succeeds for `inherit_config=False` while throwing for `inherit_config=True`.

#### Scenario: Traced requirement 009 holds

- **WHEN** workers with `inherit_config=False` and `inherit_config=True` spawn with each config form, with and without a page manifest
- **THEN** the spawn options and error behavior SHALL match expectations exactly in every case

## ADDED Requirements

### Requirement: WorkerPoolExecutor map, WorkerFuture, and as_completed verification [TEST-WORKER-019]

- **Traces**: `REQ-WORKER-019`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `WorkerFuture` `result`/`exception`/`done`/`cancelled`/`running`/`add_done_callback`, `as_completed` completion order and timeout, `map` ordered vs unordered and `max_in_flight`, `warm_up`/`shutdown`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `WorkerFuture` status methods, `result(timeout=...)`, and `exception(timeout=...)` reflect task lifecycle and timeouts; `as_completed` yields futures in completion order; `map()` enforces `ordered`, `max_in_flight`, and `leaf_worker_guard`; `warm_up()` and `shutdown()` start and close pool slots without leaks.

#### Scenario: Traced requirement 019 holds

- **WHEN** `WorkerPoolExecutor.submit`, `map`, `warm_up`, `shutdown`, `WorkerFuture`, and `as_completed` run against an in-process worker pool
- **THEN** every stated pass criterion SHALL hold with exact equality
