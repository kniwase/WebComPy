## MODIFIED Requirements

### Requirement: prebuild_app and webcompy prebuild SHALL materialize atomic prebuild directories [REQ-PREBUILD-001]

- **Boundary**: `api`

`prebuild_app(app, build_config, *, output_dir=None, emit_python_path=None, embed_resources=True)` and `python -m webcompy prebuild` SHALL resolve artifacts once and atomically materialize `prebuild.json` (written last) beside a URL-mirrored `public/` tree. Relative `output_dir` SHALL resolve against the app package path, while CLI `--out` SHALL resolve against the current working directory.

#### Scenario: [API] Successful prebuild produces URL-mirrored public tree and gitignore

- **WHEN** `prebuild_app(app, build_config)` runs with `prerender="none"`
- **THEN** `<prebuilt_dir>/.gitignore` SHALL contain `"*\n"`, `prebuild.json` SHALL sit outside `public/`, and `public/` SHALL mirror URL paths (`_webcompy-app-package/`, `_webcompy-resource/`, hashed `_webcompy-ui/`, hashed `_webcompy-static/`, non-CSS static files, materialized static routes, and pre-rendered HTML when configured)

#### Scenario: [API] Dangerous target directory fails fast without deleting files

- **WHEN** `output_dir` resolves to `/`, the current working directory, the app package path, or an ancestor of either
- **THEN** `prebuild_app()` SHALL raise `WebComPyCliException` before creating or removing any files

#### Scenario: [API] Failed prebuild leaves existing prebuilt directory intact

- **WHEN** a valid `<prebuilt_dir>` exists and a later run fails during asset resolution or prerendering
- **THEN** the staging directory SHALL be removed and the existing `<prebuilt_dir>` SHALL remain untouched

### Requirement: create_prebuilt_asgi_app SHALL serve prebuilt applications across CPython and Emscripten runtimes [REQ-PREBUILD-003]

- **Boundary**: `contract`

`create_prebuilt_asgi_app(app, prebuilt=None, *, mounts=None, static_routes=None, server_plugins=(), root_app=None, serve_assets=True, resource_port=None, resources_dir=None)` SHALL serve `public/`, resolve `prebuilt=None` from `WEBCOMPY_PREBUILT_DIR`, and keep mounts, `server_plugins`, runtime static routes, and `/_webcompy-rpc` active regardless of `serve_assets` and `ssr_enabled`.

#### Scenario: [Contract] Serving prebuilt app serves pre-rendered routes without SSR and renders dynamic routes

- **WHEN** a manifest with `prerender_mode="static"` and `ssr_enabled=true` is served with `serve_assets=True`
- **THEN** a pre-rendered path such as `/about` SHALL return `200` from `public/about/index.html` without server rendering, and a non-prerendered path such as `/users/42` SHALL run dynamic SSR including SSR-set headers and cookies
- **AND** hashed UI/static CSS responses SHALL return `Cache-Control: public, max-age=31536000, immutable` while unlisted/unhashed CSS paths return `404`, and versioned resource requests SHALL return `immutable` only with a non-empty `v` query value (`public, max-age=3600` otherwise)

#### Scenario: [Contract] Pure API mode with serve_assets=False and ssr_enabled=False omits HTML catch-all

- **WHEN** `create_prebuilt_asgi_app(app, manifest, serve_assets=False)` serves a `prerender="all"` manifest (`ssr_enabled=false`)
- **THEN** mounts and `/_webcompy-rpc` SHALL respond normally, while `/` and framework asset paths SHALL return `404` with no asset or HTML catch-all registered

#### Scenario: [Contract] Emscripten runtime serves prebuilt assets and routes without spawning threads

- **WHEN** asset or page requests are handled while the Emscripten flag is true
- **THEN** responses SHALL be byte responses computed inline, with no file-streaming response and no thread offloading

#### Scenario: [Contract] Missing WEBCOMPY_PREBUILT_DIR fails fast when prebuilt=None

- **WHEN** `create_prebuilt_asgi_app(app)` is called with `prebuilt=None` and `WEBCOMPY_PREBUILT_DIR` is unset or empty
- **THEN** initialization SHALL raise `WebComPyException` before returning an ASGI app

### Requirement: PrebuildManifest v2 validates compatibility in O(1) without writes or hashing [REQ-PREBUILD-006]

- **Boundary**: `contract`

`webcompy_server` SHALL expose immutable `PrebuildManifest` (`PREBUILD_SCHEMA_VERSION=3`) recording `pyodide_version`, `js_runtime_files`, `ui_css_files`, `static_css_files`, and full build metadata, plus `load_prebuild_manifest()`. Loading and validation SHALL consult manifest fields and recorded file presence only, with zero hashing, writes, or network calls, warning without failing on a `webcompy_version` mismatch.

#### Scenario: [Contract] Manifest v2 captures full build metadata and warns on webcompy_version mismatch

- **WHEN** a v3 manifest is emitted and loaded against a different `webcompy_version`
- **THEN** the manifest SHALL record `webcompy_version`, `pyodide_version`, `js_runtime_files`, `ui_css_files`, `static_css_files`, package and wheel filenames, serving modes, `resource_allow_list`, `static_files` (non-CSS only), `static_routes` as `PrebuildStaticRouteMeta` entries, `prerendered_routes`, `has_404_html`, and `ssr_enabled`
- **AND** the mismatch SHALL log a warning without failing startup

#### Scenario: [Contract] O(1) startup rejects mismatched pyodide_version, base_url, or missing archives

- **WHEN** validation sees an unsupported `schema_version`, a mismatched `pyodide_version` or `base_url`, or a missing archive or recorded hashed CSS file under `public/` when `serve_assets=True`
- **THEN** `WebComPyException` SHALL be raised with a rebuild message, decided from manifest fields and file presence with no asset hashing or disk writes

#### Scenario: [Contract] Cold start performs zero filesystem writes and zero asset hashing

- **WHEN** serving initializes against a read-only prebuilt directory containing `.zip` or `.whl` archives
- **THEN** startup SHALL succeed with no new, modified, or removed files, no lockfile update, and no recomputed asset hashes

#### Scenario: [Contract] Pre-validated loading template eliminates per-request disk reads

- **WHEN** `loading_template_html` is populated in the manifest
- **THEN** SSR responses SHALL inject that template without reading files per request

#### Scenario: [Contract] Prebuilt serving emits runtime preload hints and #wc-manifest config

- **WHEN** a v3 manifest with `runtime_serving="local"` and `.zip` archives is served
- **THEN** generated HTML SHALL emit `modulepreload` hints matching `js_runtime_files` and configure `#wc-manifest` without `packages`
