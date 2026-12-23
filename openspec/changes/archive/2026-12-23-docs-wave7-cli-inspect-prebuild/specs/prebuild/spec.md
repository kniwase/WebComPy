# Spec Delta

## ADDED Requirements

### Requirement: prebuild_app and webcompy prebuild SHALL materialize atomic prebuild directories [REQ-PREBUILD-001]

- **Boundary**: `api`

`prebuild_app(app, build_config, *, output_dir=None, emit_python_path=None, embed_resources=True)` and `python -m webcompy prebuild` SHALL resolve artifacts once and atomically materialize `prebuild.json` (written last) beside a URL-mirrored `public/` tree. Relative `output_dir` SHALL resolve against the app package path, while CLI `--out` SHALL resolve against the current working directory.

#### Scenario: [API] Successful prebuild produces URL-mirrored public tree and gitignore

- **WHEN** `prebuild_app(app, build_config)` runs with `prerender="none"`
- **THEN** `<prebuilt_dir>/.gitignore` SHALL contain `"*\n"`, `prebuild.json` SHALL sit outside `public/`, and `public/` SHALL mirror URL paths (`_webcompy-app-package/`, `_webcompy-resource/`, rewritten `_webcompy-ui/`, static files, materialized static routes, and pre-rendered HTML when configured)

#### Scenario: [API] Dangerous target directory fails fast without deleting files

- **WHEN** `output_dir` resolves to `/`, the current working directory, the app package path, or an ancestor of either
- **THEN** `prebuild_app()` SHALL raise `WebComPyCliException` before creating or removing any files

#### Scenario: [API] Failed prebuild leaves existing prebuilt directory intact

- **WHEN** a valid `<prebuilt_dir>` exists and a later run fails during asset resolution or prerendering
- **THEN** the staging directory SHALL be removed and the existing `<prebuilt_dir>` SHALL remain untouched

### Requirement: Unified prerender depth SHALL control build-time HTML generation and runtime SSR gating [REQ-PREBUILD-002]

- **Boundary**: `contract`

Build `prerender` depth (`"none"` | `"static"` | `"all"`, default `"none"`) and per-route `RouterPage.prerender` SHALL jointly decide build-time HTML materialization and the manifest `ssr_enabled` and `has_404_html` flags, with the innermost explicit route override taking precedence.

#### Scenario: [Contract] Prerender="static" materializes static pages while keeping dynamic SSR active

- **WHEN** a history app defines `"/"`, `"/about"`, `"/dashboard"` with `prerender=False`, and `"/users/{id}"` without `path_params`, and builds with `prerender="static"`
- **THEN** `public/index.html`, `public/about/index.html`, and `public/404.html` SHALL exist, `"/dashboard"` and `"/users/{id}"` SHALL NOT be pre-rendered, and the manifest SHALL record `ssr_enabled=true` and `has_404_html=true`
- **WHEN** the same app builds with `prerender="none"`, and a hash-mode app builds with `prerender="static"` or `"all"`
- **THEN** only explicit `prerender=True` routes SHALL be materialized with `ssr_enabled=true` and no 404 page under `"none"`, while hash mode SHALL materialize `public/index.html` with `ssr_enabled=false` and SHALL reject any route declaring `prerender=False`

#### Scenario: [Contract] Full prerender="all" disables runtime SSR and fails fast on unenumerated dynamic routes

- **WHEN** an app has `"/users/{id}"` without `path_params` and builds with `prerender="all"`
- **THEN** prebuild SHALL raise `WebComPyCliException` identifying `"/users/{id}"`
- **WHEN** every route is enumerable and none declares `prerender=False` under `prerender="all"`
- **THEN** all route HTML and `404.html` SHALL be emitted and the manifest SHALL record `ssr_enabled=false` and `has_404_html=true`

#### Scenario: [Contract] Build-time prerendering fails fast on component error and does not persist fallback markup

- **WHEN** a route being pre-rendered raises inside an `ErrorBoundary`
- **THEN** prebuild SHALL fail with that exception under the `"ssg"` error policy and SHALL NOT emit partial fallback HTML

#### Scenario: [Contract] PWA precache captures pre-rendered HTML and materialized static routes

- **WHEN** PWA is enabled and prebuild runs with `prerender="static"` or `"all"` alongside static routes
- **THEN** `public/sw.js` SHALL list the pre-rendered page routes and materialized static routes in its precache manifest

### Requirement: create_prebuilt_asgi_app SHALL serve prebuilt applications across CPython and Emscripten runtimes [REQ-PREBUILD-003]

- **Boundary**: `contract`

`create_prebuilt_asgi_app(app, prebuilt=None, *, mounts=None, static_routes=None, root_app=None, serve_assets=True, resource_port=None, resources_dir=None)` SHALL serve the prebuilt `public/` tree, resolve `prebuilt=None` from `WEBCOMPY_PREBUILT_DIR`, and keep mounts, runtime static-route overrides, and `/_webcompy-rpc` active regardless of `serve_assets` and `ssr_enabled`.

#### Scenario: [Contract] Serving prebuilt app serves pre-rendered routes without SSR and renders dynamic routes

- **WHEN** a manifest with `prerender_mode="static"` and `ssr_enabled=true` is served with `serve_assets=True`
- **THEN** a pre-rendered path such as `/about` SHALL return `200` from `public/about/index.html` without server rendering, and a non-prerendered path such as `/users/42` SHALL run dynamic SSR including SSR-set headers and cookies
- **AND** a versioned resource request SHALL return `Cache-Control: public, max-age=31536000, immutable` only with a non-empty `v` query value, and `public, max-age=3600` otherwise

#### Scenario: [Contract] Pure API mode with serve_assets=False and ssr_enabled=False omits HTML catch-all

- **WHEN** `create_prebuilt_asgi_app(app, manifest, serve_assets=False)` serves a `prerender="all"` manifest (`ssr_enabled=false`)
- **THEN** mounts and `/_webcompy-rpc` SHALL respond normally, while `/` and framework asset paths SHALL return `404` with no asset or HTML catch-all registered

#### Scenario: [Contract] Emscripten runtime serves prebuilt assets and routes without spawning threads

- **WHEN** asset or page requests are handled while the Emscripten flag is true
- **THEN** responses SHALL be byte responses computed inline, with no file-streaming response and no thread offloading

#### Scenario: [Contract] Missing WEBCOMPY_PREBUILT_DIR fails fast when prebuilt=None

- **WHEN** `create_prebuilt_asgi_app(app)` is called with `prebuilt=None` and `WEBCOMPY_PREBUILT_DIR` is unset or empty
- **THEN** `WebComPyException` SHALL be raised immediately

### Requirement: --emit-python SHALL generate a standalone Python manifest module for VFS-constrained runtimes [REQ-PREBUILD-004]

- **Boundary**: `api`

`prebuild_app(emit_python_path=...)` and `python -m webcompy prebuild --emit-python <path>` SHALL emit a module exporting only `PREBUILD: PrebuildManifest` with `__all__ = ["PREBUILD"]`, importing only `webcompy_server` plus `base64` when resources are embedded.

#### Scenario: [API] Emitting standalone Python module avoids wheel leakage

- **WHEN** `python -m webcompy prebuild --emit-python <path>` runs outside the app package
- **THEN** the emitted module SHALL define `PREBUILD: PrebuildManifest` and `__all__ = ["PREBUILD"]` as valid, importable Python
- **WHEN** `--emit-python` points inside the app package path
- **THEN** the command SHALL raise `WebComPyCliException` before writing the file

#### Scenario: [API] Zero-filesystem startup using emitted PREBUILD and serve_assets=False

- **WHEN** `PREBUILD` is imported with embedded resources and passed to `create_prebuilt_asgi_app(app, PREBUILD, serve_assets=False)`, with oversize resources warning at 256 KiB per file or 1 MiB total
- **THEN** startup and SSR resource reads SHALL succeed from embedded bytes with zero filesystem reads, and `--no-embed-resources` SHALL emit `embedded_resources=None`

### Requirement: Prebuild pipeline SHALL persist, validate, and serve generated worker scripts [REQ-PREBUILD-005]

- **Boundary**: `contract`

`PrebuildManifest` (`schema_version=2`) SHALL preserve optional `worker_scripts`, omit the field from serialization when empty, and reject unsafe script filenames. Prebuild SHALL materialize scripts under `public/_webcompy-worker/`, validation SHALL check each recorded script's presence, and serving SHALL expose each script and forward `worker_scripts` into generated HTML.

#### Scenario: [Contract] Backward-compatible PrebuildManifest serialization for worker_scripts

- **WHEN** a `schema_version=2` manifest without `"worker_scripts"` is parsed
- **THEN** `worker_scripts` SHALL default to an empty immutable mapping and serialization SHALL omit `"worker_scripts"`
- **WHEN** a `worker_scripts` value contains a traversal segment or a non-`.py` filename
- **THEN** parsing SHALL raise `WebComPyException`

#### Scenario: [Contract] Prebuild materialization, manifest validation, and --emit-python parity

- **WHEN** prebuild with `emit_python_path` builds an app with generated workers
- **THEN** each `public/_webcompy-worker/<filename>` SHALL exist, `PREBUILD.worker_scripts` SHALL equal the manifest mapping, and validation with `serve_assets=True` SHALL raise `WebComPyException` when a recorded script is missing

#### Scenario: [Contract] Threadless prebuilt serving serves worker scripts and injects HTML metadata

- **WHEN** a prebuilt app with `worker_scripts` is served
- **THEN** `GET <base_url>_webcompy-worker/<filename>` SHALL return `text/x-python; charset=utf-8` with byte-identical content and no thread offloading, and SSR HTML SHALL carry the `worker_scripts` entries

### Requirement: PrebuildManifest v2 validates compatibility in O(1) without writes or hashing [REQ-PREBUILD-006]

- **Boundary**: `contract`

`webcompy_server` SHALL expose immutable `PrebuildManifest` (`PREBUILD_SCHEMA_VERSION=2`) recording `pyodide_version`, `js_runtime_files`, and full build metadata, plus `load_prebuild_manifest()`. Loading and validation SHALL consult manifest fields and recorded file presence only, with zero hashing, writes, or network calls, warning without failing on a `webcompy_version` mismatch.

#### Scenario: [Contract] Manifest v2 captures full build metadata and warns on webcompy_version mismatch

- **WHEN** a v2 manifest is emitted and loaded against a different `webcompy_version`
- **THEN** the manifest SHALL record `webcompy_version`, `pyodide_version`, `js_runtime_files`, package and wheel filenames, serving modes, `resource_allow_list`, `static_files`, `static_routes` as `PrebuildStaticRouteMeta` entries, `asset_hashes`, `prerendered_routes`, `has_404_html`, and `ssr_enabled`
- **AND** the mismatch SHALL log a warning without failing startup

#### Scenario: [Contract] O(1) startup rejects mismatched pyodide_version, base_url, or missing archives

- **WHEN** validation sees an unsupported `schema_version`, a mismatched `pyodide_version` or `base_url`, or a missing `public/_webcompy-app-package/` archive under `serve_assets=True`
- **THEN** `WebComPyException` SHALL be raised with a rebuild message, decided from manifest fields and file presence with no asset hashing or disk writes

#### Scenario: [Contract] Cold start performs zero filesystem writes and zero asset hashing

- **WHEN** serving initializes against a read-only prebuilt directory containing `.zip` or `.whl` archives
- **THEN** startup SHALL succeed with no new, modified, or removed files, no lockfile update, and no recomputed asset hashes

#### Scenario: [Contract] Pre-validated loading template eliminates per-request disk reads

- **WHEN** `loading_template_html` is populated in the manifest
- **THEN** SSR responses SHALL inject that template without reading files per request

#### Scenario: [Contract] Prebuilt serving emits runtime preload hints and #wc-manifest config

- **WHEN** a v2 manifest with `runtime_serving="local"` and `.zip` archives is served
- **THEN** generated HTML SHALL emit `modulepreload` hints matching `js_runtime_files` and configure `#wc-manifest` without `packages`

### Requirement: Prebuild pipeline v2 persists, validates, and serves per-worker dependencies [REQ-PREBUILD-007]

- **Boundary**: `contract`

`PrebuildManifest` (`schema_version=2`) SHALL preserve optional `worker_packages` and `worker_dep_archives`, omit each when empty, and reject unsafe archive filenames. Validation SHALL check each recorded archive's presence under `public/_webcompy-app-package/`, serving SHALL admit archives there outside main preloads, and `--emit-python` SHALL emit both fields when present.

#### Scenario: [Contract] Omitting empty worker dependency fields under schema_version 2

- **WHEN** `worker_packages` and `worker_dep_archives` are empty
- **THEN** serialization and `--emit-python` SHALL omit both fields while emitting `schema_version=2`

#### Scenario: [Contract] Validating worker_dep_archives safety and isolating from main preloads

- **WHEN** `worker_dep_archives` records `{"chart": "worker_chart_deps-0+sha.12345678.zip"}`
- **THEN** validation SHALL confirm `public/_webcompy-app-package/<filename>` exists from the manifest field, serving SHALL return it under `/_webcompy-app-package/`, and it SHALL appear in neither `extra_wheel_filenames` nor main preloads

#### Scenario: [Contract] Rejecting unsafe worker_dep_archives filenames

- **WHEN** a `worker_dep_archives` filename contains `/`, `\`, `..`, or invalid characters
- **THEN** parsing or validation SHALL raise `WebComPyException` rejecting the unsafe filename

## REMOVED Requirements

### Requirement: prebuild_app and webcompy prebuild SHALL materialize atomic prebuild directories
**Reason**: Replaced by the refreshed `REQ-PREBUILD-001` with a Boundary declaration, a single `api` boundary, and verified current behavior.
**Migration**: See `REQ-PREBUILD-001` in ADDED Requirements above.

### Requirement: Unified prerender depth SHALL control build-time HTML generation and runtime SSR gating
**Reason**: Replaced by the refreshed `REQ-PREBUILD-002` with a Boundary declaration, a single `contract` boundary, and verified current behavior.
**Migration**: See `REQ-PREBUILD-002` in ADDED Requirements above.

### Requirement: create_prebuilt_asgi_app SHALL serve prebuilt applications across CPython and Emscripten runtimes
**Reason**: Replaced by the refreshed `REQ-PREBUILD-003` with a Boundary declaration, a single `contract` boundary, and verified current behavior.
**Migration**: See `REQ-PREBUILD-003` in ADDED Requirements above.

### Requirement: --emit-python SHALL generate a standalone Python manifest module for VFS-constrained runtimes
**Reason**: Replaced by the refreshed `REQ-PREBUILD-004` with a Boundary declaration, a single `api` boundary, and verified current behavior.
**Migration**: See `REQ-PREBUILD-004` in ADDED Requirements above.

### Requirement: Prebuild pipeline SHALL persist, validate, and serve generated worker scripts
**Reason**: Replaced by the refreshed `REQ-PREBUILD-005` with a Boundary declaration, a single `contract` boundary, and verified current behavior.
**Migration**: See `REQ-PREBUILD-005` in ADDED Requirements above.

### Requirement: PrebuildManifest v2 validates compatibility in O(1) without writes or hashing
**Reason**: Replaced by the refreshed `REQ-PREBUILD-006` with a Boundary declaration, a single `contract` boundary, and verified current behavior.
**Migration**: See `REQ-PREBUILD-006` in ADDED Requirements above.

### Requirement: Prebuild pipeline v2 persists, validates, and serves per-worker dependencies cleanly
**Reason**: Replaced by the refreshed `REQ-PREBUILD-007` with a Boundary declaration, a single `contract` boundary, verified current behavior, and removal of the vague adverb from the title.
**Migration**: See `REQ-PREBUILD-007` in ADDED Requirements above.
