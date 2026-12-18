## ADDED Requirements

### Requirement: webcompy.worker SHALL provide a generic leaf_worker_guard ContextVar hook checked by WorkerPoolExecutor

`webcompy.worker` SHALL expose a `ContextVar`-backed context manager `leaf_worker_guard(reason: str = "leaf worker")` so leaf workers (such as Single-Writer storage workers) can mark their execution scope as a DAG terminal without coupling `webcompy` to downstream packages. While `leaf_worker_guard` is active in the current context, instantiating or submitting work to `WorkerPoolExecutor` (including via `use_worker_executor`) SHALL raise `RuntimeError` immediately.

#### Scenario: WorkerPoolExecutor rejects nested invocation inside an active leaf_worker_guard

- **WHEN** a worker handler runs inside `with leaf_worker_guard("SqliteWorkerConnection"):` and attempts to instantiate `WorkerPoolExecutor` or call `executor.submit(...)`
- **THEN** a `RuntimeError` naming the active leaf-worker guard SHALL be raised immediately before spawning or dispatching to any pool slot
- **AND** once the `with leaf_worker_guard(...)` block exits, subsequent `WorkerPoolExecutor` calls outside the leaf context SHALL proceed normally
