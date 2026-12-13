## ADDED Requirements

### Requirement: InProcessWorkerPort SHALL auto-resolve the reserved built-in executor worker for browserless pool testing

When `InProcessWorkerPort.spawn()` or `_spawn_dedicated()` receives a `WorkerDescriptor` whose `name` is `"__webcompy_executor__"` and no explicit override has been registered via `register()`, `InProcessWorkerPort` SHALL automatically resolve `webcompy.worker._executor_worker:executor_worker` regardless of `resolve_entrypoints`, allocating an isolated `WorkerServer` per dedicated pool slot.

#### Scenario: Components using use_worker_executor work under TestRenderer without manual registration

- **WHEN** a component calling `use_worker_executor()` and submitting a top-level function is rendered via `TestRenderer.render()`
- **THEN** `InProcessWorkerPort` SHALL spawn isolated in-process executor slots automatically and return decoded results without requiring `port.register()` or `resolve_entrypoints=True`

#### Scenario: Explicit override on InProcessWorkerPort still takes precedence

- **WHEN** a test explicitly registers a custom mock worker under `"__webcompy_executor__"` via `port.register(...)`
- **THEN** `InProcessWorkerPort` SHALL dispatch executor frames to the registered override instead of the default built-in executor worker
