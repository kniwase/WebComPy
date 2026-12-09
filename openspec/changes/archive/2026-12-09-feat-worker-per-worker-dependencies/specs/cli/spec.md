# Spec Delta: cli

## ADDED Requirements

### Requirement: Worker dependencies shall remain isolated from main-thread startup archives and micropip
`resolve_build_artifacts()` SHALL compute main `pyodide_package_names` and `use_files_zip` solely from main `dependencies`. Without main external packages, main startup SHALL retain zero-`micropip` `.zip` mode even when workers require WASM or CDN packages. Worker pure-Python dependencies absent from main assets SHALL be bundled per worker into deterministic content-hashed `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip` archives.

#### Scenario: Zero-micropip main startup preserved when only workers use WASM or CDN packages
- **WHEN** main `dependencies` is empty (or contains only local pure-Python packages) and `workers["chart"]` declares `numpy`
- **THEN** `BuildArtifacts.use_files_zip` SHALL remain `True` and main `pyodide_package_names` SHALL remain empty
- **THEN** generated main HTML `<script type="py" config>` SHALL omit `"packages"` and keep `.zip` `"files"` extraction targets free of worker packages

#### Scenario: Bundling worker pure-Python dependencies into dedicated archive
- **WHEN** a worker has `LOCAL_PURE_PYTHON` dependencies (or `CDN_PURE_PYTHON` dependencies with `serve_all_deps=True`) not already bundled in main archives
- **THEN** the CLI SHALL emit `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip` via deterministic canonical ZIP hashing, register it in `app_package_files` and `worker_dep_archives[worker_name]`, and exclude it from main `extra_wheel_filenames` and main `<link rel="preload">` tags

#### Scenario: Deduplicating pure-Python packages already shipped to the main thread
- **WHEN** a pure-Python dependency appears in both the main bundle and a worker's resolved pure-Python set
- **THEN** the worker archive builder SHALL omit the duplicated package from `worker_{slug}_deps-*.zip` (and omit emitting an archive if no worker-specific pure-Python files remain)

### Requirement: Worker bootstrap scripts and metadata shall propagate resolved worker dependencies
When a worker owns a dependency `.zip`, its generated `/_webcompy-worker/{filename}` bootstrap script SHALL prepend `./_wc_worker_deps` to `sys.path[:0]` before `run_worker()`. Whenever any worker has resolved `packages`, a dependency archive, or a worker `lockFileURL`, `BuildArtifacts` SHALL carry `worker_packages` and `worker_dep_archives`, and `generate_html()` SHALL emit `<meta name="webcompy-worker-configs">` (including workers with explicit `script=`).

#### Scenario: Prepending _wc_worker_deps inside worker bootstrap script
- **WHEN** `generate_worker_bootstrap_source()` builds a bootstrap script for a worker with a dependency archive
- **THEN** the generated `.py` script SHALL prepend `"./_wc_worker_deps"` to `sys.path` before importing the worker target module and calling `run_worker()`

#### Scenario: Emitting webcompy-worker-configs HTML metadata for resolved workers
- **WHEN** `generate_html()` renders an application having non-empty worker `packages` or `worker_dep_archives`
- **THEN** `<head>` SHALL include `<meta name="webcompy-worker-configs" content="...">` containing JSON keyed by worker name with resolved `"packages"`, `"files"` (`{"{base_url}_webcompy-app-package/{zip_filename}": "./_wc_worker_deps/*"}`), and `"lockFileURL"` as applicable
- **THEN** a worker configured in `WebComPyBuildConfig.workers` with explicit `WebWorker(..., script="...")` SHALL still receive its entry in `<meta name="webcompy-worker-configs">` even when omitted from `<meta name="webcompy-workers">`

#### Scenario: Emitting build warning for explicit WebWorker.config packages in local WASM or standalone builds
- **WHEN** any registered worker defines `"packages"` inside `WebWorker.config` while `wasm_serving="local"` or `standalone=True`
- **THEN** `resolve_build_artifacts()` SHALL log a warning recommending moving those packages to `WebComPyBuildConfig.workers` so local wheel resolution and offline serving apply

### Requirement: Local WASM and runtime serving shall cover main+worker assets across all base URLs
With `wasm_serving="local"`, the CLI SHALL download the main+worker WASM wheel union into `_webcompy-assets/packages/`, rewrite `worker_packages` to local `{base_url}` URLs, and supply worker `lockFileURL` even when `runtime_serving="cdn"` and main uses `.zip`. With `runtime_serving="local"`, worker CDN pure-Python wheels SHALL mirror into local `pyodide/` assets. Live SSR and prebuilt routes SHALL serve `/_webcompy-app-package/` and `/_webcompy-assets/` under non-root `base_url`.

#### Scenario: Local WASM wheel deduplication and lockFileURL propagation
- **WHEN** `wasm_serving="local"`, `runtime_serving="cdn"`, main uses zero `micropip` `.zip`, and two workers depend on `"numpy"`
- **THEN** `_webcompy-assets/packages/` SHALL download `"numpy-*.whl"` once
- **THEN** `<meta name="webcompy-worker-configs">` SHALL map both workers' `packages` to `"{base_url}_webcompy-assets/packages/{file_name}"` and include worker `"lockFileURL"`, while main `<script type="py" config>` omits `"lockFileURL"` and `"packages"`

#### Scenario: Standalone offline builds mirror worker CDN pure-Python transitive wheels
- **WHEN** `standalone=True` (`wasm_serving="local"` and `runtime_serving="local"`) is built for an app with WASM or CDN pure-Python worker dependencies (e.g., `matplotlib` transitive deps `cycler`, `pyparsing`, `python-dateutil`)
- **THEN** `download_runtime_assets()` SHALL mirror `workers[*].pure_python_packages` with `in_pyodide_cdn=True` alongside main `pure_python_packages` into local `pyodide/` assets so worker startup makes zero external network requests

#### Scenario: Non-root base_url serving for live SSR package and WASM assets
- **WHEN** `WebComPyAppConfig(base_url="/sub/")` is served via live SSR `create_asgi_app()`
- **THEN** `/sub/_webcompy-app-package/{filename}` and `/sub/_webcompy-assets/packages/{filename}` SHALL return `200 OK` alongside unprefixed paths
