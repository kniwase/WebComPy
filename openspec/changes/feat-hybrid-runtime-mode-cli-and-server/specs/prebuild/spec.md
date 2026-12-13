# Spec Delta

## ADDED Requirements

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
