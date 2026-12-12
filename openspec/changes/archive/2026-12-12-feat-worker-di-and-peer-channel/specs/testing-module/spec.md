# Spec Delta

## MODIFIED Requirements

### Requirement: InProcessWorkerPort shall execute WebWorker handlers in-process

`webcompy_testing` SHALL provide `InProcessWorkerPort(*, noop=False, resolve_entrypoints=False, parent_scope=None)` implementing `WorkerPort`, and `TestRenderer` / `TestRendererResult` SHALL inject `WORKER_PORT_KEY` (wired with `parent_scope` bound to the render's `DIScope`) and expose `worker_port`. `InProcessWorkerPort` SHALL run the real `webcompy.worker` sidecar binary codec and `webcompy.rpc._dispatch` execution loop in-process against registered `WebWorker` handlers, inherit `parent_scope` (or the active `DIScope`) as the parent of each `WorkerServer.di_scope` so fake ports resolve via `inject()` inside worker handlers, share a single `WorkerServer` instance per `(worker_name, target)` across shared spawns and `inject_worker_peer(..., shared=True)` channels (while isolating `shared=False` dedicated sessions and newly re-registered `register()` overrides), and implement `bridge_peer` in-process so unit and component tests exercise full worker DI, Single-Writer sharing, P2P worker RPC, streaming, cancellation, and `fail_worker()` error propagation without browser runtimes.

#### Scenario: TestRenderer provides InProcessWorkerPort to components using use_worker
- **WHEN** a component using `use_worker(worker)` is rendered through `TestRenderer.render()`
- **THEN** `TestRenderer` SHALL provide an `InProcessWorkerPort` for `WORKER_PORT_KEY`, expose it via `result.worker_port`, and execute component worker RPC calls in-process

#### Scenario: InProcessWorkerPort preserves binary transferable round-tripping and errors
- **WHEN** a test invokes `Procedure`, `StreamingProcedure`, `batch()`, or `notify()` with `bytes` / `bytearray` / `memoryview` values or raised handler exceptions over `InProcessWorkerPort`
- **THEN** the binary sidecar extraction/rehydration codec SHALL execute end-to-end and handler errors SHALL surface as `RpcError` on the client

#### Scenario: TestRenderer provides InProcessWorkerPort and inherits fake ports inside worker handlers
- **WHEN** a component using `use_worker(worker)` is rendered through `TestRenderer.render()` (with custom fake ports or dependencies provided in the render or `parent_scope`)
- **THEN** `TestRenderer` SHALL provide an `InProcessWorkerPort` for `WORKER_PORT_KEY`, expose it via `result.worker_port`, and allow bound `WebWorker` procedures to resolve those fake ports via `inject()` and per-call cleanup via `inject(contextlib.AsyncExitStack)`

#### Scenario: InProcessWorkerPort shares a Single-Writer WorkerServer across use_worker and inject_worker_peer
- **WHEN** `db_worker` and `compute_worker` run under `InProcessWorkerPort` (either inside `TestRenderer` or standalone) and both a UI `WorkerClient` (`shared=True`) and `compute_worker` (`inject_worker_peer("local-db")`) invoke procedures mutating and reading state on `db_worker`
- **THEN** both channels SHALL multiplex onto the single `WorkerServer` instance for `db_worker` via `attach_channel`, preserving binary sidecar round-tripping, independent `req_id` streams, and coordinated `fail_worker()` failure propagation
