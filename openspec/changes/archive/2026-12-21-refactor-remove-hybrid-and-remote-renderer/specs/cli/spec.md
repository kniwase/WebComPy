# Delta Specification: cli

## REMOVED Requirements

### Requirement: Generated HTML shall include PyScript bootstrapping
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: CLI flags shall override build config values
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: Generated HTML shall include the loading controller script
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: Build pipeline SHALL generate deterministic worker bootstrap scripts from app.workers
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: Hybrid runtime mode shall package isolated MicroPython main-thread zip and Pyodide App Worker bootstrap
**Reason**: Hybrid `runtime_mode="micropython-worker"` packaging (`webcompy_mpy-*.zip`, `_wc_app_worker-*.py`, `wc-manifest`, and `window.__wcp_js_gate`) is retired with the MicroPython renderer and Remote DOM runtime.
**Migration**: Build and serve applications using the default single-thread Pyodide runtime.

## MODIFIED Requirements

### Requirement: The prebuild command shall materialize deployable prebuild artifacts

The CLI SHALL provide a `python -m webcompy prebuild` subcommand accepting `--config`, `--out`, `--prerender {none,static,all}`, `--emit-python`, `--embed-resources`, `--no-embed-resources`, `--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving {cdn,local}`, `--runtime-serving {cdn,local}`, `--standalone`, `--no-standalone`, and `--wheel-mode {bundled,split}`. `--out` SHALL resolve relative to the current working directory (falling back to `app_package_path / build_config.prebuild_dir` when omitted), and CLI flags SHALL override the corresponding `WebComPyBuildConfig` fields for the invocation. `--embed-resources` and `--no-embed-resources` SHALL form a mutually exclusive group and SHALL require `--emit-python` (rejecting usage without `--emit-python` with a CLI usage error).

#### Scenario: Prebuild command writes prebuild artifacts and optional Python module
- **WHEN** a developer runs `python -m webcompy prebuild --config my_app.webcompy_config --out .webcompy-build --prerender static --emit-python src/webcompy_prebuilt.py`
- **THEN** `.webcompy-build/.gitignore`, `.webcompy-build/prebuild.json`, `.webcompy-build/public/`, and `src/webcompy_prebuilt.py` SHALL be produced with exit code 0

#### Scenario: Resource embedding flags require --emit-python
- **WHEN** a developer runs `python -m webcompy prebuild --no-embed-resources` without `--emit-python`
- **THEN** the CLI SHALL exit non-zero with an explicit error explaining that resource embedding flags only apply with `--emit-python`

### Requirement: The start command shall support serving from prebuilt artifacts via --prebuilt

`python -m webcompy start` SHALL accept `--prebuilt [DIR]` (directory optional) and `--no-serve-assets`. When `--prebuilt` is supplied without a directory value, the server SHALL resolve the directory from `WEBCOMPY_PREBUILT_DIR` if non-empty, otherwise from `app_package_path / build_config.prebuild_dir`. `create_asgi_app(..., prebuilt_dir=..., serve_assets=...)` and `webcompy start --prebuilt` SHALL bypass `resolve_build_artifacts()` and load `PrebuildManifest` instead. Combining `--prebuilt` with `--dev` or build-time override flags (`--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving`, `--runtime-serving`, `--standalone`, `--no-standalone`, `--wheel-mode`) SHALL fail fast with a clear CLI error.

#### Scenario: Starting server from prebuilt artifacts without build-time resolution
- **WHEN** a developer runs `python -m webcompy start --prebuilt .webcompy-build`
- **THEN** `create_asgi_app()` SHALL load `PrebuildManifest` and serve from `.webcompy-build/public/` without invoking `resolve_build_artifacts()` or writing to disk

#### Scenario: Mutually exclusive flags with --prebuilt fail fast
- **WHEN** a developer runs `python -m webcompy start --prebuilt --dev` or `python -m webcompy start --prebuilt --wheel-mode split`
- **THEN** the CLI SHALL exit non-zero before starting uvicorn with an error naming the incompatible flag

### Requirement: Build, static, resource, and server pipelines SHALL fail closed on secret and credential files

`webcompy_cli` SHALL scan `app_package_path`, `static_files_dir`, `resource_allow_list`, and external `WorkerBuildConfig.package_path` directories across `start`, `generate`, and `prebuild`, aborting with `WebComPyCliException` on `connections.toml`, `.webcompy/**`, `.env`, `.env.*`, `*.p8`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, or `*credentials*.json` unless matched by `allow_secret_like_files` (allowing `*.db` fixtures and pruning `.venv`/`venv`/build dirs).

#### Scenario: Secret or credential file inside app_package_path, static_files_dir, or external worker package aborts build fail-closed

- **WHEN** `connections.toml`, `.webcompy/connections.toml`, `.env.production`, `rsa_key.p8`, `cert.pem`, or `gcp-credentials.json` is placed inside `app_package_path`, `static_files_dir`, or an external `WorkerBuildConfig.package_path` directory and `resolve_build_artifacts`, `generate_static_site`, `prebuild_app` (including `--emit-python`), or `create_asgi_app` is invoked
- **THEN** `WebComPyCliException` SHALL be raised naming the offending relative path and remediation guidance
- **AND** no finalized `dist/` or `prebuild_dir` output SHALL contain the secret file

#### Scenario: Project-root connections.toml outside app_package_path, virtualenv CA certs, and SQLite .db fixtures succeed

- **WHEN** `connections.toml` lives at the project root outside `app_package_path`, `app_package_path/.venv/lib/certifi/cacert.pem` exists inside a local virtual environment (alongside `__pycache__`, `.git`, `.webcompy_modules`, `.webcompy-build`, and `.staging-*`), and `app_package_path/fixtures/seed.db` is present
- **THEN** the secret guard SHALL pass without false positives

#### Scenario: Pinpoint allow_secret_like_files opt-out permits intentional non-secret fixtures only

- **WHEN** `app_package_path` contains both `fixtures/mock_credentials.json` and `prod_key.pem`, and `WebComPyBuildConfig(..., allow_secret_like_files=("fixtures/mock_credentials.json",))` is configured
- **THEN** `fixtures/mock_credentials.json` SHALL be permitted while `prod_key.pem` SHALL still fail closed with `WebComPyCliException`

## ADDED Requirements

### Requirement: Generated HTML shall include PyScript Pyodide bootstrapping
Every generated HTML page SHALL contain `<script type="py" config="...">` importing `from {package}.app import app` (not `from {package}.bootstrap import app`) and calling `app.run()`. Generated HTML SHALL NOT emit `<script type="mpy">` or `<script type="application/json" id="wc-manifest">`. The mount div SHALL use the ID from `WebComPyAppConfig.selector` (without the `#` prefix).

#### Scenario: Inspecting generated HTML
- **WHEN** a generated `index.html` is examined for an app package named `myapp`
- **THEN** it SHALL contain `<script type="py">` with `from myapp.app import app`
- **AND** it SHALL NOT contain `<script type="mpy">` or `<script type="application/json" id="wc-manifest">`
- **AND** the mount div SHALL use the selector ID from `WebComPyAppConfig.selector`

#### Scenario: Inspecting generated HTML with custom selector
- **WHEN** `WebComPyAppConfig(selector="#my-widget")` is used
- **THEN** the generated HTML SHALL contain `<div id="my-widget">`

#### Scenario: Inspecting generated HTML with profiling enabled
- **WHEN** `WebComPyAppConfig(profile=True)` is used and a generated `index.html` is examined
- **THEN** the `<script type="py">` tag SHALL start with `import time` and `_pyscript_ready = time.perf_counter()`
- **AND** after the app import, `app._profile_data["pyscript_ready"] = _pyscript_ready` SHALL be present
- **AND** `app.run()` SHALL follow

#### Scenario: Inspecting generated HTML with profiling disabled
- **WHEN** `WebComPyAppConfig(profile=False)` (default) is used and a generated `index.html` is examined
- **THEN** the `<script type="py">` tag SHALL contain only `from <package>.app import app; app.run()`

### Requirement: CLI flags shall override supported build config values
CLI flags SHALL override values from `WebComPyBuildConfig`. The following flags SHALL be supported: `--dev`, `--port`, `--dist`, `--config`, `--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving`, `--runtime-serving`, `--standalone`, `--no-standalone`, `--wheel-mode`.

#### Scenario: Overriding with --no-serve-all-deps
- **WHEN** a developer runs `python -m webcompy start --dev --no-serve-all-deps`
- **THEN** `WebComPyBuildConfig.serve_all_deps` SHALL be `False` for the session

#### Scenario: Overriding with --wasm-serving local
- **WHEN** a developer runs `python -m webcompy start --dev --wasm-serving local`
- **THEN** `WebComPyBuildConfig.wasm_serving` SHALL be `"local"` for the session

#### Scenario: Overriding with --runtime-serving local
- **WHEN** a developer runs `python -m webcompy start --dev --runtime-serving local`
- **THEN** `WebComPyBuildConfig.runtime_serving` SHALL be `"local"` for the session

#### Scenario: Overriding with --standalone
- **WHEN** a developer runs `python -m webcompy generate --standalone`
- **THEN** `WebComPyBuildConfig.standalone` SHALL be `True` for the session

### Requirement: Generated HTML shall include the main-thread loading controller script

Every generated HTML page SHALL include an inline classic `<script>` (the JavaScript loading controller) immediately after the `#webcompy-loading` element that registers `window` listeners for PyScript progress lifecycle events and drives stage labels, sub-status, progress bar, and the stall watchdog.

#### Scenario: Controller present in generated HTML

- **WHEN** a generated `index.html` is examined
- **THEN** an inline classic script implementing the loading controller SHALL appear immediately after the `#webcompy-loading` element
- **AND** the controller SHALL NOT be a module script

#### Scenario: Controller present for both dev server and SSG output

- **WHEN** HTML is produced by the dev server SSR handler or by `webcompy generate`
- **THEN** both outputs SHALL include the loading controller

### Requirement: Build pipeline SHALL generate deterministic worker bootstrap scripts

`resolve_build_artifacts()` SHALL unconditionally generate `_wc_executor-{hash8}.py` targeting `webcompy.worker._executor_worker:executor_worker` (mirroring split `.zip` `sys.path`) mapped to `"__webcompy_executor__"` without importing `webcompy.worker` on CPython. For `app._worker_registry` workers, it SHALL validate `script`/`entrypoint`, skip codegen for explicit `script`, and validate `<module>:<attr>` sources.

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

#### Scenario: Build always auto-emits the built-in executor bootstrap script

- **WHEN** an application with no user-registered workers builds
- **THEN** `resolve_build_artifacts()` SHALL emit a deterministic `_wc_executor-{hash8}.py` bootstrap script mapped to `"__webcompy_executor__"`
- **AND** `webcompy.worker` SHALL NOT be imported on CPython during `resolve_build_artifacts()`

#### Scenario: Split files-zip mode includes archive sys.path entries in executor bootstrap

- **WHEN** a project builds in `wheel_mode="split"` with `.zip` archives
- **THEN** `_wc_executor-{hash8}.py` SHALL prepend `["./_wc_app", "./_wc_fw", ...]` to `sys.path` matching the main-thread bootloader before importing `webcompy.worker._executor_worker`
