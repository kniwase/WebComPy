# Spec Delta

## ADDED Requirements

### Requirement: webcompy_testing shall provide FakeIndexedDBPort with quota simulation and worker DI inheritance

`webcompy_testing` SHALL export `FakeIndexedDBPort(initial: Mapping[str, bytes] | None = None, *, quota_bytes: int | None = None)` implementing `IndexedDBPort` over an instance-local in-memory dictionary, raising `StorageQuotaError` without mutating stored state whenever a `put()` would cause total stored bytes (`sum(len(v) for v in store.values())`) to exceed `quota_bytes`. `TestRenderer.render()` SHALL provision `FakeIndexedDBPort` for `INDEXED_DB_PORT_KEY`, expose it as `TestRendererResult.indexed_db_port`, and share it automatically with `InProcessWorkerPort` worker handlers via `WorkerServer` parent-scope DI inheritance.

#### Scenario: Worker procedure and UI component share FakeIndexedDBPort in TestRenderer
- **WHEN** a component rendered via `TestRenderer.render()` invokes a `WebWorker` procedure over `InProcessWorkerPort` that writes `await inject(INDEXED_DB_PORT_KEY).put("snap", b"sqlite-bytes")`
- **THEN** `await result.indexed_db_port.get("snap")` on the test result SHALL immediately return `b"sqlite-bytes"`
