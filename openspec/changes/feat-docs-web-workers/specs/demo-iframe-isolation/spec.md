# Spec Delta: demo-iframe-isolation

## ADDED Requirements

### Requirement: Web Worker showcase demo SHALL execute in an isolated standard.html iframe without registering workers on the docs shell

`standard.html` SHALL whitelist `"web_workers": []` to run `/_demos/web_workers/app.py` in an isolated iframe spawning `WebWorker("compute", script="/_demos/web_workers/worker.py")`. `worker.py` SHALL add `"."` to `sys.path` and guard `run_worker(...)` under `if IS_WORKER:` for CPython `TestRenderer` unit tests, while `docs_app/app.py` registers no workers.

#### Scenario: Docs shell pages emit zero worker metadata while showcase spawns real PyWorker

- **WHEN** a user visits `/documents/advanced/web-workers` or `/documents/examples/web-workers`
- **THEN** the parent `docs_app` document SHALL NOT contain `<meta name="webcompy-workers">` or `/_webcompy-worker/` script tags
- **AND** the embedded `/_demos/standard.html?app=web_workers` iframe SHALL spawn `/_demos/web_workers/worker.py` as a Pyodide Web Worker and execute Unary RPC, `StreamingProcedure`, and zero-copy `Transferable` `bytes` calls cleanly

#### Scenario: Worker demo executes under CPython TestRenderer without starting worker loop

- **WHEN** `tests/test_docs_demos.py` imports `static._demos.web_workers.worker` under CPython and renders `WebWorkersDemo` with `TestRenderer`
- **THEN** `IS_WORKER` is `False` so module-level `run_worker()` is skipped
- **AND** `TestRenderer.worker_port` (`InProcessWorkerPort`) executes Unary, Streaming, and binary contracts in-process

## MODIFIED Requirements

### Requirement: Demo apps SHALL honor design tokens and fix cross-component scoped styling boundaries

All demo apps under `docs_app/static/_demos/` SHALL derive surface, text, border, and accent colors from theme CSS variables (or define explicit light/dark-safe tokens matching WCAG 2.1 AA contrast `>= 4.5:1`) and SHALL NOT pass parent-only `scoped_style` classes across component `webcompy-cid` boundaries where child components or slotted subtrees would remain unstyled. Furthermore, the `routing` demo SHALL display a non-empty root path (`"/"`) on initial load and style its child route panels cleanly.

#### Scenario: Interactive demos remain legible in dark and OS-inverted themes

- **WHEN** `fetch_sample`, `transition`, `storage_sync`, `todo`, `teleport`, `matplotlib_sample`, `ui_form_controls`, `rpc_middleware_mock`, `fetch_middleware_mock`, `i18n_playground`, `web_workers`, and `todo_tutorial/step1..step6` render inside an iframe under both light and dark modes (across OS light and OS dark preferences)
- **THEN** all readable text, status badges, buttons, inputs, modals, and dropdowns SHALL maintain at least 4.5:1 foreground-to-background contrast

#### Scenario: Cross-component styles apply to child routes, slots, and task lists

- **WHEN** `routing` child route views, `migration_users` slotted directory cards/rows, and `todo_tutorial/step3..step6` task lists render in a browser
- **THEN** the rendered elements SHALL carry matching scoped styles on their owning components (or shared demo stylesheet) rather than silently failing due to parent `webcompy-cid` attribute mismatch
