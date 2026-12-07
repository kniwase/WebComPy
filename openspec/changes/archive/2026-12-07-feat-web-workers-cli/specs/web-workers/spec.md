# Spec Delta

## ADDED Requirements

### Requirement: CLI-bundled WebWorker entrypoints SHALL use dotted module:attr notation

`WebWorker.entrypoint` for CLI-bundled workers SHALL use dotted `<module>:<attr>` notation referencing the exported `WebWorker` instance (for example, `myapp.workers.math:worker`). Worker modules using CLI bundling SHALL NOT execute `run_worker()` at module import time because the generated bootstrap script imports the target and invokes `run_worker()` after configuring runtime paths.

#### Scenario: Bundled worker module exports WebWorker without top-level run_worker

- **WHEN** a worker module defines `worker = WebWorker("math", entrypoint="myapp.workers.math:worker")` and binds contracts without calling `run_worker(worker)` at top level
- **THEN** the main application imports `worker` safely on main thread and server without side effects while the CLI-generated bootstrap script invokes `run_worker(worker)` inside the PyWorker

### Requirement: BrowserWorkerPort SHALL resolve omitted script URLs from HTML worker metadata

When `worker.script` is non-empty, `BrowserWorkerPort.spawn()` SHALL use it directly. When `worker.script` is `None` or empty, `BrowserWorkerPort.spawn()` SHALL parse `<meta name="webcompy-workers">` in the document and resolve the URL for `worker.name`, raising `WebComPyException` if the metadata element or worker entry is absent.

#### Scenario: Auto-resolving script URL from worker metadata on spawn

- **WHEN** `BrowserWorkerPort.spawn(worker)` runs for `WebWorker("math", entrypoint="myapp.workers.math:worker")` where `script=None`
- **AND** the document includes `<meta name="webcompy-workers" content='{"math": "/_webcompy-worker/math-1234abcd.py"}'>`
- **THEN** `BrowserWorkerPort.spawn()` SHALL spawn `PyWorker` using that resolved URL

#### Scenario: Explicit script overrides metadata and missing metadata fails clearly

- **WHEN** `worker.script` is explicitly set (e.g. `"/custom/worker.py"`)
- **THEN** `BrowserWorkerPort.spawn()` SHALL spawn using `/custom/worker.py` regardless of `<meta name="webcompy-workers">`
- **WHEN** `worker.script` is `None` and `<meta name="webcompy-workers">` is missing or lacks `worker.name`
- **THEN** `BrowserWorkerPort.spawn()` SHALL raise `WebComPyException` naming `worker.name`
