# Spec Delta

## MODIFIED Requirements

### Requirement: Production ASGI server shall emit immutable cache headers for content-hashed and version-tagged wheels

When `create_asgi_app()` serves application or framework package archives (`.whl` or `.zip`) from `/_webcompy-app-package/{filename:path}` or local WASM wheels from `/_webcompy-assets/packages/{filename:path}`, `mode="prod"` SHALL emit `Cache-Control: public, max-age=31536000, immutable`. In `mode="dev"`, `/_webcompy-app-package/*` SHALL retain `max-age=86400, must-revalidate` (split framework archive) and `no-cache` (app archive), and `/_webcompy-assets/packages/*` SHALL emit `max-age=86400, must-revalidate`.

#### Scenario: Production server marks app and framework wheels immutable
- **WHEN** `create_asgi_app()` is created with `mode="prod"`
- **AND** a client requests a built wheel or `.zip` package archive under `/_webcompy-app-package/`
- **THEN** the response status SHALL be `200`
- **AND** the `Cache-Control` header SHALL be `public, max-age=31536000, immutable`

#### Scenario: Production server marks local WASM wheels immutable
- **WHEN** `create_asgi_app()` is created with `mode="prod"` and `wasm_serving="local"`
- **AND** a client requests a WASM wheel under `/_webcompy-assets/packages/`
- **THEN** the response status SHALL be `200`
- **AND** the `Cache-Control` header SHALL be `public, max-age=31536000, immutable`

#### Scenario: Dev server preserves revalidating cache headers for WASM wheels
- **WHEN** `create_asgi_app()` is created with `mode="dev"` and `wasm_serving="local"`
- **AND** a client requests a WASM wheel under `/_webcompy-assets/packages/`
- **THEN** the response status SHALL be `200`
- **AND** the `Cache-Control` header SHALL be `max-age=86400, must-revalidate`

#### Scenario: Dev server preserves revalidating cache headers for split framework archive
- **WHEN** `create_asgi_app()` is created with `mode="dev"` and `wheel_mode="split"`
- **THEN** the framework `.zip` or `.whl` archive under `/_webcompy-app-package/` SHALL include `Cache-Control: max-age=86400, must-revalidate`
- **AND** the app `.zip` or `.whl` archive under `/_webcompy-app-package/` SHALL include `Cache-Control: no-cache`

## ADDED Requirements

### Requirement: Builds without external Pyodide packages shall boot via PyScript files zip extraction without micropip

When `pyodide_package_names` is empty, `resolve_build_artifacts()` SHALL emit `.zip` archive(s) (recording split extras in `extra_wheel_filenames`) and `generate_html()` SHALL omit `"packages"` and emit `"files"` extraction targets (distinct subdirectories plus `sys.path[:0]` bootstrap in `split` mode) so `micropip` is skipped. When external packages exist or a `.whl` filename is used, `.whl` and `"packages"` behavior SHALL be preserved.

#### Scenario: Bundled zero-external-dep build configures files without packages
- **WHEN** `resolve_build_artifacts()` and `generate_html()` run with `wheel_mode="bundled"` and empty `pyodide_package_names`
- **THEN** `_webcompy-app-package/` SHALL contain `{app_name}-0+sha.{hash8}.zip`
- **AND** `py-config` SHALL set `files` to `{"{base_url}_webcompy-app-package/{app_zip}": "./*"}` and SHALL NOT include `"packages"`
- **AND** PyScript SHALL execute the application without fetching or initializing `micropip`

#### Scenario: Split zero-external-dep build uses unique extraction directories and prepends sys.path
- **WHEN** `resolve_build_artifacts()` and `generate_html()` run with `wheel_mode="split"` and empty `pyodide_package_names`
- **THEN** `_webcompy-app-package/` SHALL contain `webcompy-0+sha.{hash8}.zip` and `{app_name}-0+sha.{hash8}.zip`, with the framework filename tracked in `extra_wheel_filenames`
- **AND** `py-config["files"]` SHALL map those archives to distinct `"./_wc_fw/*"` and `"./_wc_app/*"` destinations and omit `"packages"`
- **AND** the inline `<script type="py">` bootstrap SHALL prepend `"./_wc_app"` and `"./_wc_fw"` to `sys.path` before importing `{app_package_name}.app`

#### Scenario: External Pyodide dependencies preserve wheel and packages boot path
- **WHEN** `resolve_build_artifacts()` runs with non-empty `pyodide_package_names` (such as `"numpy"`)
- **THEN** the build SHALL emit PEP 427 `.whl` wheel(s) and `generate_html()` SHALL configure `py-config["packages"]` with the wheel URLs and external package entries
