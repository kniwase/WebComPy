# Spec Delta

## ADDED Requirements

### Requirement: Generated HTML shall emit head preload hints for critical runtime and application assets

`webcompy_server._html.generate_html()` SHALL accept optional `runtime_asset_files` and inject `<link rel="modulepreload">` and `<link rel="preload">` hints into `<head>` ahead of `<script type="module" src=".../core.js">` so critical PyScript, Pyodide, and `/_webcompy-app-package/` assets fetch in parallel with matching credentials (`crossorigin="anonymous"` on `as="fetch"`).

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
