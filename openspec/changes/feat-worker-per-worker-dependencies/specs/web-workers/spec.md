# Spec Delta: web-workers

## ADDED Requirements

### Requirement: Build-isolated worker dependencies shall reach workers without polluting main runtime state
When `WebComPyBuildConfig.workers` declares worker dependencies, build and HTML pipelines SHALL deliver resolved `packages`, dependency archive `files`, and `lockFileURL` solely to `BrowserWorkerPort.spawn()` via `<meta name="webcompy-worker-configs">`. Main startup SHALL keep zero-`micropip` `.zip` mode when eligible, while workers lazily load their isolated dependencies across SSR, SSG, prebuilt, and `standalone=True`.

#### Scenario: End-to-end zero-micropip main thread and lazy worker computation in browser
- **WHEN** an application uses an isolated worker depending on a third-party package in `WebComPyBuildConfig.workers` while leaving main `dependencies` empty and runs in Chromium (`prod`, `generate`, and `prebuild`)
- **THEN** page load SHALL initialize the main thread with zero `"micropip"` import in `sys.modules` and without downloading worker WASM/archive files eagerly
- **THEN** clicking to call `use_worker()` SHALL spawn the worker, import the worker-only dependency inside the worker, and return binary/structured results without error

#### Scenario: Standalone offline worker execution with zero external requests
- **WHEN** the application is built and served with `standalone=True` (`wasm_serving="local"`, `runtime_serving="local"`) and `base_url` configured
- **THEN** both initial page load and lazy worker activation with third-party packages SHALL succeed with zero network requests to external CDN origins
