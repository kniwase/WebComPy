## ADDED Requirements

### Requirement: InProcessWorkerPort shall execute WebWorker handlers in-process

`webcompy_testing` SHALL provide `InProcessWorkerPort` implementing `WorkerPort`, and `TestRenderer` / `TestRendererResult` SHALL inject `WORKER_PORT_KEY` and expose `worker_port`. `InProcessWorkerPort` SHALL run the real `webcompy.worker` sidecar binary codec and `webcompy.rpc._dispatch` execution loop in-process against registered `WebWorker` handlers so unit and component tests exercise full worker RPC, streaming, cancellation, and error propagation without browser runtimes.

#### Scenario: TestRenderer provides InProcessWorkerPort to components using use_worker

- **WHEN** a component using `use_worker(worker)` is rendered through `TestRenderer.render()`
- **THEN** `TestRenderer` SHALL provide an `InProcessWorkerPort` for `WORKER_PORT_KEY`, expose it via `result.worker_port`, and execute component worker RPC calls in-process

#### Scenario: InProcessWorkerPort preserves binary transferable round-tripping and errors

- **WHEN** a test invokes `Procedure`, `StreamingProcedure`, `batch()`, or `notify()` with `bytes` / `bytearray` / `memoryview` values or raised handler exceptions over `InProcessWorkerPort`
- **THEN** the binary sidecar extraction/rehydration codec SHALL execute end-to-end and handler errors SHALL surface as `RpcError` on the client
