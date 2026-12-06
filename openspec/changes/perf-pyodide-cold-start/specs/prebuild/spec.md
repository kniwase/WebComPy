# Spec Delta

## MODIFIED Requirements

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
