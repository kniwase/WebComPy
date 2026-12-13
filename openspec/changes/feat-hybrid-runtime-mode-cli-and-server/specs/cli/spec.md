# Spec Delta

## MODIFIED Requirements

### Requirement: Generated HTML shall include PyScript bootstrapping
Every generated HTML page SHALL include PyScript bootstrapping appropriate to the active `runtime_mode`. In `runtime_mode="pyodide"` (default), generated HTML SHALL contain `<script type="py" config="...">` importing `from {package}.app import app` (not `from {package}.bootstrap import app`) and calling `app.run()`. In `runtime_mode="micropython-worker"`, generated HTML SHALL NOT emit `<script type="py">`; instead, it SHALL emit `<script type="application/json" id="wc-manifest">` carrying Phase 1 declarative rules, loading parameters, and `"app_worker"` (`script` URL under `{base_url}_webcompy-worker/` and the resolved Pyodide `config`), followed by `<script type="mpy" config="...">` loading `{base_url}_webcompy-app-package/{mpy_wheel_filename}` (and local `{base_url}_webcompy-assets/{PYSCRIPT_VERSION}/micropython/micropython.mjs` when `runtime_serving="local"`) and scheduling `from webcompy._mpy_renderer.boot import boot_hybrid_main; asyncio.create_task(boot_hybrid_main())`. In both modes, the mount div SHALL use the ID from `WebComPyAppConfig.selector` (without the `#` prefix).

#### Scenario: Inspecting generated HTML
- **WHEN** a generated `index.html` is examined for an app package named `myapp` with `runtime_mode="pyodide"`
- **THEN** it SHALL contain `<script type="py">` with `from myapp.app import app`
- **AND** it SHALL NOT contain `<script type="mpy">` or `<script type="application/json" id="wc-manifest">`
- **AND** the mount div SHALL use the selector ID from `WebComPyAppConfig.selector`

#### Scenario: Inspecting generated HTML with custom selector
- **WHEN** `WebComPyAppConfig(selector="#my-widget")` is used
- **THEN** the generated HTML SHALL contain `<div id="my-widget">`

#### Scenario: Inspecting generated HTML with profiling enabled
- **WHEN** `WebComPyAppConfig(profile=True)` and `runtime_mode="pyodide"` are used and a generated `index.html` is examined
- **THEN** the `<script type="py">` tag SHALL start with `import time` and `_pyscript_ready = time.perf_counter()`
- **AND** after the app import, `app._profile_data["pyscript_ready"] = _pyscript_ready` SHALL be present
- **AND** `app.run()` SHALL follow

#### Scenario: Inspecting generated HTML with profiling disabled
- **WHEN** `WebComPyAppConfig(profile=False)` (default) and `runtime_mode="pyodide"` are used and a generated `index.html` is examined
- **THEN** the `<script type="py">` tag SHALL contain only `from <package>.app import app; app.run()`

#### Scenario: Inspecting generated HTML in micropython-worker hybrid mode
- **WHEN** `generate_html()` renders a page with `runtime_mode="micropython-worker"`, `mpy_wheel_filename="webcompy_mpy-0+sha.12345678.zip"`, and `app_worker_script="_wc_app_worker-abcdef01.py"`
- **THEN** the HTML SHALL contain `<script type="application/json" id="wc-manifest">` embedding `"app_worker"` (`script` pointing to `{base_url}_webcompy-worker/_wc_app_worker-abcdef01.py` and the resolved Pyodide `config`) and `"loading"` metadata
- **AND** the HTML SHALL contain `<script type="mpy" config="...">` configuring `files` exclusively for `webcompy_mpy-0+sha.12345678.zip` (plus local `micropython/micropython.mjs` `interpreter` when `runtime_serving="local"`) and scheduling `boot_hybrid_main()`
- **AND** the HTML SHALL NOT contain `<script type="py"`

### Requirement: Generated HTML shall include the loading controller script

In `runtime_mode="pyodide"` (default), every generated HTML page SHALL include an inline classic `<script>` (the JavaScript loading controller) immediately after the `#webcompy-loading` element that registers `window` listeners for PyScript progress lifecycle events and drives stage labels, sub-status, progress bar, and the stall watchdog. In `runtime_mode="micropython-worker"`, the inline JavaScript loading controller SHALL be omitted because `webcompy._mpy_renderer` boots before `reveal_delay_ms` (`350 ms` default) and drives `#webcompy-loading` from Python; instead, a minimal non-`eval` `window.__wcp_js_gate` helper SHALL be present so the Approach 1A JS-boundary gate operates even on strict-CSP pages disallowing `'unsafe-eval'`.

#### Scenario: Controller present in generated HTML
- **WHEN** a generated `index.html` is examined in default `runtime_mode="pyodide"`
- **THEN** an inline classic script implementing the loading controller SHALL appear immediately after the `#webcompy-loading` element
- **AND** the controller SHALL NOT be a module script

#### Scenario: Controller present for both dev server and SSG output
- **WHEN** HTML is produced by the dev server SSR handler or by `webcompy generate` in `runtime_mode="pyodide"`
- **THEN** both outputs SHALL include the loading controller

#### Scenario: JavaScript loading controller omitted and __wcp_js_gate installed in micropython-worker mode
- **WHEN** HTML is generated with `runtime_mode="micropython-worker"`
- **THEN** the `#webcompy-loading` element and its `--wc-delay`/`--wc-fade` attributes SHALL still be rendered in `<body>`
- **AND** the inline JavaScript `_loading_controller_script` SHALL NOT be emitted
- **AND** `window.__wcp_js_gate` SHALL be defined without `eval` or `new Function`

### Requirement: The prebuild command shall materialize deployable prebuild artifacts

The CLI SHALL provide a `python -m webcompy prebuild` subcommand accepting `--config`, `--out`, `--prerender {none,static,all}`, `--emit-python`, `--embed-resources`, `--no-embed-resources`, `--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving {cdn,local}`, `--runtime-serving {cdn,local}`, `--standalone`, `--no-standalone`, `--wheel-mode {bundled,split}`, and `--runtime-mode {pyodide,micropython-worker}`. `--out` SHALL resolve relative to the current working directory (falling back to `app_package_path / build_config.prebuild_dir` when omitted), and CLI flags SHALL override the corresponding `WebComPyBuildConfig` fields for the invocation. `--embed-resources` and `--no-embed-resources` SHALL form a mutually exclusive group and SHALL require `--emit-python` (rejecting usage without `--emit-python` with a CLI usage error).

#### Scenario: Prebuild command writes prebuild artifacts and optional Python module
- **WHEN** a developer runs `python -m webcompy prebuild --config my_app.webcompy_config --out .webcompy-build --prerender static --emit-python src/webcompy_prebuilt.py`
- **THEN** `.webcompy-build/.gitignore`, `.webcompy-build/prebuild.json`, `.webcompy-build/public/`, and `src/webcompy_prebuilt.py` SHALL be produced with exit code 0

#### Scenario: Resource embedding flags require --emit-python
- **WHEN** a developer runs `python -m webcompy prebuild --no-embed-resources` without `--emit-python`
- **THEN** the CLI SHALL exit non-zero with an explicit error explaining that resource embedding flags only apply with `--emit-python`

### Requirement: The start command shall support serving from prebuilt artifacts via --prebuilt

`python -m webcompy start` SHALL accept `--prebuilt [DIR]` (directory optional) and `--no-serve-assets`. When `--prebuilt` is supplied without a directory value, the server SHALL resolve the directory from `WEBCOMPY_PREBUILT_DIR` if non-empty, otherwise from `app_package_path / build_config.prebuild_dir`. `create_asgi_app(..., prebuilt_dir=..., serve_assets=...)` and `webcompy start --prebuilt` SHALL bypass `resolve_build_artifacts()` and load `PrebuildManifest` instead. Combining `--prebuilt` with `--dev` or build-time override flags (`--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving`, `--runtime-serving`, `--standalone`, `--no-standalone`, `--wheel-mode`, `--runtime-mode`) SHALL fail fast with a clear CLI error.

#### Scenario: Starting server from prebuilt artifacts without build-time resolution
- **WHEN** a developer runs `python -m webcompy start --prebuilt .webcompy-build`
- **THEN** `create_asgi_app()` SHALL load `PrebuildManifest` and serve from `.webcompy-build/public/` without invoking `resolve_build_artifacts()` or writing to disk

#### Scenario: Mutually exclusive flags with --prebuilt fail fast
- **WHEN** a developer runs `python -m webcompy start --prebuilt --dev`, `python -m webcompy start --prebuilt --wheel-mode split`, or `python -m webcompy start --prebuilt --runtime-mode micropython-worker`
- **THEN** the CLI SHALL exit non-zero before starting uvicorn with an error naming the incompatible flag

## ADDED Requirements

### Requirement: Hybrid runtime mode shall package isolated MicroPython main-thread zip and Pyodide App Worker bootstrap

When `WebComPyBuildConfig.runtime_mode == "micropython-worker"`, `resolve_build_artifacts()` SHALL:
1. Build `webcompy_mpy-0+sha.{hash8}.zip` via `make_mpy_renderer_zip()`, register it in `app_package_files` and `BuildArtifacts.mpy_wheel_filename`, and serve/materialize it under `/_webcompy-app-package/`.
2. Generate a deterministic `_wc_app_worker-{hash8}.py` bootstrap script configuring `sys.path` (matching `bundled`/`split` `.zip` or `.whl` layouts), importing the application instance, and calling `webcompy.ports._remote._boot.run_app_worker(app)`, register it in `worker_script_files` and `BuildArtifacts.app_worker_script` (served/materialized under `/_webcompy-worker/`), and omit it from `worker_script_map` so `<meta name="webcompy-workers">` contains only user-registered `WebWorker`s.
3. Extract explicit declarative SSR Phase 1 attributes (`data-wc-state`, `data-wc-bind-attr`, `data-wc-bind-class`, `data-wc-bind-text`, `data-wc-local`, `data-wc-replay`) into `<script id="wc-manifest" type="application/json">` with deterministic `data-wc-id` identifiers, while treating `"data-wc-id"` as a framework-internal attribute during hydration (`_WEBCOMPY_INTERNAL_ATTRS`) so `0` attribute hydration mismatches occur.
4. Reuse `v0.0.17` per-worker dependency archives (`worker_dep_archives`), `<meta name="webcompy-worker-configs">`, `webcompy-lock.json` v2 `"workers"`, local WASM/CDN mirroring, and PWA `precache="auto"` worker-archive deferral without modification.

When `WebComPyBuildConfig.runtime_mode == "pyodide"` (default), neither `webcompy_mpy-*.zip` nor `_wc_app_worker-*.py` SHALL be generated.

#### Scenario: Hybrid build isolates main-thread archive from user and Pyodide packages while preserving compute worker configs
- **WHEN** `resolve_build_artifacts()` and `generate_html()` run with `runtime_mode="micropython-worker"`, main `dependencies=["numpy"]`, and a registered compute worker `"calc"`
- **THEN** `<script type="mpy" config>` SHALL reference only `webcompy_mpy-0+sha.{hash8}.zip` via `files` with zero `packages` or `micropip`
- **AND** `wc-manifest["app_worker"]` SHALL reference `/_webcompy-worker/_wc_app_worker-{hash8}.py` and the Pyodide `packages` configuration including `{app}-0+sha.{hash8}-py3-none-any.whl` and `"numpy"`
- **AND** `<meta name="webcompy-workers">` SHALL list `"calc"` without exposing an internal `"__app__"` entry

#### Scenario: Declarative data-wc attributes compile into wc-manifest with zero hydration mismatches
- **WHEN** an SSR component renders an element with `data-wc-state`, `data-wc-bind-attr`, `data-wc-local`, or `data-wc-replay` under `runtime_mode="micropython-worker"`
- **THEN** `generate_html()` SHALL assign a deterministic `data-wc-id` on that element and serialize the corresponding `states`, `bindings`, and `listeners` entries into `<script id="wc-manifest" type="application/json">`
- **AND** hydrating that element in `WorkerAppRenderContext` SHALL record `0` hydration mismatches and preserve `data-wc-id`
