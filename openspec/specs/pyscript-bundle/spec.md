# PyScript Bundle

## Purpose

When serving PyScript runtime assets locally (standalone mode or `runtime_serving="local"`), all transitive dependencies of `core.js` must be available for PyScript to initialize correctly. This capability ensures the complete PyScript offline bundle is downloaded, cached, and served so that relative `import()` calls in the browser resolve successfully.

## Requirements

### Requirement: The framework shall download the complete PyScript offline bundle

When `runtime_serving="local"`, the framework SHALL download the PyScript offline bundle ZIP (`offline_{pyscript_version}.zip`) from `https://pyscript.net/releases/{pyscript_version}/offline_{pyscript_version}.zip`, extract all `.js` and `.css` files from the `pyscript/` directory within the archive, and place them in the runtime assets output directory. Files with `.map`, `.d.ts` extensions, the `pyodide/` subdirectory, `service-worker.js`, `mini-coi-fd.js`, `xterm.css`, and `index.html` SHALL always be excluded. When `include_micropython=False` (`runtime_mode="pyodide"`, default), the `micropython/` subdirectory SHALL also be excluded from the returned runtime asset set. When `include_micropython=True` (`runtime_mode="micropython-worker"`), `micropython/micropython.mjs` and `micropython/micropython.wasm` SHALL be extracted from `offline/pyscript/micropython/` into `modules_dir/runtime-assets/{pyscript_version}/pyscript/micropython/`, backfilling any existing cache that previously extracted only top-level `pyscript/*.js` and `*.css` files, and their SHA-256 hashes SHALL be computed, served under `/_webcompy-assets/{PYSCRIPT_VERSION}/micropython/`, and verified in `webcompy-lock.json`.

#### Scenario: Downloading PyScript offline bundle for the first time

- **WHEN** `runtime_serving="local"` and `runtime_mode="pyodide"` (default) and no cached bundle exists in `modules_dir`
- **THEN** the framework SHALL download `offline_{pyscript_version}.zip` from pyscript.net
- **AND** extract all `.js` and `.css` files from the `pyscript/` directory (excluding `.map`, `.d.ts`, `micropython/`, `pyodide/`, `service-worker.js`, `mini-coi-fd.js`, `xterm.css`, and `index.html`)
- **AND** place the extracted files in `modules_dir/runtime-assets/{pyscript_version}/pyscript/`
- **AND** compute and store SHA256 hashes for each extracted file
- **AND** `micropython/micropython.mjs` and `micropython/micropython.wasm` SHALL NOT appear in `runtime_asset_files` or `dist/_webcompy-assets/{PYSCRIPT_VERSION}/`

#### Scenario: Using cached PyScript bundle on subsequent runs

- **WHEN** `runtime_serving="local"` and `runtime_mode="pyodide"` and a cached bundle exists in `modules_dir/runtime-assets/{pyscript_version}/pyscript/`
- **THEN** the framework SHALL skip downloading the ZIP
- **AND** use the cached files directly while continuing to exclude any `micropython/` files on disk

#### Scenario: Hybrid micropython-worker mode extracts and caches micropython.mjs and micropython.wasm

- **WHEN** `runtime_serving="local"` and `runtime_mode="micropython-worker"` (even if `modules_dir/runtime-assets/{pyscript_version}/pyscript/` was previously populated in `pyodide` mode without `micropython/`)
- **THEN** `download_runtime_assets(..., include_micropython=True)` SHALL extract `micropython/micropython.mjs` and `micropython/micropython.wasm` alongside PyScript core and Pyodide worker runtime assets
- **AND** both files SHALL be served under `/_webcompy-assets/{PYSCRIPT_VERSION}/micropython/` and verified in `webcompy-lock.json`

### Requirement: The framework shall serve PyScript core bundle files at the correct paths

All PyScript core bundle files SHALL be served from the versioned `_webcompy-assets/{PYSCRIPT_VERSION}/` path prefix (SSG) or `/_webcompy-assets/{PYSCRIPT_VERSION}/` URL prefix (dev/prod ASGI server), preserving the flat directory structure so that relative `import()` paths within the bundle resolve correctly.

#### Scenario: SSG output includes all PyScript core bundle files

- **WHEN** `generate_static_site()` is called with `runtime_serving="local"`
- **THEN** all PyScript core bundle `.js` and `.css` files SHALL be placed in `dist/_webcompy-assets/{PYSCRIPT_VERSION}/`
- **AND** `dist/_webcompy-assets/{PYSCRIPT_VERSION}/core.js` and the hashed core module chunk imported by `core.js` (for example `core-7nKZylPm.js` in PyScript `2026.7.3`) SHALL both exist
- **AND** relative imports from `core.js` to that hashed core module chunk SHALL resolve correctly
- **AND** unversioned `dist/_webcompy-assets/core.js` SHALL NOT exist

#### Scenario: Dev server serves all PyScript core bundle files

- **WHEN** `create_asgi_app()` is called with `runtime_serving="local"`
- **THEN** all PyScript core bundle `.js` and `.css` files SHALL be served at `/_webcompy-assets/{PYSCRIPT_VERSION}/{filename}`
- **AND** requesting `/_webcompy-assets/{PYSCRIPT_VERSION}/<core-chunk>.js` imported by `core.js` SHALL return HTTP 200 with the correct content

### Requirement: The HTML shall reference the local core.js with the correct path

The generated HTML SHALL reference local runtime assets under `{base_url}_webcompy-assets/{PYSCRIPT_VERSION}/` when `runtime_serving="local"` (default `base_url="/"` yields `/_webcompy-assets/{PYSCRIPT_VERSION}/...`). This keeps HTML entry references atomic with the pinned PyScript and Pyodide version across deployments.

#### Scenario: HTML references local core.js

- **WHEN** `runtime_serving="local"` and HTML is generated
- **THEN** the `<script type="module">` tag SHALL reference `{base_url}_webcompy-assets/{PYSCRIPT_VERSION}/core.js`
- **AND** the `<link rel="stylesheet">` tag SHALL reference `{base_url}_webcompy-assets/{PYSCRIPT_VERSION}/core.css`
- **AND** `py-config` SHALL set `interpreter` to `{base_url}_webcompy-assets/{PYSCRIPT_VERSION}/pyodide/pyodide.mjs` and `lockFileURL` to `{base_url}_webcompy-assets/{PYSCRIPT_VERSION}/pyodide/pyodide-lock.json`

### Requirement: The framework shall resolve version-appropriate Pyodide runtime asset filenames

When downloading, caching, serving locally, or recording Pyodide runtime assets in `webcompy-lock.json`, the framework SHALL select the runtime entry script filename according to the target Pyodide version alongside `pyodide.mjs`, `pyodide.asm.wasm`, `python_stdlib.zip`, and `pyodide-lock.json`. Pyodide versions `< 0.30` (such as `0.29.3`) SHALL resolve `pyodide.asm.js`. Pyodide versions `>= 0.30` (including `314.x` releases such as `314.0.3`) SHALL resolve `pyodide.asm.mjs`. Both `.js` and `.mjs` runtime assets SHALL be served with a JavaScript media type when served locally.

#### Scenario: Pyodide 314.0.3 resolves pyodide.asm.mjs

- **WHEN** local runtime assets are downloaded or recorded in a lockfile for Pyodide `314.0.3`
- **THEN** the resolved asset set SHALL include `pyodide.asm.mjs` alongside `pyodide.mjs`, `pyodide.asm.wasm`, `python_stdlib.zip`, and `pyodide-lock.json`
- **AND** `pyodide.asm.js` SHALL NOT be requested or included

#### Scenario: Pyodide 0.29.3 retains pyodide.asm.js

- **WHEN** local runtime assets are downloaded or recorded in a lockfile for Pyodide `0.29.3` (for example during a version-bump sweep against `2026.3.1`)
- **THEN** the resolved asset set SHALL include `pyodide.asm.js` alongside `pyodide.mjs`, `pyodide.asm.wasm`, `python_stdlib.zip`, and `pyodide-lock.json`
- **AND** `pyodide.asm.mjs` SHALL NOT be requested or included

### Requirement: The ASGI server shall set versioned cache headers for local runtime assets

When `create_asgi_app()` serves local runtime assets from `/_webcompy-assets/{PYSCRIPT_VERSION}/{filename:path}`, responses in production mode (`mode="prod"`) SHALL include `Cache-Control: public, max-age=31536000, immutable`, and responses in development mode (`mode="dev"`) SHALL include `Cache-Control: max-age=86400, must-revalidate`. Requests to unversioned `/_webcompy-assets/core.js` or a mismatched runtime version SHALL NOT be served as runtime assets.

#### Scenario: Production server sets immutable Cache-Control header on runtime assets

- **WHEN** `create_asgi_app()` is created with `mode="prod"` and `runtime_serving="local"`
- **AND** a client requests `GET /_webcompy-assets/{PYSCRIPT_VERSION}/core.js`
- **THEN** the response status SHALL be `200`
- **AND** the `Cache-Control` header SHALL be `public, max-age=31536000, immutable`

#### Scenario: Dev server sets revalidating Cache-Control header on runtime assets

- **WHEN** `create_asgi_app()` is created with `mode="dev"` and `runtime_serving="local"`
- **AND** a client requests `GET /_webcompy-assets/{PYSCRIPT_VERSION}/core.js`
- **THEN** the response status SHALL be `200`
- **AND** the `Cache-Control` header SHALL be `max-age=86400, must-revalidate`

#### Scenario: Unversioned or mismatched runtime asset URL is rejected

- **WHEN** `create_asgi_app()` is created with `runtime_serving="local"`
- **AND** a client requests `GET /_webcompy-assets/core.js` or `GET /_webcompy-assets/2026.3.1/core.js` (when `PYSCRIPT_VERSION` is `2026.7.3`)
- **THEN** the runtime asset route SHALL NOT match and SHALL NOT return JavaScript asset content

### Requirement: Generated HTML shall emit head preload hints for critical runtime and application assets

`webcompy_server._html.generate_html()` SHALL accept optional `runtime_asset_files` and `runtime_mode` and inject `<link rel="modulepreload">` and `<link rel="preload">` hints into `<head>` ahead of `<script type="module" src=".../core.js">` so critical Phase 1 runtime and `/_webcompy-app-package/` assets fetch in parallel with matching credentials (`crossorigin="anonymous"` on `as="fetch"`):
- In `runtime_mode="pyodide"` (default), `<head>` SHALL preload `core.js` (plus local `core-*` chunks, `pyodide.mjs`, `pyodide.asm.mjs`/`pyodide.asm.js`, `pyodide.asm.wasm`, and `python_stdlib.zip` when `runtime_serving="local"`) and all main `/_webcompy-app-package/` archive URLs (`extra_wheel_filenames` and `wheel_filename`).
- In `runtime_mode="micropython-worker"`, `<head>` SHALL preload only the critical Phase 1 MicroPython assets—`core.js` and `{base_url}_webcompy-app-package/{mpy_wheel_filename}` (`preload` `as="fetch" crossorigin="anonymous"`), plus local `core-*`/`mpy-*` chunks, `micropython/micropython.mjs` (`modulepreload`), and `micropython/micropython.wasm` (`preload` `as="fetch" crossorigin="anonymous"`) when `runtime_serving="local"`—and SHALL NOT fabricate `{PYSCRIPT_BASE_URL}/micropython/*` URLs in `"cdn"` mode or preload `pyodide.asm.wasm`, `python_stdlib.zip`, or the App Worker's `{app}-*` archive in `<head>` so Phase 1 bandwidth and console health are preserved.

#### Scenario: Local runtime mode emits modulepreload and fetch preload hints including core chunks
- **WHEN** `generate_html()` renders HTML with `runtime_mode="pyodide"`, `runtime_serving="local"`, and `runtime_asset_files` containing `core.js`, `core-7nKZylPm.js`, `pyodide/pyodide.mjs`, `pyodide/pyodide.asm.mjs`, `pyodide/pyodide.asm.wasm`, and `pyodide/python_stdlib.zip`
- **THEN** `<head>` SHALL include `<link rel="modulepreload">` hints for `{base_url}{runtime_prefix}/core.js`, `{base_url}{runtime_prefix}/core-7nKZylPm.js`, `{base_url}{runtime_prefix}/pyodide/pyodide.mjs`, and `{base_url}{runtime_prefix}/pyodide/pyodide.asm.mjs`
- **AND** `<head>` SHALL include `<link rel="preload" as="fetch" crossorigin="anonymous">` hints for `{base_url}{runtime_prefix}/pyodide/pyodide.asm.wasm`, `{base_url}{runtime_prefix}/pyodide/python_stdlib.zip`, and all configured `/_webcompy-app-package/` archive URLs

#### Scenario: Pyodide versions below 0.30 emit classic script preload for pyodide.asm.js
- **WHEN** `generate_html()` renders HTML with `runtime_mode="pyodide"`, `runtime_serving="local"`, and `runtime_asset_files` containing `pyodide/pyodide.asm.js` instead of `pyodide/pyodide.asm.mjs`
- **THEN** `<head>` SHALL emit `<link rel="preload" href=".../pyodide/pyodide.asm.js" as="script">`
- **AND** SHALL NOT emit a `modulepreload` link for `pyodide.asm.mjs`

#### Scenario: CDN runtime mode emits safe preload hints without guessing hashed CDN chunk names
- **WHEN** `generate_html()` renders HTML with `runtime_mode="pyodide"` and `runtime_serving="cdn"`
- **THEN** `<head>` SHALL emit `<link rel="modulepreload">` for `{PYSCRIPT_BASE_URL}/core.js` and `<link rel="preload" as="fetch" crossorigin="anonymous">` for each configured `/_webcompy-app-package/` archive URL
- **AND** SHALL NOT fabricate hashed CDN core chunk filenames

#### Scenario: Hybrid micropython-worker mode preloads only Phase 1 MicroPython and renderer zip assets
- **WHEN** `generate_html()` renders HTML with `runtime_mode="micropython-worker"` and `mpy_wheel_filename="webcompy_mpy-0+sha.12345678.zip"`
- **THEN** in `"local"` mode (with `core-7nKZylPm.js`, `mpy-BC-zLHrK.js`, `micropython/micropython.mjs`, and `micropython/micropython.wasm` in `runtime_asset_files`), `<head>` SHALL emit `modulepreload` links for `core.js`, `core-7nKZylPm.js`, `mpy-BC-zLHrK.js`, and `micropython/micropython.mjs`, and `preload` (`as="fetch" crossorigin="anonymous"`) links for `micropython/micropython.wasm` and `{base_url}_webcompy-app-package/webcompy_mpy-0+sha.12345678.zip`
- **AND** in `"cdn"` mode, `<head>` SHALL emit `modulepreload` for `{PYSCRIPT_BASE_URL}/core.js` and `preload` (`as="fetch" crossorigin="anonymous"`) for `{base_url}_webcompy-app-package/webcompy_mpy-0+sha.12345678.zip` without fabricating `{PYSCRIPT_BASE_URL}/micropython/*` URLs
- **AND** `<head>` SHALL NOT emit preload links for `pyodide.asm.wasm`, `python_stdlib.zip`, or the App Worker `{app}-*` archive
