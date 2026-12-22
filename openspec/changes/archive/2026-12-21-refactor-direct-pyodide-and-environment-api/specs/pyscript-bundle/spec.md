# Delta Specification: pyscript-bundle

## REMOVED Requirements

### Requirement: The framework shall download the complete PyScript offline bundle
**Reason**: WebComPy now loads Pyodide directly via the TypeScript runtime (`main.js`) and no longer downloads or bundles PyScript.
**Migration**: Regenerate lockfiles to `LOCKFILE_VERSION = 3` and download direct Pyodide assets via `get_pyodide_runtime_assets()`.

### Requirement: The framework shall serve PyScript core bundle files at the correct paths
**Reason**: PyScript `core.js` and `core.css` are replaced by self-contained TypeScript runtime bundles served under `${base_url}_webcompy-runtime/`.
**Migration**: Serve hashed `pre-paint.<hash>.js`, `main.<hash>.js`, and `worker-entry.<hash>.js` from `_runtime/manifest.json`.

### Requirement: The HTML shall reference the local core.js with the correct path
**Reason**: `<script type="py">` and PyScript `core.js` tags are replaced by `<script type="application/json" id="wc-manifest">` and `main.<hash>.js`.
**Migration**: Use the direct-Pyodide `<head>` emitter in `webcompy_server/_html.py`.

### Requirement: The framework shall resolve version-appropriate Pyodide runtime asset filenames
**Reason**: PyScript-keyed runtime asset resolution is retired with `pyscript_version`.
**Migration**: Resolve the 5 Pyodide core files directly using `get_pyodide_runtime_assets(pyodide_version)` (retaining `< 0.30` / `0.30+` `pyodide.asm.{js,mjs}` handling) in `lockfile` / `ts-runtime`.

### Requirement: The ASGI server shall set versioned cache headers for local runtime assets
**Reason**: PyScript-versioned asset routes are retired in favor of content-hashed `${base_url}_webcompy-runtime/<name>.<hash>.js` and Pyodide-versioned `${base_url}_webcompy-assets/{pyodide_version}/pyodide/`.
**Migration**: Use immutable cache headers on the hashed TypeScript runtime and Pyodide asset routes.

### Requirement: Generated HTML shall emit head preload hints for critical runtime and application assets
**Reason**: PyScript-specific preload hints are replaced by direct-Pyodide `<link rel="modulepreload">` for `main.<hash>.js`.
**Migration**: Emit `<link rel="modulepreload" href="${base_url}_webcompy-runtime/main.<hash>.js">` from `webcompy_server/_html.py`.
