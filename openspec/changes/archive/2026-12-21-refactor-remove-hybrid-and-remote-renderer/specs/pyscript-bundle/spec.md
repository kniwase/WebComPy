# Delta Specification: pyscript-bundle

## REMOVED Requirements

### Requirement: The framework shall download the complete PyScript offline bundle
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: Generated HTML shall emit head preload hints for critical runtime and application assets
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

## ADDED Requirements

### Requirement: The framework shall download the PyScript offline bundle excluding MicroPython

When `runtime_serving="local"`, the framework SHALL download the PyScript offline bundle ZIP (`offline_{pyscript_version}.zip`) from `https://pyscript.net/releases/{pyscript_version}/offline_{pyscript_version}.zip`, extract all `.js` and `.css` files from the `pyscript/` directory within the archive, and place them in the runtime assets output directory. Files with `.map`, `.d.ts` extensions, the `micropython/` and `pyodide/` subdirectories, `service-worker.js`, `mini-coi-fd.js`, `xterm.css`, and `index.html` SHALL always be excluded.

#### Scenario: Downloading PyScript offline bundle for the first time

- **WHEN** `runtime_serving="local"` and no cached bundle exists in `modules_dir`
- **THEN** the framework SHALL download `offline_{pyscript_version}.zip` from pyscript.net
- **AND** extract all `.js` and `.css` files from the `pyscript/` directory (excluding `.map`, `.d.ts`, `micropython/`, `pyodide/`, `service-worker.js`, `mini-coi-fd.js`, `xterm.css`, and `index.html`)
- **AND** place the extracted files in `modules_dir/runtime-assets/{pyscript_version}/pyscript/`
- **AND** compute and store SHA256 hashes for each extracted file
- **AND** `micropython/micropython.mjs` and `micropython/micropython.wasm` SHALL NOT appear in `runtime_asset_files` or `dist/_webcompy-assets/{PYSCRIPT_VERSION}/`

#### Scenario: Using cached PyScript bundle on subsequent runs

- **WHEN** `runtime_serving="local"` and a cached bundle exists in `modules_dir/runtime-assets/{pyscript_version}/pyscript/`
- **THEN** the framework SHALL skip downloading the ZIP
- **AND** use the cached files directly while continuing to exclude any `micropython/` files on disk

### Requirement: Generated HTML shall emit head preload hints for Pyodide runtime and application assets

`webcompy_server._html.generate_html()` SHALL accept optional `runtime_asset_files` and inject `<link rel="modulepreload">` and `<link rel="preload">` hints into `<head>` ahead of `<script type="module" src=".../core.js">` so critical runtime and `/_webcompy-app-package/` assets fetch in parallel with matching credentials (`crossorigin="anonymous"` on `as="fetch"`):
`<head>` SHALL preload `core.js` (plus local `core-*` chunks, `pyodide.mjs`, `pyodide.asm.mjs`/`pyodide.asm.js`, `pyodide.asm.wasm`, and `python_stdlib.zip` when `runtime_serving="local"`) and all main `/_webcompy-app-package/` archive URLs (`extra_wheel_filenames` and `wheel_filename`).

#### Scenario: Local runtime mode emits modulepreload and fetch preload hints including core chunks
- **WHEN** `generate_html()` renders HTML with `runtime_serving="local"` and `runtime_asset_files` containing `core.js`, `core-7nKZylPm.js`, `pyodide/pyodide.mjs`, `pyodide/pyodide.asm.mjs`, `pyodide/pyodide.asm.wasm`, and `pyodide/python_stdlib.zip`
- **THEN** `<head>` SHALL include `<link rel="modulepreload">` hints for `{base_url}{runtime_prefix}/core.js`, `{base_url}{runtime_prefix}/core-7nKZylPm.js`, `{base_url}{runtime_prefix}/pyodide/pyodide.mjs`, and `{base_url}{runtime_prefix}/pyodide/pyodide.asm.mjs`
- **AND** `<head>` SHALL include `<link rel="preload" as="fetch" crossorigin="anonymous">` hints for `{base_url}{runtime_prefix}/pyodide/pyodide.asm.wasm`, `{base_url}{runtime_prefix}/pyodide/python_stdlib.zip`, and all configured `/_webcompy-app-package/` archive URLs

#### Scenario: Pyodide versions below 0.30 emit classic script preload for pyodide.asm.js
- **WHEN** `generate_html()` renders HTML with `runtime_serving="local"` and `runtime_asset_files` containing `pyodide/pyodide.asm.js` instead of `pyodide/pyodide.asm.mjs`
- **THEN** `<head>` SHALL emit `<link rel="preload" href=".../pyodide/pyodide.asm.js" as="script">`
- **AND** SHALL NOT emit a `modulepreload` link for `pyodide.asm.mjs`

#### Scenario: CDN runtime mode emits safe preload hints without guessing hashed CDN chunk names
- **WHEN** `generate_html()` renders HTML with `runtime_serving="cdn"`
- **THEN** `<head>` SHALL emit `<link rel="modulepreload">` for `{PYSCRIPT_BASE_URL}/core.js` and `<link rel="preload" as="fetch" crossorigin="anonymous">` for each configured `/_webcompy-app-package/` archive URL
- **AND** SHALL NOT fabricate hashed CDN core chunk filenames
