# web-workers-testing Specification

## Purpose

Verification specification for Web Workers: each requirement traces exactly one `REQ-WORKER-*` requirement to deterministic pass criteria. Tier-1 cases run in-process through the in-process worker port and fake connections; tier-2 cases require a real browser worker.

## Requirements

### Requirement: WebWorker declaration verification [TEST-WORKER-001]

- **Traces**: `REQ-WORKER-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: api — direct/decorator binds, `Subscription` rejection, duplicate/empty names, `inherit_config` forms
- **Pass-Criteria**: The traced behavior SHALL hold exactly: binds register, `Subscription` raises `WebComPyException`, duplicate/empty names raise `ValueError`, `inherit_config` defaults to `True`.

#### Scenario: Traced requirement 001 holds

- **WHEN** contracts are bound directly and by decorator, a `Subscription` is bound, duplicate and empty names are registered, and each `inherit_config` form is constructed
- **THEN** registry contents, raised exceptions, and `inherit_config` values SHALL match expectations exactly

### Requirement: WorkerClient transport verification [TEST-WORKER-002]

- **Traces**: `REQ-WORKER-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract — unary call, batch call, notify, streaming iteration, early stream close, subscription attempt
- **Pass-Criteria**: The traced behavior SHALL hold exactly: unary, batch, and notify frames reach the in-process worker and typed results resolve; stream items decode to the element type; early close sends exactly one stream-cancel frame; `subscribe()` raises `RpcError`.

#### Scenario: Traced requirement 002 holds

- **WHEN** unary, batch, notify, and streaming calls run against the in-process worker, one stream closes early, and `subscribe()` is invoked
- **THEN** results, decoded items, the single cancel frame, and the `RpcError` SHALL match expectations exactly

### Requirement: Worker entrypoint dispatch verification [TEST-WORKER-003]

- **Traces**: `REQ-WORKER-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract — single, batch, notify, stream cancel, shared `req_id` across two channels, detach, missing host or `controlPort`
- **Pass-Criteria**: SHALL hold: notifications emit no frame, replies stay on the caller channel, stream-cancel and detach stop only their targets, and missing host or `controlPort` raises `WebComPyException` with no fallback handler.

#### Scenario: Traced requirement 003 holds

- **WHEN** single, batch, and notification frames are dispatched, streams on two channels share one `req_id`, one stream is cancelled, one channel detaches, and `run_worker()` runs without `globalThis.__webcompy_worker_host__` or `controlPort`
- **THEN** per-channel frames, surviving streams, disposed child scopes, and raised `WebComPyException` errors SHALL match expectations exactly

### Requirement: use_worker pooling verification [TEST-WORKER-004]

- **Traces**: `REQ-WORKER-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: api — two shared handles in one context, first-handle unmount, last-handle unmount, context disposal, dedicated handle, no-op server port
- **Pass-Criteria**: The traced behavior SHALL hold exactly: shared handles use one connection until the last lease closes or the context disposes; dedicated handles close on unmount; the no-op port spawns zero workers and its client raises `RpcError` on RPC calls.

#### Scenario: Traced requirement 004 holds

- **WHEN** two components acquire shared handles, unmount in sequence, a dedicated handle unmounts, and `use_worker` runs against the no-op port
- **THEN** connection counts, closure points, spawn counts, and the SSR `RpcError` SHALL match expectations exactly

### Requirement: Worker failure teardown verification [TEST-WORKER-005]

- **Traces**: `REQ-WORKER-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: api — worker error event, unexpected disconnect, explicit close, pending unary request, pending stream, call after failure
- **Pass-Criteria**: The traced behavior SHALL hold exactly: every pending request and stream rejects with `RpcError`, the client reports closed, and every later call rejects immediately with `RpcError`.

#### Scenario: Traced requirement 005 holds

- **WHEN** a unary request and a stream are pending and the fake connection errors, disconnects, or closes
- **THEN** both SHALL reject with `RpcError` and a later call SHALL reject with `RpcError` without any new frame

### Requirement: CLI-bundled entrypoint verification [TEST-WORKER-006]

- **Traces**: `REQ-WORKER-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: api — dotted `<module>:<attr>` entrypoint, top-level `run_worker()` present, top-level `run_worker()` absent, main-thread import
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a module without a top-level `run_worker()` call imports with no worker side effects on the main thread, and the generated bootstrap invokes `run_worker()` inside the worker.

#### Scenario: Traced requirement 006 holds

- **WHEN** a worker module is imported on the main thread and through the generated bootstrap in-process
- **THEN** the exported `WebWorker` SHALL be identical in both cases and only the bootstrap path SHALL start the worker runtime

### Requirement: Script URL resolution verification [TEST-WORKER-007]

- **Traces**: `REQ-WORKER-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract — explicit script, manifest entry present, meta tag fallback present, manifest and meta tag both absent
- **Pass-Criteria**: The traced behavior SHALL hold exactly: explicit scripts spawn from the given URL; absent scripts resolve through the manifest or meta tag to the host bridge; missing metadata raises `WebComPyException` naming the worker.

#### Scenario: Traced requirement 007 holds

- **WHEN** spawning with an explicit script, with manifest-only metadata, with meta-tag-only metadata, and with neither
- **THEN** the delegated script URLs SHALL match each case and the missing case SHALL raise `WebComPyException` naming the worker

### Requirement: Default config merge verification [TEST-WORKER-008]

- **Traces**: `REQ-WORKER-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract — two-stage layer precedence (`BrowserWorkerPort` `[meta_config, worker.config]` -> `WorkerHost` `[defaultPyodide, manifestEntry, reset_fields, options.config]`), lockfile removal, malformed metadata, `js_modules` forms, empty `packages`
- **Pass-Criteria**: SHALL hold: `BrowserWorkerPort` merges `meta_config` and `worker.config` into `config` + `reset_fields` with origin-resolved URLs.

#### Scenario: Traced requirement 008 holds

- **WHEN** each layering, metadata, `js_modules`, and `packages` case is spawned through `BrowserWorkerPort` and `WorkerHost` fakes
- **THEN** the merged config SHALL match each expectation exactly, including raised exceptions
- **AND** `WorkerHost` applies base-manifest-reset-options precedence; invalid metadata and nested `js_modules` raise `WebComPyException` naming the worker; empty `packages` omits the key.

### Requirement: Config replacement verification [TEST-WORKER-009]

- **Traces**: `REQ-WORKER-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract — `inherit_config=False` with packages only, with `index_url`, with `interpreter`, absent page manifest with `inherit_config=False` vs `inherit_config=True`
- **Pass-Criteria**: SHALL hold: `inherit_config=False` spawn options contain only `worker.config` fields plus page/origin `index_url` fallback without inherited `files` or `lockfile_url`.

#### Scenario: Traced requirement 009 holds

- **WHEN** workers with `inherit_config=False` and `inherit_config=True` spawn with each config form, with and without a page manifest
- **THEN** the spawn options and error behavior SHALL match expectations exactly in every case
- **AND** Absent page manifest succeeds for `inherit_config=False` while throwing for `inherit_config=True`.

### Requirement: Build-isolated dependencies verification [TEST-WORKER-010]

- **Traces**: `REQ-WORKER-010`
- **Tier**: `tier-2`
- **Boundary-Classes**: contract — real browser worker required: worker-only dependency, serving modes, standalone local serving
- **Pass-Criteria**: The traced behavior SHALL hold exactly: main `sys.modules` lacks `micropip` after load, archives fetch only on `use_worker()`, the worker imports its dependency, standalone records zero external requests.

#### Scenario: Traced requirement 010 holds

- **WHEN** the built app loads in a real browser, then `use_worker()` is called under each serving mode
- **THEN** main-thread module state, archive fetch order, worker results, and external request counts SHALL match expectations exactly

### Requirement: External worker package verification [TEST-WORKER-011]

- **Traces**: `REQ-WORKER-011`
- **Tier**: `tier-2`
- **Boundary-Classes**: contract — real browser worker required: SSR, SSG, prebuild, standalone non-root `base_url`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the main thread never imports external worker code, the archive fetches only on `use_worker()`, results return typed values, standalone records zero external requests.

#### Scenario: Traced requirement 011 holds

- **WHEN** the app renders and `use_worker()` is invoked in each deployment mode in a real browser
- **THEN** main-thread imports, archive fetch timing, RPC results, and external request counts SHALL match expectations exactly

### Requirement: Worker peer transport verification [TEST-WORKER-012]

- **Traces**: `REQ-WORKER-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract — shared reuse, dedicated lease, self-target by name/declaration, missing target, `bytes` payloads
- **Pass-Criteria**: The traced behavior SHALL hold exactly: shared calls attach to the single target instance, dedicated leases release on close, self-targeting raises `WebComPyException`, missing targets reject with `RpcError`.

#### Scenario: Traced requirement 012 holds

- **WHEN** a compute worker calls shared and dedicated peers carrying `bytes`, targets itself by name and by declaration, and targets a missing worker through the in-process peer bridge
- **THEN** target instance counts, delivered payloads, raised exceptions, and the `RpcError` rejection SHALL match expectations exactly

### Requirement: Reserved executor worker verification [TEST-WORKER-013]

- **Traces**: `REQ-WORKER-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract — importable callable forms, non-importable forms, reserved-name registration, remote exception
- **Pass-Criteria**: The traced behavior SHALL hold exactly: importable callables resolve, non-importable callables raise `TypeError` at submit with zero spawns, reserved names raise `ValueError`, remote failures reject with `WorkerExecutionError` metadata.

#### Scenario: Traced requirement 013 holds

- **WHEN** each callable form is submitted, the reserved name is registered, and a submitted callable raises in-process
- **THEN** results, synchronous exceptions, spawn counts, and `WorkerExecutionError` fields SHALL match expectations exactly

### Requirement: Executor serializer modes verification [TEST-WORKER-014]

- **Traces**: `REQ-WORKER-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: api — codec mode with `bytes` field, codec mode with nested binary leaves, pickle mode with custom picklable object, non-binary payload
- **Pass-Criteria**: The traced behavior SHALL hold exactly: codec mode round-trips dataclass and binary values with types preserved and no base64 text in frames; pickle mode round-trips the submitted object equal to the original.

#### Scenario: Traced requirement 014 holds

- **WHEN** dataclass, nested-binary, and custom picklable payloads are submitted through the in-process executor in each mode
- **THEN** returned objects SHALL equal the submitted objects with types preserved and frame text SHALL contain no base64 payload

### Requirement: use_worker_executor lifecycle verification [TEST-WORKER-015]

- **Traces**: `REQ-WORKER-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: api — two shared handles, first unmount, last unmount, context disposal, dedicated handle, conflicting `serializer`, no-op server port
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the shared pool stays active until the last lease closes or the context disposes, serializer conflicts raise `ValueError`, and the no-op port spawns zero workers with `submit()` raising `RpcError`.

#### Scenario: Traced requirement 015 holds

- **WHEN** two components acquire shared executors, unmount in sequence, a conflicting serializer is requested, and the composable runs against the no-op port
- **THEN** pool closure points, the `ValueError`, spawn counts, and the `RpcError` SHALL match expectations exactly

### Requirement: leaf_worker_guard verification [TEST-WORKER-016]

- **Traces**: `REQ-WORKER-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: api — guard active on construct, guard active on submit, guard active via `use_worker_executor`, guard exited, custom reason text
- **Pass-Criteria**: The traced behavior SHALL hold exactly: construction and submission inside the guard raise `RuntimeError` naming the reason with zero spawns, and executor use succeeds immediately after the block exits.

#### Scenario: Traced requirement 016 holds

- **WHEN** `WorkerPoolExecutor` is constructed and submitted inside `leaf_worker_guard(...)` with a custom reason, then used after exit
- **THEN** the `RuntimeError` messages, zero spawn count, and post-exit success SHALL match expectations exactly

### Requirement: Transferable framing verification [TEST-WORKER-017]

- **Traces**: `REQ-WORKER-017`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract — top-level/nested/dataclass binary leaves, binary-free frame, metadata tags
- **Pass-Criteria**: The traced behavior SHALL hold exactly: binary leaves appear only in sidecar buffers under `bin` pointers and round-trip with types preserved; binary-free frames carry empty buffers; `BUILTIN_META_TAGS` is unchanged.

#### Scenario: Traced requirement 017 holds

- **WHEN** frames with top-level, nested, and dataclass binary leaves and one binary-free request are packed and unpacked
- **THEN** buffer contents, pointer maps, round-tripped values, and metadata tags SHALL match expectations exactly

### Requirement: Worker pool slot management verification [TEST-WORKER-018]

- **Traces**: `REQ-WORKER-018`
- **Tier**: `tier-1`
- **Boundary-Classes**: api — default `max_workers`, lazy scale-up, cap/FIFO overflow, soft/hard cancel, idle reclaim, crash recovery
- **Pass-Criteria**: The traced behavior SHALL hold exactly: zero workers before first submit, slots never exceed `max_workers`, soft cancel returns `False` when running, hard cancel terminates only the targeted slot, idle excess closes after timeout, crashes fail only the active task.

#### Scenario: Traced requirement 018 holds

- **WHEN** four tasks run on a two-slot pool against the in-process port, one task is soft-cancelled then hard-cancelled, the pool idles past its timeout, and a worker crashes mid-task
- **THEN** slot counts, future outcomes, surviving tasks, and replacement-slot behavior SHALL match expectations exactly

### Requirement: WorkerPoolExecutor map, WorkerFuture, and as_completed verification [TEST-WORKER-019]

- **Traces**: `REQ-WORKER-019`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `WorkerFuture` `result`/`exception`/`done`/`cancelled`/`running`/`add_done_callback`, `as_completed` completion order and timeout, `map` ordered vs unordered and `max_in_flight`, `warm_up`/`shutdown`
- **Pass-Criteria**: SHALL hold: `WorkerFuture` status methods, `result(timeout=...)`, and `exception(timeout=...)` reflect task lifecycle and timeouts; `as_completed` yields futures in completion order.

#### Scenario: Traced requirement 019 holds

- **WHEN** `WorkerPoolExecutor.submit`, `map`, `warm_up`, `shutdown`, `WorkerFuture`, and `as_completed` run against an in-process worker pool
- **THEN** every stated pass criterion SHALL hold with exact equality
- **AND** `map()` enforces `ordered`, `max_in_flight`, and `leaf_worker_guard`; `warm_up()` and `shutdown()` start and close pool slots without leaks.
