# Delta Specification: prebuild

## REMOVED Requirements

### Requirement: PrebuildManifest stores optional JS runtime file map under schema version 1
**Reason**: Transitional requirement from Change 2; `PREBUILD_SCHEMA_VERSION` is bumped to `2` in Change 3 while preserving immutable `js_runtime_files`.
**Migration**: Use `schema_version = 2` with `pyodide_version` and immutable `js_runtime_files`.

### Requirement: PrebuildManifest SHALL validate compatibility in O(1) without filesystem writes or hashing
**Reason**: Superseded by `PREBUILD_SCHEMA_VERSION = 2` using `pyodide_version` instead of `pyscript_version`.
**Migration**: Validate `schema_version = 2`, `pyodide_version`, and `js_runtime_files`.

### Requirement: Prebuild pipeline shall persist, validate, and serve per-worker dependencies cleanly
**Reason**: Superseded by `PREBUILD_SCHEMA_VERSION = 2` per-worker dependency persistence wording.
**Migration**: Omit empty `worker_packages` / `worker_dep_archives` while emitting `schema_version = 2`.

## MODIFIED Requirements

### Requirement: Prebuild pipeline SHALL persist, validate, and serve generated worker scripts
`PrebuildManifest` (`schema_version = 2`) SHALL preserve optional `worker_scripts: Mapping[str, str]` (omitted from `to_dict()` when empty and rejecting invalid paths). `prebuild_app()` SHALL materialize `public/_webcompy-worker/` and emit `worker_scripts` in `--emit-python`. `validate_prebuild_manifest()` SHALL check script presence in O(1), and `create_prebuilt_asgi_app()` SHALL serve scripts via `_file_response()` and forward `worker_scripts` to `generate_html()`.

#### Scenario: Backward-compatible PrebuildManifest serialization for worker_scripts
- **WHEN** `PrebuildManifest.from_dict()` parses a `schema_version == 2` manifest without a `"worker_scripts"` key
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

## ADDED Requirements

### Requirement: PrebuildManifest v2 validates compatibility in O(1) without writes or hashing
`webcompy_server` SHALL expose immutable `PrebuildManifest` (`PREBUILD_SCHEMA_VERSION = 2`), `PrebuildStaticRouteMeta`, and `load_prebuild_manifest()`, recording `pyodide_version` (replacing `pyscript_version`), immutable `js_runtime_files`, and full build metadata (`.whl`/`.zip`, omitting `_wc_executor-<hash8>.py`). Startup validation SHALL do zero hashing, writes, network calls, or `sys.exit()`, warning on `webcompy_version` mismatch.

#### Scenario: Manifest v2 captures full build metadata and warns on webcompy_version mismatch
- **WHEN** `webcompy prebuild` emits a v2 manifest and `load_prebuild_manifest()` validates it against a different `webcompy_version`
- **THEN** the manifest SHALL contain `webcompy_version`, `pyodide_version`, `js_runtime_files`, `app_package_name`, `app_version`, `base_url`, `wheel_mode`, `wheel_filename`, `fw_wheel_filename`, `extra_wheel_filenames`, `pyodide_package_names`, `wasm_serving`, `wasm_asset_files`, `runtime_serving`, `runtime_asset_files`, `lockfile_url`, `resource_allow_list`, `resource_version`, `static_files`, `static_routes`, `asset_hashes`, `pwa_enabled`, `loading_template_html`, `prerender_mode`, `prerendered_routes`, `has_404_html`, and `ssr_enabled`, omitting `_wc_executor-<hash8>.py`
- **AND** a `webcompy_version` mismatch SHALL log a warning without failing startup

#### Scenario: O(1) startup rejects mismatched pyodide_version, base_url, or missing archives
- **WHEN** `create_prebuilt_asgi_app()` or `load_prebuild_manifest()` validates a manifest with unsupported `schema_version`, mismatched `pyodide_version` or `base_url`, or missing `public/_webcompy-app-package/` archives when `serve_assets=True`
- **THEN** `WebComPyException` SHALL be raised with an actionable rebuild message without hashing assets or writing to disk

#### Scenario: Cold start performs zero filesystem writes and zero asset hashing
- **WHEN** `create_prebuilt_asgi_app(app, prebuilt_dir)` initializes against a read-only prebuild directory containing `.zip` or `.whl` browser archives
- **THEN** it SHALL succeed without creating `.webcompy_modules/`, updating `webcompy-lock.json`, walking ancestor directories for `pyproject.toml`, importing `webcompy_cli`, or recomputing asset hashes

#### Scenario: Pre-validated loading template eliminates per-request disk reads
- **WHEN** `loading_template_html` is populated in `PrebuildManifest`
- **THEN** SSR requests SHALL inject that template without reading from the filesystem per request

#### Scenario: Prebuilt serving emits runtime preload hints and #wc-manifest config
- **WHEN** `create_prebuilt_asgi_app()` serves a v2 prebuilt manifest with `runtime_serving="local"` and `.zip` archives
- **THEN** `generate_html()` SHALL emit `<head>` `modulepreload` hints matching `manifest.js_runtime_files` and configure `#wc-manifest` without `packages`

### Requirement: Prebuild pipeline v2 persists, validates, and serves per-worker dependencies cleanly
`PrebuildManifest` (`schema_version = 2`) SHALL preserve optional `worker_packages` and `worker_dep_archives` (omitted when empty), verify safe filenames and O(1) archive existence, admit `worker_dep_archives` to `allowed_wheels` outside `extra_wheel_filenames` / main preloads, emit them in `--emit-python`, and forward worker configs to `generate_html()`.

#### Scenario: Omitting empty worker dependency fields under schema_version 2
- **WHEN** an application has empty `worker_packages` and `worker_dep_archives`
- **THEN** `PrebuildManifest.to_dict()` and `--emit-python` SHALL omit both fields while emitting `schema_version = 2`

#### Scenario: Validating worker_dep_archives safety and isolating from main preloads
- **WHEN** `worker_dep_archives` contains `{"chart": "worker_chart_deps-0+sha.12345678.zip"}`
- **THEN** `validate_prebuild_manifest()` SHALL confirm `public/_webcompy-app-package/{filename}` exists in O(1) and `create_prebuilt_asgi_app()` SHALL serve it via `_webcompy-app-package/` while keeping it out of `extra_wheel_filenames` and main preloads

#### Scenario: Rejecting unsafe worker_dep_archives filenames
- **WHEN** `PrebuildManifest.from_dict()` or `validate_prebuild_manifest()` inspects a `worker_dep_archives` entry containing `/`, `\`, `..`, or invalid characters
- **THEN** validation SHALL raise a manifest error rejecting the unsafe path
