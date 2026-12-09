# Spec Delta: web-workers

## ADDED Requirements

### Requirement: Build-isolated worker dependencies shall reach workers without polluting main runtime state
Resolved worker `packages`, archive `files`, and `lockFileURL` SHALL reach `BrowserWorkerPort.spawn()` via `<meta name="webcompy-worker-configs">`, leaving eligible main builds in zero-`micropip` `.zip` mode. `BrowserWorkerPort.spawn()` SHALL forward resolved `version` or `interpreter` via `pyscript.PyWorker(..., version=...)` so SSR, SSG, prebuilt, and `standalone=True` workers resolve local runtimes and wheels cleanly.

#### Scenario: End-to-end zero-micropip main thread and lazy worker computation in browser
- **WHEN** an application uses an isolated worker depending on a third-party package in `WebComPyBuildConfig.workers` while leaving main `dependencies` empty and runs in Chromium (`prod`, `generate`, and `prebuild`)
- **THEN** page load SHALL initialize the main thread with zero `"micropip"` import in `sys.modules` and without downloading worker WASM/archive files eagerly
- **THEN** clicking to call `use_worker()` SHALL spawn the worker, import the worker-only dependency inside the worker, and return binary/structured results without error

#### Scenario: Standalone offline worker execution with zero external requests
- **WHEN** the application is built and served with `standalone=True` (`wasm_serving="local"`, `runtime_serving="local"`) and `base_url` configured
- **THEN** `BrowserWorkerPort.spawn()` SHALL forward the local `interpreter` URL to `PyWorker(..., version=...)` and both initial page load and lazy worker activation with third-party packages SHALL succeed with zero network requests to external CDN origins
