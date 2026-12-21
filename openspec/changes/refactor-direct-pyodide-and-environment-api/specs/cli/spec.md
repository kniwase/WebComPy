# Delta Specification: cli

## MODIFIED Requirements

### Requirement: The dev server shall serve runtime assets locally

When `runtime_serving="local"`, the dev server SHALL serve the 5 Pyodide core runtime files (`pyodide.mjs`, `pyodide.asm.mjs`, `pyodide.asm.wasm`, `python_stdlib.zip`, `pyodide-lock.json`) under `/_webcompy-assets/{PYODIDE_VERSION}/pyodide/` alongside the packaged hashed host runtime bundles under `/_webcompy-runtime/`.

#### Scenario: Dev server with runtime_serving=local serves all PyScript bundle files
- **WHEN** a developer starts the dev server with `runtime_serving="local"`
- **THEN** the 5 Pyodide core files SHALL be available at `/_webcompy-assets/{PYODIDE_VERSION}/pyodide/{filename}`
- **AND** no `core.js` or `core.css` PyScript bundle files SHALL be served

### Requirement: The dev server shall serve runtime and WASM assets from disk

When `runtime_serving="local"` or `wasm_serving="local"`, the dev server SHALL serve assets directly from the project-local cache directory using `FileResponse` or equivalent disk-based streaming.

#### Scenario: Serving a local runtime asset
- **WHEN** a browser requests `/_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide.mjs` and `runtime_serving="local"`
- **THEN** the server SHALL stream the file from the project-local cache directory
- **AND** the file SHALL NOT be fully loaded into memory before the response begins

### Requirement: Runtime-local HTML shall reference local runtime asset URLs and configure PyScript for local Pyodide

In runtime-local mode, `generate_html()` SHALL configure `#wc-manifest.pyodide.index_url` to `{base_url}_webcompy-assets/{PYODIDE_VERSION}/pyodide/` and `#wc-manifest.pyodide.lockfile_url` to `{base_url}_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide-lock.json`. No `pyscript.net` or `cdn.jsdelivr.net/pyodide` URLs SHALL appear in the generated HTML.

#### Scenario: Runtime-local PyScript script tag
- **WHEN** runtime-local mode is enabled
- **THEN** `#wc-manifest.pyodide.index_url` SHALL equal `/{base_url_prefix}_webcompy-assets/{PYODIDE_VERSION}/pyodide/`
- **AND** `#wc-manifest.pyodide.lockfile_url` SHALL equal `/{base_url_prefix}_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide-lock.json`
- **AND** no `core.js` or `core.css` PyScript tags SHALL be emitted

#### Scenario: Non-runtime-local HTML is unchanged
- **WHEN** `runtime_serving="cdn"` (default)
- **THEN** `#wc-manifest.pyodide.index_url` SHALL reference the Pyodide CDN URL for `PYODIDE_VERSION`
- **AND** no `pyscript.net` URLs SHALL appear in the HTML

### Requirement: Builds without external Pyodide packages shall boot via PyScript files zip extraction without micropip

When all browser dependencies are pure Python and bundled (so `pyodide_package_names` is empty), `generate_html()` SHALL emit deterministic content-hashed `.zip` archives and configure `#wc-manifest.pyodide.files` with clean extraction directories (`"./"`, `"./_wc_app"`, `"./_wc_fw"`, without trailing `/*`) and omit `packages`, skipping `micropip` initialization. In split mode, `#wc-manifest.app.sys_path_prepend` SHALL list the ordered import directories.

#### Scenario: Bundled zero-external-dep build configures files without packages
- **WHEN** `resolve_build_artifacts()` and `generate_html()` run with `wheel_mode="bundled"` and empty `pyodide_package_names`
- **THEN** `_webcompy-app-package/` SHALL contain `{app_name}-0+sha.{hash8}.zip`
- **AND** `#wc-manifest.pyodide.files` SHALL map the archive URL to `"./"` and omit `"packages"`

#### Scenario: Split zero-external-dep build uses unique extraction directories and prepends sys.path
- **WHEN** `resolve_build_artifacts()` and `generate_html()` run with `wheel_mode="split"` and empty `pyodide_package_names`
- **THEN** `_webcompy-app-package/` SHALL contain `webcompy-0+sha.{hash8}.zip` and `{app_name}-0+sha.{hash8}.zip`, with the framework filename tracked in `extra_wheel_filenames`
- **AND** `#wc-manifest.pyodide.files` SHALL map those archives to `"./_wc_fw"` and `"./_wc_app"` and omit `"packages"`
- **AND** `#wc-manifest.app.sys_path_prepend` SHALL list `["./_wc_app", "./_wc_fw"]`

#### Scenario: External Pyodide dependencies preserve wheel and packages boot path
- **WHEN** `resolve_build_artifacts()` runs with non-empty `pyodide_package_names` (such as `"numpy"`)
- **THEN** the build SHALL emit PEP 427 `.whl` wheel(s) and `#wc-manifest.pyodide.packages` SHALL list the wheel URLs and external package entries

### Requirement: Generated HTML SHALL emit worker script metadata when generated workers exist

`generate_html()` SHALL emit `#wc-manifest.workers.entries` containing the built-in `"__webcompy_executor__": {"role": "executor"}` entry plus each registered user worker (`role: "compute"`, optional `script_url`, optional `config`). It SHALL NOT emit legacy `<meta name="webcompy-workers">` or `<meta name="webcompy-worker-configs">` tags.

#### Scenario: Worker metadata injected with base_url prefixing
- **WHEN** `generate_html()` renders a page for an app with generated worker `"math"` mapped to `"math-1234abcd.py"` and `base_url="/sub/"`
- **THEN** `#wc-manifest.workers.entries["math"]` SHALL equal `{"role": "compute", "script_url": "/sub/_webcompy-worker/math-1234abcd.py"}`

#### Scenario: Non-worker apps omit worker metadata element
- **WHEN** `generate_html()` renders a page with an explicitly empty `worker_script_map` (`None` or `{}`)
- **THEN** `<meta name="webcompy-workers">` SHALL NOT appear in the generated HTML
- **AND** `#wc-manifest.workers.entries` SHALL contain only the built-in `"__webcompy_executor__"` entry

#### Scenario: Generated HTML includes reserved executor metadata with base_url prefixing
- **WHEN** `generate_html()` renders a page built with `base_url="/sub/"`
- **THEN** `#wc-manifest.workers.entries["__webcompy_executor__"]` SHALL equal `{"role": "executor"}` and SHALL NOT reference `_wc_executor-*.py`

### Requirement: Generated HTML shall include PyScript Pyodide bootstrapping

`generate_html()` SHALL emit `<script type="application/json" id="wc-manifest">` (version `v: 2`) and `<script type="module" src="{base_url}_webcompy-runtime/main.<hash>.js">`, with `<link rel="modulepreload">` for `main.<hash>.js` (and local Pyodide assets when `runtime_serving="local"`). No `<script type="py">`, `core.js`, `core.css`, or inline executable `<script>` blocks SHALL be emitted.

#### Scenario: Inspecting generated HTML
- **WHEN** a generated `index.html` is examined for an app package named `myapp`
- **THEN** it SHALL contain `#wc-manifest` with `"v": 2`, `app.module = "myapp.app"`, and `<script type="module" src=".../_webcompy-runtime/main.<hash>.js">`
- **AND** it SHALL NOT contain `<script type="py">`, `<script type="mpy">`, `core.js`, or `core.css`

#### Scenario: Inspecting generated HTML with custom selector
- **WHEN** `WebComPyAppConfig(selector="#my-widget")` is used
- **THEN** the generated HTML SHALL contain `<div id="my-widget">` and `#wc-manifest.app.selector = "#my-widget"`

#### Scenario: Inspecting generated HTML with profiling enabled
- **WHEN** `WebComPyAppConfig(profile=True)` is used and a generated `index.html` is examined
- **THEN** `#wc-manifest.app.profile` SHALL be `true` (or the configured profiling value)
- **AND** no inline `<script type="py">` profiling block SHALL be emitted

#### Scenario: Inspecting generated HTML with profiling disabled
- **WHEN** `WebComPyAppConfig(profile=False)` (default) is used and a generated `index.html` is examined
- **THEN** `#wc-manifest.app.profile` SHALL be omitted or `false`

### Requirement: Generated HTML shall include the main-thread loading controller script

The loading controller logic SHALL execute inside the external hashed host runtime bundle (`/_webcompy-runtime/main.<hash>.js`) driven by `#wc-manifest.loading` configuration (`selector`, `mode`, `interaction`, `stages`, `dormant`, `reveal_delay_ms`, `timeout_seconds`, `fade_out_ms`, `messages`, `stage_ceilings`). No inline executable loading controller `<script>` block SHALL be emitted.

#### Scenario: Controller present in generated HTML
- **WHEN** a generated `index.html` is examined
- **THEN** `#wc-manifest.loading` SHALL contain the resolved loading controller configuration
- **AND** no inline executable loading controller `<script>` block SHALL appear in the HTML

#### Scenario: Controller present for both dev server and SSG output
- **WHEN** HTML is produced by the dev server SSR handler or by `webcompy generate`
- **THEN** both outputs SHALL include `#wc-manifest.loading` and the external `main.<hash>.js` runtime bundle

### Requirement: Build pipeline SHALL generate deterministic worker bootstrap scripts

`resolve_worker_scripts()` SHALL generate deterministic content-hashed bootstrap scripts under `_webcompy-worker/` for user-registered compute workers with dotted `entrypoint` strings and no explicit `script`. The built-in `__webcompy_executor__` worker SHALL be handled by `worker-entry.js` via `role: "executor"` rather than emitting a `_wc_executor-<hash8>.py` file.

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
- **THEN** `resolve_build_artifacts()` SHALL return empty worker script maps without emitting `_wc_executor-*.py`, importing `webcompy.worker` on CPython, or instantiating `app._worker_registry`

#### Scenario: Build always auto-emits the built-in executor bootstrap script
- **WHEN** an application with no user-registered workers builds
- **THEN** `generate_html()` SHALL expose `"__webcompy_executor__": {"role": "executor"}` in `#wc-manifest.workers.entries` rather than emitting a `_wc_executor-*.py` file
- **AND** `webcompy.worker` SHALL NOT be imported on CPython during `resolve_build_artifacts()`

#### Scenario: Split files-zip mode includes archive sys.path entries in executor bootstrap
- **WHEN** a project builds in `wheel_mode="split"` with `.zip` archives
- **THEN** `#wc-manifest.app.sys_path_prepend` SHALL provide `["./_wc_app", "./_wc_fw", ...]` so `worker-entry.js` configures the executor worker's `sys.path` cleanly
