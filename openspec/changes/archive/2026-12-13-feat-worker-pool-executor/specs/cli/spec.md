## MODIFIED Requirements

### Requirement: Build pipeline SHALL generate deterministic worker bootstrap scripts from app.workers

`resolve_build_artifacts()` SHALL unconditionally generate `_wc_executor-{hash8}.py` targeting `webcompy.worker._executor_worker:executor_worker` (mirroring split `.zip` `sys.path`) mapped to `"__webcompy_executor__"` across `pyodide` and `micropython-worker` modes without importing `webcompy.worker` on CPython. For `app._worker_registry` workers, it SHALL validate `script`/`entrypoint`, skip codegen for explicit `script`, and validate `<module>:<attr>` sources.

#### Scenario: Generating bootstrap scripts for entrypoint workers

- **WHEN** an app registers `WebWorker("math", entrypoint="myapp.workers.math:worker")` with `script=None` and builds with `resolve_build_artifacts()`
- **THEN** a deterministic `{slug}-{hash8}.py` script SHALL be generated that imports `myapp.workers.math`, resolves `worker`, and calls `run_worker(...)`
- **AND** worker modules containing browser-only top-level imports SHALL NOT be executed on CPython during build

#### Scenario: Split files-zip mode includes archive sys.path entries in worker bootstrap

- **WHEN** a project builds in `wheel_mode="split"` with `.zip` archives and registers an `entrypoint` worker
- **THEN** the generated bootstrap script SHALL prepend `["./_wc_app", "./_wc_fw", ...]` to `sys.path` matching the main-thread bootloader before importing the worker module

#### Scenario: Explicit script skips codegen and missing script/entrypoint fails fast

- **WHEN** a registered worker provides an explicit `script` URL
- **THEN** no bootstrap script SHALL be generated for that worker
- **WHEN** a registered worker omits both `script` and `entrypoint`, or declares an invalid `<module>:<attr>` syntax or non-existent module source path
- **THEN** `resolve_build_artifacts()` SHALL raise `WebComPyException`

#### Scenario: Zero-worker applications pay zero worker overhead

- **WHEN** an application never accesses `app.workers` and `app._worker_registry` is `None` or empty
- **THEN** `resolve_build_artifacts()` SHALL emit only the built-in `"__webcompy_executor__"` bootstrap script `_wc_executor-{hash8}.py` without importing `webcompy.worker` on CPython or instantiating `app._worker_registry`

#### Scenario: Build always auto-emits the built-in executor bootstrap script in both runtime modes

- **WHEN** an application with no user-registered workers builds in either `runtime_mode="pyodide"` or `runtime_mode="micropython-worker"`
- **THEN** `resolve_build_artifacts()` SHALL emit a deterministic `_wc_executor-{hash8}.py` bootstrap script mapped to `"__webcompy_executor__"`
- **AND** `webcompy.worker` SHALL NOT be imported on CPython during `resolve_build_artifacts()`

#### Scenario: Split files-zip mode includes archive sys.path entries in executor bootstrap

- **WHEN** a project builds in `wheel_mode="split"` with `.zip` archives
- **THEN** `_wc_executor-{hash8}.py` SHALL prepend `["./_wc_app", "./_wc_fw", ...]` to `sys.path` matching the main-thread / App Worker bootloader before importing `webcompy.worker._executor_worker`

### Requirement: Generated HTML SHALL emit worker script metadata when generated workers exist

`generate_html()` SHALL emit `<meta name="webcompy-workers" content="...">` containing a JSON object mapping each generated worker name (including `"__webcompy_executor__"`) to `{base_url}_webcompy-worker/{filename}` whenever `worker_script_map` is non-empty, and SHALL omit the meta element when `worker_script_map` is `None` or empty.

#### Scenario: Worker metadata injected with base_url prefixing

- **WHEN** `generate_html()` renders a page for an app with generated worker `"math"` mapped to `"math-1234abcd.py"` and `base_url="/sub/"`
- **THEN** `<head>` SHALL contain `<meta name="webcompy-workers">` whose decoded `content` JSON equals `{"math": "/sub/_webcompy-worker/math-1234abcd.py"}`

#### Scenario: Non-worker apps omit worker metadata element

- **WHEN** `generate_html()` renders a page with an explicitly empty `worker_script_map` (`None` or `{}`)
- **THEN** `<meta name="webcompy-workers">` SHALL NOT appear in the generated HTML

#### Scenario: Generated HTML includes reserved executor metadata with base_url prefixing

- **WHEN** `generate_html()` renders a page built with `base_url="/sub/"`
- **THEN** `<head>` SHALL contain `<meta name="webcompy-workers">` whose decoded `content` JSON includes `"__webcompy_executor__": "/sub/_webcompy-worker/_wc_executor-<hash8>.py"`
