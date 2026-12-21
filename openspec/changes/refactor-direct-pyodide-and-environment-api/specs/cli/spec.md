# Delta Specification: cli

## MODIFIED Requirements

### Requirement: The dev server shall serve runtime assets locally

When `runtime_serving="local"`, the dev server SHALL serve the 5 Pyodide core runtime files (`pyodide.mjs`, `pyodide.asm.mjs`, `pyodide.asm.wasm`, `python_stdlib.zip`, `pyodide-lock.json`) under `/_webcompy-assets/{PYODIDE_VERSION}/pyodide/` alongside the packaged hashed host runtime bundles under `/_webcompy-runtime/`.

#### Scenario: Dev server with runtime_serving=local serves Pyodide core files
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

#### Scenario: Runtime-local manifest points to local Pyodide
- **WHEN** runtime-local mode is enabled
- **THEN** `#wc-manifest.pyodide.index_url` SHALL equal `/{base_url_prefix}_webcompy-assets/{PYODIDE_VERSION}/pyodide/`
- **AND** `#wc-manifest.pyodide.lockfile_url` SHALL equal `/{base_url_prefix}_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide-lock.json`

### Requirement: Builds without external Pyodide packages shall boot via PyScript files zip extraction without micropip

When all browser dependencies are pure Python and bundled (so `pyodide_package_names` is empty), `generate_html()` SHALL emit deterministic content-hashed `.zip` archives and configure `#wc-manifest.pyodide.files` with clean extraction directories (`"./"`, `"./_wc_app"`, `"./_wc_fw"`, without trailing `/*`) and omit `packages`, skipping `micropip` initialization. In split mode, `#wc-manifest.app.sys_path_prepend` SHALL list the ordered import directories.

#### Scenario: Bundled zip uses clean extraction directory
- **WHEN** a bundled app has zero external Pyodide packages
- **THEN** `#wc-manifest.pyodide.files` SHALL map the archive URL to `"./"` without a `"packages"` key

### Requirement: Generated HTML SHALL emit worker script metadata when generated workers exist

`generate_html()` SHALL emit `#wc-manifest.workers.entries` containing the built-in `"__webcompy_executor__": {"role": "executor"}` entry plus each registered user worker (`role: "compute"`, optional `script_url`, optional `config`). It SHALL NOT emit legacy `<meta name="webcompy-workers">` or `<meta name="webcompy-worker-configs">` tags.

#### Scenario: User workers appear in manifest worker entries
- **WHEN** `worker_scripts={"math": "math-aaaa1111.py"}` is passed to `generate_html()`
- **THEN** `#wc-manifest.workers.entries["math"]` SHALL equal `{"role": "compute", "script_url": "/_webcompy-worker/math-aaaa1111.py"}`

### Requirement: Generated HTML shall include PyScript Pyodide bootstrapping

`generate_html()` SHALL emit `<script type="application/json" id="wc-manifest">` (version `v: 2`) and `<script type="module" src="{base_url}_webcompy-runtime/main.<hash>.js">`, with `<link rel="modulepreload">` for `main.<hash>.js` (and local Pyodide assets when `runtime_serving="local"`). No `<script type="py">`, `core.js`, `core.css`, or inline executable `<script>` blocks SHALL be emitted.

#### Scenario: Generated HTML uses direct Pyodide boot manifest
- **WHEN** `generate_html()` renders a page
- **THEN** the output SHALL include `#wc-manifest` with `"v": 2` and `<script type="module" src=".../_webcompy-runtime/main.<hash>.js">`
- **AND** SHALL NOT contain `<script type="py">`, `core.js`, or `core.css`

### Requirement: Generated HTML shall include the main-thread loading controller script

The loading controller logic SHALL execute inside the external hashed host runtime bundle (`/_webcompy-runtime/main.<hash>.js`) driven by `#wc-manifest.loading` configuration (`selector`, `mode`, `interaction`, `stages`, `dormant`, `reveal_delay_ms`, `timeout_seconds`, `fade_out_ms`, `messages`, `stage_ceilings`). No inline executable loading controller `<script>` block SHALL be emitted.

#### Scenario: Loading configuration lives in manifest
- **WHEN** a page is generated with `loading={"stages": False}`
- **THEN** `#wc-manifest.loading.stages` SHALL be `false`
- **AND** no inline `<script>(function` loading controller block SHALL appear in the HTML

### Requirement: Build pipeline SHALL generate deterministic worker bootstrap scripts

`resolve_worker_scripts()` SHALL generate deterministic content-hashed bootstrap scripts under `_webcompy-worker/` for user-registered compute workers with dotted `entrypoint` strings and no explicit `script`. The built-in `__webcompy_executor__` worker SHALL be handled by `worker-entry.js` via `role: "executor"` rather than emitting a `_wc_executor-<hash8>.py` file.

#### Scenario: Zero user workers emits no bootstrap scripts
- **WHEN** an app registers no user workers
- **THEN** `resolve_worker_scripts()` SHALL return empty dicts `({}, {})`
