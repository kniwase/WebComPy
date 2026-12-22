# Design: Single-File HTML Output Mode

## Context

With Change 2's zero-chunk TypeScript runtime (`pre-paint.js`, `main.js`, `worker-entry.js`) and Change 3's direct Pyodide boot config (`<script type="application/json" id="wc-manifest">`), all application-side assets except the CDN-hosted Pyodide runtime can be inlined into a single `index.html`.

## Decisions

### 1. Strict Configuration Validation (`config/_build_config.py`)
- Add `single_file: bool = False` to `WebComPyBuildConfig` in `packages/webcompy-cli/src/webcompy_cli/config/_build_config.py` (configured via `webcompy_config.py` and `webcompy generate --single-file`).
- Require `webcompy generate` with either no router or `hash` routing (`self.app.router is None or self.app.router_mode == "hash"` via `WebComPyApp.router` / `router_mode`, `packages/webcompy/src/webcompy/app/_app.py:87-89,287-294,311-322`, checked after `self.app = getattr(self.app_module, self.app_var)` in `_build_config.py:216`; note `_app.py:87-89` defaults `_router_mode` to `"history"` when `router is None`, so checking `router_mode == "hash"` alone would wrongly reject routerless single-page demos).
- After resolving defaults (matching `config/_build_config.py:161-163,217-246`), reject `single_file=True` if ANY of the following holds:
  - `standalone == True`
  - resolved `wasm_serving == "local"`
  - resolved `runtime_serving == "local"`
  - `pwa.enabled == True`
  - `self.app.router is not None and self.app.router_mode != "hash"`
- Return a clear validation error naming the conflicting option whenever `WebComPyBuildConfig` resolves `single_file=True` with an incompatible setting (both from `webcompy_config.py` and CLI overrides).
- Because `webcompy_config.py` is shared across CLI commands, when `webcompy start` or `webcompy prebuild` runs against a valid config with `single_file=True`, emit a warning explaining that `single_file` applies only to `webcompy generate` and proceed in normal serving/prebuild mode.

### 2. Inline Stylesheet Insertion and `@layer` Cascade Preservation (`_html.py:1340-1345`)
- In standard multi-file mode, `_html.py:1340-1345` asserts `index_css_link_html in html_output` and inserts `scoped_styles_html` immediately after the `<link>` tag to preserve CSS `@layer` precedence.
- In `single_file=True` mode, `index.css` is emitted inline as `<style data-webcompy-index-css>...</style>` instead of a `<link>` tag.
- Update `_html.py:1340-1345` so that when `single_file=True`, `scoped_styles_html` is inserted immediately after the closing `</style>` of `<style data-webcompy-index-css>...</style>`, avoiding `AssertionError` while keeping exact `@layer` cascade order.

### 3. Inline Assets (`loadAsset("inline:...")`), `file://` Fallback, and Blob Workers
- Embed app, framework, and worker zip archives as Base64 strings referenced via `inline:...` URIs in `#wc-manifest`; `pyodide-loader.ts`'s `loadAsset("inline:...")` decodes Base64 directly to `ArrayBuffer` with **zero relative `fetch()` calls**.
- When running under `file://` (`window.origin === "null"`), storage helpers degrade gracefully via `storage_unavailable` instead of crashing on `SecurityError`.
- When and **only** when `single_file=True`, `workerHost` launches workers from a single-bundle Blob URL derived from the inlined `worker-entry.js`. Standard `single_file=False` builds never emit Blob Workers, preserving full Strict CSP compliance.

### 4. Distinct Escaping for JSON, Executable JS, and `<style>`
- **JSON `<script type="application/json">` payloads** (`#wc-manifest`, matching `_pwa.py:515`): escape `</` as `<\/`. (Base64 payloads contain no `<`.)
- **Executable JS `<script>` payloads** (inline `pre-paint.js`, `main.js`, `worker-entry.js`): replace `</script` (case-insensitive) with `<\/script` rather than global `</` so `<` operators before regex literals (`</regex/`) are never corrupted.
- **`<style>` payloads** (inlined `index.css` and scoped styles): replace `</style` (case-insensitive) with `<\/style` so HTML raw-text parsing cannot close `<style>` early while CSS Syntax Level 3 string escaping preserves `/` semantics.

### 5. `static/` Files and Relative-URL `resources` Warning
- During `webcompy generate --single-file`, inspect whether the project has non-empty `static/` assets or relative-URL entries in `resources`.
- Emit a clear CLI warning explaining that `single_file=True` does not inline `static/` files or relative-URL resources and that they will not resolve when opening the HTML file standalone (e.g., over `file://`).

## Risks / Trade-offs

- **File size**: Inlining zip archives (Base64) and JS bundles increases HTML file size (~33% Base64 overhead on zips), which is acceptable for portable single-file distribution.
- **Strict CSP & CDN trade-off**: Because `single_file=True` uses inline `<script>`, Blob Workers, and CDN Pyodide, it is intentionally incompatible with Strict CSP and offline execution without network access.
