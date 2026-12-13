# prebuild Specification

## Purpose

Defines WebComPy's build-once prebuild pipeline and lightweight runtime serving contract—supporting dynamic SSR, hybrid static+SSR, and pre-rendered SSG plus live API/RPC across CPython FaaS platforms and edge Emscripten/Pyodide runtimes such as Cloudflare Workers Python without startup filesystem writes or heavy build dependencies.

## Requirements

### Requirement: prebuild_app and webcompy prebuild SHALL materialize atomic prebuild directories

`prebuild_app(app, build_config, *, output_dir=None, emit_python_path=None, embed_resources=True) -> pathlib.Path` (and `python -m webcompy prebuild`) SHALL resolve build artifacts once at build time and materialize a deployable directory layout containing `<prebuilt_dir>/.gitignore` (containing `"*\n"`), `<prebuilt_dir>/prebuild.json`, and `<prebuilt_dir>/public/` mirroring URL paths (`_webcompy-app-package/`, `_webcompy-assets/` when local serving is configured, `_webcompy-resource/`, hash-rewritten `_webcompy-ui/`, copied `static_files_dir` contents, materialized `StaticRoute` payloads, `manifest.webmanifest` / `sw.js` when PWA is enabled, and pre-rendered HTML files). Relative `output_dir` / `WebComPyBuildConfig.prebuild_dir` values SHALL resolve relative to `build_config.app_package_path`, while `--out` CLI values resolve relative to the current working directory. Before writing, `prebuild_app()` SHALL reject dangerous targets (the filesystem root, the current working directory, `app_package_path`, or any ancestor of `app_package_path` or the current working directory) with a `WebComPyException` (`WebComPyCliException`). Materialization SHALL write into a staging directory adjacent to the target output directory, write `prebuild.json` last, and swap atomically so failed builds preserve any existing valid prebuild directory.

#### Scenario: Successful prebuild produces URL-mirrored public tree and gitignore
- **WHEN** `prebuild_app(app, build_config)` runs for an application with `prerender="none"`
- **THEN** `<prebuilt_dir>/.gitignore` SHALL exist with content `"*\n"`
- **AND** `<prebuilt_dir>/public/` SHALL contain `_webcompy-app-package/`, rewritten `_webcompy-ui/`, allow-listed `_webcompy-resource/` files, static files, and materialized `StaticRoute` files
- **AND** `<prebuilt_dir>/prebuild.json` SHALL be written outside `public/`

#### Scenario: Dangerous target directory fails fast without deleting files
- **WHEN** `prebuild_app()` resolves `output_dir` to `/`, the current working directory, `app_package_path`, or a parent directory of `app_package_path` or CWD
- **THEN** `prebuild_app()` SHALL raise `WebComPyException` before creating or removing any files

#### Scenario: Failed prebuild leaves existing prebuilt directory intact
- **WHEN** a valid `<prebuilt_dir>` already exists and a subsequent `prebuild_app()` run fails during asset resolution or HTML prerendering
- **THEN** the staging directory SHALL be cleaned up and the existing `<prebuilt_dir>` SHALL remain untouched

### Requirement: Unified prerender depth SHALL control build-time HTML generation and runtime SSR gating

`WebComPyBuildConfig.prerender` (`"none" | "static" | "all"`, defaulting to `"none"`) and per-route `RouterPage.prerender` (`bool`) SHALL jointly control which routes are pre-rendered into `<prebuilt_dir>/public/` at build time and whether runtime dynamic SSR remains active (`ssr_enabled`). Across nested routes, the innermost explicit `RouterPage.prerender` boolean along a route chain SHALL take precedence; routes without an explicit override SHALL follow `build_config.prerender`:

- **History mode with `prerender="none"`**: only routes with effective explicit `prerender=True` are materialized into `public/` (raising `WebComPyException` if any `prerender=True` route has unenumerated dynamic path parameters), `has_404_html` is `False`, and `ssr_enabled` is `True`.
- **History mode with `prerender="static"`**: all enumerable routes (static routes and dynamic routes with `path_params`) whose effective override is not `False` SHALL be materialized alongside `public/404.html` (raising `WebComPyException` if any `prerender=True` route lacks `path_params`), `has_404_html` is `True`, and `ssr_enabled` is `True` if any route remains dynamic or excluded (`effective_explicit is False`), or `False` if every route was pre-rendered.
- **History mode with `prerender="all"`**: all routes and `public/404.html` SHALL be materialized (`ssr_enabled=False`, `has_404_html=True`); if any route is non-enumerable (dynamic path parameters without `path_params`) or sets `prerender=False`, the build SHALL fail immediately with a `WebComPyException` identifying the route pattern and recommending `path_params` or `"static"`/`"none"`.
- **Hash mode (or apps without routes)**: `prerender="none"` produces no pre-rendered HTML (`ssr_enabled=True`); `prerender="static"` or `"all"` materializes `public/index.html` (`ssr_enabled=False`, rejecting routes declaring `prerender=False`).

During build-time prerendering, error handling SHALL temporarily enforce the fail-fast `"ssg"` error policy without mutating the `app` instance past completion. When PWA is enabled and pre-rendered HTML or materialized `StaticRoute` files exist in `public/`, `sw.js` precache enumeration SHALL run after `public/` HTML and `StaticRoute` writes complete.

#### Scenario: Hybrid prerender="static" materializes static pages while keeping dynamic SSR active
- **WHEN** a history-mode app defines static routes (`"/"`, `"/about"`), a route with `prerender=False` (`"/dashboard"`), and an unenumerated dynamic route (`"/users/{id}"`), and builds with `prerender="static"`
- **THEN** `public/index.html`, `public/about/index.html`, and `public/404.html` SHALL be generated
- **AND** `"/dashboard"` and `"/users/{id}"` SHALL NOT be pre-rendered, and `prebuild.json` SHALL record `ssr_enabled=true` and `has_404_html=true`

#### Scenario: Full prerender="all" disables runtime SSR and fails fast on unenumerated dynamic routes
- **WHEN** an app has route `"/users/{id}"` without `path_params` and `prebuild_app()` runs with `prerender="all"`
- **THEN** `prebuild_app()` SHALL raise `WebComPyException` identifying `"/users/{id}"`
- **WHEN** all routes are enumerable and none override `prerender=False` under `prerender="all"`
- **THEN** all route HTML files and `404.html` SHALL be emitted to `public/` and `prebuild.json` SHALL record `ssr_enabled=false`

#### Scenario: Build-time prerendering fails fast on component error and does not persist fallback markup
- **WHEN** a route being pre-rendered raises inside an `ErrorBoundary` during `prebuild_app()`
- **THEN** `prebuild_app()` SHALL fail with that exception (following `"ssg"` error policy) and SHALL NOT emit partial fallback HTML into `public/`

#### Scenario: PWA precache captures pre-rendered HTML and materialized static routes
- **WHEN** `build_config.pwa.enabled` is `True` and `prebuild_app()` runs with `prerender="static"` or `"all"` alongside `static_routes`
- **THEN** `public/sw.js` SHALL include the pre-rendered page routes and materialized static routes in its precache manifest

### Requirement: PrebuildManifest SHALL validate compatibility in O(1) without filesystem writes or hashing

`webcompy_server` SHALL expose an immutable `PrebuildManifest` (`schema_version = 1`), `PrebuildStaticRouteMeta`, and `load_prebuild_manifest(prebuilt_dir) -> PrebuildManifest`. The manifest SHALL capture build metadata (`webcompy_version`, `pyscript_version`, `app_package_name`, `app_version`, `base_url`, `wheel_mode`, `wheel_filename`, `fw_wheel_filename`, `extra_wheel_filenames`, `pyodide_package_names`, `wasm_serving`, `wasm_asset_files`, `runtime_serving`, `runtime_asset_files`, `lockfile_url`, `resource_allow_list`, `resource_version`, `static_files`, `static_routes`, `asset_hashes`, `pwa_enabled`, `loading_template_html`, `prerender_mode`, `prerendered_routes`, `has_404_html`, `ssr_enabled`). Package archive fields (`wheel_filename`, `fw_wheel_filename`, `extra_wheel_filenames`) SHALL accept either `.whl` wheels or `.zip` `files`-mode archives produced by the build pipeline, and `_build_prebuilt_serving_components()` SHALL forward `manifest.runtime_asset_files` to `generate_html()` so prebuilt SSR responses emit matching runtime preload hints. Validating and loading a manifest at startup SHALL perform zero SHA-256 calculations, zero filesystem writes, zero network calls, and never invoke `sys.exit()`. Startup SHALL raise `WebComPyException` when `schema_version` is unsupported, `pyscript_version` mismatches the active `webcompy` runtime, `manifest.base_url` differs from `app.config.base_url`, or expected `public/_webcompy-app-package/` archives (`wheel_filename` and `extra_wheel_filenames`) are absent when `serve_assets=True`; mismatched `webcompy_version` SHALL log a warning without failing startup. When `loading_template_html` is present in the manifest, SSR HTML rendering SHALL use that pre-resolved string after single startup validation without re-reading files from disk per request.

#### Scenario: O(1) startup rejects mismatched pyscript_version or base_url
- **WHEN** `create_prebuilt_asgi_app()` or `load_prebuild_manifest()` validates a manifest whose `pyscript_version` or `base_url` differs from the running application
- **THEN** `WebComPyException` SHALL be raised with an actionable rebuild message without hashing assets or writing to disk

#### Scenario: Cold start performs zero filesystem writes and zero asset hashing
- **WHEN** `create_prebuilt_asgi_app(app, prebuilt_dir)` initializes against a read-only prebuild directory containing `.zip` or `.whl` browser archives
- **THEN** it SHALL succeed without creating `.webcompy_modules/`, updating `webcompy-lock.json`, walking ancestor directories for `pyproject.toml`, importing `webcompy_cli`, or recomputing asset hashes

#### Scenario: Pre-validated loading template eliminates per-request disk reads
- **WHEN** a custom file-based loading template was configured at prebuild time (`loading_template_html` populated in `PrebuildManifest`)
- **THEN** SSR requests SHALL inject that template without reading from the filesystem on each request

#### Scenario: Prebuilt serving emits runtime preload hints and files-mode config from manifest metadata
- **WHEN** `create_prebuilt_asgi_app()` serves a prebuilt manifest with `runtime_serving="local"` and `.zip` package archives (`pyodide_package_names` empty)
- **THEN** `generate_html()` SHALL emit `<head>` preload/modulepreload hints matching `manifest.runtime_asset_files` and configure `py-config.files` without `packages`

### Requirement: create_prebuilt_asgi_app SHALL serve prebuilt applications across CPython and Emscripten runtimes

`webcompy_server` SHALL export `create_prebuilt_asgi_app(app, prebuilt=None, *, mounts=None, static_routes=None, root_app=None, serve_assets=True, resource_port=None, resources_dir=None) -> ASGIApp`. When `prebuilt` is `None`, it SHALL resolve the directory path from `os.environ.get("WEBCOMPY_PREBUILT_DIR")`, raising `WebComPyException` when unset or empty. When `prebuilt` is a `PrebuildManifest` with `prebuilt_dir=None` and `serve_assets=True`, startup SHALL raise `WebComPyException`.

Route precedence and serving semantics SHALL satisfy:
1. When `serve_assets=True`, framework asset endpoints (`/_webcompy-app-package/*`, local `/_webcompy-assets/*`, `/_webcompy-ui/*`, `/_webcompy-resource/*`, PWA `/manifest.webmanifest` & `/sw.js`), static files, and prebuilt materialized `static_routes` SHALL be served from `<prebuilt_dir>/public/` with production `Content-Type` and `Cache-Control` headers matching live prod serving (including `public, max-age=31536000, immutable` on `/_webcompy-resource/*` only when a non-empty `v` query parameter is present, and `public, max-age=3600` otherwise).
2. Runtime `static_routes` overrides (if supplied), validated user `mounts`, and JSON-RPC endpoints (`/_webcompy-rpc`) SHALL remain active regardless of `serve_assets` or `ssr_enabled`.
3. For history-mode HTML requests when `serve_assets=True`, requests matching `manifest.prerendered_routes` SHALL return the pre-rendered HTML from `public/` without running SSR; unmatched requests SHALL run dynamic SSR when `manifest.ssr_enabled=True`, or serve `public/404.html` with HTTP status 404 when `manifest.ssr_enabled=False`, `manifest.has_404_html=True`, and `Accept` includes `text/html` (otherwise 404). For hash-mode requests when `serve_assets=True` and `""` is in `manifest.prerendered_routes`, `public/index.html` SHALL be served directly without SSR.
4. When `serve_assets=False`, framework asset, static file, and pre-rendered static HTML routes SHALL NOT be registered; additionally, when `serve_assets=False` and `manifest.ssr_enabled=False` (pure API/RPC mode alongside CDN/Static Assets), the HTML catch-all route SHALL be omitted completely so unmatched routes return 404 without invoking SSR.
5. In Emscripten environments (`IS_EMSCRIPTEN` is `True`, such as Cloudflare Workers Python), all route handlers SHALL execute asynchronously without spawning OS threads (`Response` with bytes instead of Starlette `FileResponse`, and inline invocation of synchronous `StaticRoute` handlers instead of `asyncio.to_thread`).

#### Scenario: Serving prebuilt hybrid app serves pre-rendered routes without SSR and renders dynamic routes
- **WHEN** `create_prebuilt_asgi_app(app, prebuilt_dir)` serves a hybrid prebuilt manifest (`prerender="static"`, `ssr_enabled=True`)
- **THEN** requests to pre-rendered routes (e.g., `/about`) SHALL return `200 OK` from `public/about/index.html` without instantiating `ServerRenderContext`
- **AND** requests to non-prerendered routes (e.g., `/users/42`) SHALL execute dynamic SSR and emit any SSR-set response headers/cookies

#### Scenario: Cloudflare Workers / CDN mode with serve_assets=False and ssr_enabled=False omits HTML catch-all
- **WHEN** `create_prebuilt_asgi_app(app, prebuilt_manifest, serve_assets=False)` runs from a `prerender="all"` prebuild (`ssr_enabled=False`)
- **THEN** mounted ASGI routes and `/_webcompy-rpc` SHALL respond normally
- **AND** requests to static or page paths such as `/` or `/_webcompy-ui/index.css` SHALL return `404` because no asset or HTML catch-all routes are registered

#### Scenario: Emscripten runtime serves prebuilt assets and routes without spawning threads
- **WHEN** `create_prebuilt_asgi_app()` handles asset or page requests while `IS_EMSCRIPTEN` is `True`
- **THEN** it SHALL NOT invoke `FileResponse` or `asyncio.to_thread`, avoiding `can't start new thread` errors

#### Scenario: Missing WEBCOMPY_PREBUILT_DIR fails fast when prebuilt=None
- **WHEN** `create_prebuilt_asgi_app(app)` is called with `prebuilt=None` and `WEBCOMPY_PREBUILT_DIR` is unset or empty
- **THEN** `WebComPyException` SHALL be raised immediately

### Requirement: --emit-python SHALL generate a standalone Python manifest module for VFS-constrained runtimes

`prebuild_app(..., emit_python_path=...)` and `python -m webcompy prebuild --emit-python <path>` SHALL emit a Ruff-compliant standalone Python module defining a single public export `PREBUILD: PrebuildManifest` (with `__all__ = ["PREBUILD"]`) that imports only standard library (`base64`) and `webcompy_server`. When `embed_resources=True` (default, `--embed-resources`), allow-listed resource files SHALL be embedded as in-memory bytes inside `PREBUILD` and emit warnings to `stderr` if any single resource exceeds 256 KiB or total embedded resources exceed 1 MiB. When `--no-embed-resources` is passed, `embedded_resources` SHALL be `None`. `prebuild_app()` SHALL reject any `emit_python_path` located inside `build_config.app_package_path` with `WebComPyException` (`WebComPyCliException`) so build manifests are never bundled into browser wheels.

#### Scenario: Emitting standalone Python module avoids underscore linting issues and wheel leakage
- **WHEN** `python -m webcompy prebuild --emit-python src/webcompy_prebuilt.py` runs
- **THEN** `src/webcompy_prebuilt.py` SHALL define `PREBUILD: PrebuildManifest` and `__all__ = ["PREBUILD"]` with valid syntax and type annotations
- **WHEN** `--emit-python` points inside `app_package_path` (e.g., `my_app/webcompy_prebuilt.py`)
- **THEN** the command SHALL fail with `WebComPyCliException` before writing the file

#### Scenario: Zero-filesystem startup using emitted PREBUILD and serve_assets=False
- **WHEN** a server runtime imports `PREBUILD` from the emitted module and calls `create_prebuilt_asgi_app(app, PREBUILD, serve_assets=False)`
- **THEN** startup and SSR resource reads (`load_text` / `load_bytes`) SHALL succeed with zero local filesystem reads

### Requirement: Prebuild pipeline SHALL persist, validate, and serve generated worker scripts

`PrebuildManifest` (`schema_version = 1`) SHALL add optional `worker_scripts: Mapping[str, str]` (omitted from `to_dict()` when empty and rejecting invalid paths). `prebuild_app()` SHALL materialize `public/_webcompy-worker/` and emit `worker_scripts` in `--emit-python`. `validate_prebuild_manifest()` SHALL check script presence in O(1), and `create_prebuilt_asgi_app()` SHALL serve scripts via `_file_response()` and forward `worker_scripts` to `generate_html()`.

#### Scenario: Backward-compatible PrebuildManifest serialization for worker_scripts

- **WHEN** `PrebuildManifest.from_dict()` parses a legacy `schema_version == 1` manifest without a `"worker_scripts"` key
- **THEN** `manifest.worker_scripts` SHALL default to an empty immutable mapping and `manifest.to_dict()` SHALL omit `"worker_scripts"`
- **WHEN** `"worker_scripts"` contains a path traversal segment or non-`.py` filename
- **THEN** `PrebuildManifest.from_dict()` SHALL raise `WebComPyException`

#### Scenario: Prebuild materialization, O(1) validation, and --emit-python parity

- **WHEN** `prebuild_app(..., emit_python_path=...)` builds an app with generated workers
- **THEN** `<prebuilt_dir>/public/_webcompy-worker/{filename}` SHALL exist and `PREBUILD.worker_scripts` SHALL be emitted into the standalone Python manifest
- **AND** `validate_prebuild_manifest(..., serve_assets=True)` SHALL raise `WebComPyException` if any expected script under `public/_webcompy-worker/` is missing

#### Scenario: Threadless prebuilt serving serves worker scripts and injects HTML metadata

- **WHEN** `create_prebuilt_asgi_app()` serves a prebuilt app with `worker_scripts`
- **THEN** `GET {base_url}_webcompy-worker/{filename}` SHALL return `text/x-python; charset=utf-8` via `_file_response()` without spawning OS threads
- **AND** prebuilt SSR responses SHALL forward `worker_scripts` to `generate_html()`

### Requirement: Prebuild pipeline shall persist, validate, and serve per-worker dependencies cleanly
`PrebuildManifest` (`schema_version = 1`) SHALL add optional `worker_packages` (`Mapping[str, Sequence[str]]`) and `worker_dep_archives` (`Mapping[str, str]`, archive filename only), omitted from `to_dict()` when empty. Manifest validation SHALL verify safe filenames and O(1) archive existence, admit `worker_dep_archives` to prebuilt `allowed_wheels` without entering `extra_wheel_filenames` or main preloads, emit them in `--emit-python`, and pass worker configs to `generate_html()`.

#### Scenario: Preserving schema_version 1 backwards compatibility when workers have no build dependencies
- **WHEN** an application has empty `worker_packages` and `worker_dep_archives`
- **THEN** `PrebuildManifest.to_dict()` and `--emit-python` SHALL omit both fields while keeping `schema_version = 1`

#### Scenario: Validating worker_dep_archives safety and isolating from main preloads
- **WHEN** `worker_dep_archives` contains `{"chart": "worker_chart_deps-0+sha.12345678.zip"}`
- **THEN** `validate_prebuild_manifest()` SHALL verify the filename contains no path separators or `..` and confirm `public/_webcompy-app-package/{filename}` exists in O(1)
- **THEN** `create_prebuilt_asgi_app()` SHALL allow serving that archive via `_webcompy-app-package/`, keep it out of `extra_wheel_filenames` and main `<link rel="preload">`, and pass worker package URLs (`{base_url}_webcompy-assets/packages/...` when `wasm_serving="local"`) and worker `lockFileURL` into `generate_html()`

#### Scenario: Rejecting unsafe worker_dep_archives filenames
- **WHEN** `PrebuildManifest.from_dict()` or `validate_prebuild_manifest()` inspects a `worker_dep_archives` entry containing `/`, `\`, `..`, or invalid characters
- **THEN** validation SHALL raise a manifest error rejecting the unsafe path

### Requirement: Prebuild pipeline shall persist, validate, and serve hybrid runtime_mode artifacts backward-compatibly

`PrebuildManifest` (`schema_version = 1`) SHALL add optional `runtime_mode: Literal["pyodide", "micropython-worker"] = "pyodide"`, `mpy_wheel_filename: str = ""`, and `app_worker_script: str = ""` fields. When `runtime_mode == "pyodide"` and `mpy_wheel_filename` / `app_worker_script` are empty, `PrebuildManifest.to_dict()` and `--emit-python` SHALL omit all three keys so `prebuild.json` and generated Python manifest modules remain unchanged for default Pyodide deployments. When `runtime_mode == "micropython-worker"`:
1. `PrebuildManifest.from_dict()` and `validate_prebuild_manifest()` SHALL require safe non-empty filenames (`mpy_wheel_filename` matching safe `.zip` archive rules and `app_worker_script` matching safe `.py` worker script rules) and, when `serve_assets=True`, verify in O(1) that `public/_webcompy-app-package/{mpy_wheel_filename}` and `public/_webcompy-worker/{app_worker_script}` exist on disk.
2. `--emit-python` SHALL serialize `runtime_mode`, `mpy_wheel_filename`, and `app_worker_script` on `PREBUILD`.
3. `create_prebuilt_asgi_app()` SHALL admit `mpy_wheel_filename` to `_webcompy-app-package/` serving and `app_worker_script` to `_webcompy-worker/` serving without spawning OS threads, and forward `runtime_mode`, `mpy_wheel_filename`, and `app_worker_script` into `generate_html()` for dynamic SSR requests.

#### Scenario: Legacy and default pyodide prebuild manifests omit hybrid keys under schema_version 1
- **WHEN** `PrebuildManifest.from_dict()` loads a `schema_version == 1` manifest without `runtime_mode`, `mpy_wheel_filename`, or `app_worker_script`
- **THEN** `manifest.runtime_mode` SHALL default to `"pyodide"` with `mpy_wheel_filename == ""` and `app_worker_script == ""`
- **AND** `manifest.to_dict()` and `_emit_python_manifest()` SHALL omit all three keys

#### Scenario: Hybrid prebuild materializes, validates in O(1), and serves MicroPython zip and App Worker script
- **WHEN** `prebuild_app(app, build_config, emit_python_path=...)` runs with `build_config.runtime_mode == "micropython-worker"`
- **THEN** `<prebuilt_dir>/public/_webcompy-app-package/{mpy_wheel_filename}` and `<prebuilt_dir>/public/_webcompy-worker/{app_worker_script}` SHALL exist and `PREBUILD` SHALL record `runtime_mode="micropython-worker"`
- **AND** `create_prebuilt_asgi_app()` SHALL serve both files with immutable `Cache-Control` headers, render dynamic SSR routes with `<script type="mpy">` and `<script id="wc-manifest">`, and raise `WebComPyException` in O(1) at startup if either file is missing or uses an unsafe path


