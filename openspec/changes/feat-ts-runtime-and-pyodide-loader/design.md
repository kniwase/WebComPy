# Design: TypeScript Runtime Foundation and Direct Pyodide Loader

## Context

Change 1 removed the hybrid MicroPython renderer. Change 2 introduces the standalone TypeScript host runtime (`runtime/`) that will power direct Pyodide execution in Change 3. All three runtime bundles must be small, dependency-free at runtime, and individually self-contained (zero shared JS chunks) so they can be served directly, precached by a Service Worker, or inlined in single-file HTML builds.

Directory layout aligns with the architecture roadmap:
- `runtime/src/core/` (`pyodide-loader.ts`, `config-merge.ts`, `loading.ts`, `worker-host.ts`, `types.ts`)
- `runtime/src/workers/` (`worker-entry.ts`)
- `runtime/src/entries/` (`pre-paint.ts`, `main.ts`, `worker-entry.ts`)

## Decisions

### 1. Three-Pass Sequential Vite Build (`runtime/scripts/build.mjs`)
- Rollup 4 / Vite 6 rejects `inlineDynamicImports: true` when multiple entry points are configured in a single `vite.config.ts`, and otherwise splits shared modules into separate chunk files.
- Solution: Provide `runtime/scripts/build.mjs` that invokes Vite's programmatic `build()` API **three times sequentially**, one entry per pass, each with `rollupOptions.output.inlineDynamicImports = true`:
  1. `src/entries/pre-paint.ts` -> `pre-paint.js` (`format: "iife"`, zero external imports, synchronous `<head>` execution).
  2. `src/entries/main.ts` -> `main.js` (`format: "es"`, single-file ESM).
  3. `src/entries/worker-entry.ts` -> `worker-entry.js` (`format: "es"`, single-file ESM).
- After the three builds complete, `build.mjs` computes SHA-256 short hashes for each bundle and writes `packages/webcompy-server/src/webcompy_server/_runtime/manifest.json` mapping logical names (`pre-paint.js`, `main.js`, `worker-entry.js`) to hashed serving names (`pre-paint.<hash>.js`, `main.<hash>.js`, `worker-entry.<hash>.js`).
- Committing unhashed filenames alongside `manifest.json` avoids noisy file-rename churn in Git while enabling immutable cache-busted URLs in dev/SSG/PWA serving. Production wheels exclude `.js.map`.

### 2. PrePaintManifest Compact Schema (`#wc-pre-paint`)
- `pre-paint.ts` reads `<script type="application/json" id="wc-pre-paint">` using the compact array schema `PrePaintEntry[]`:
  - `i`: `number` — dynamic `<style data-webcompy-dynamic="{i}">` index
  - `k`: `string` — storage/cookie key
  - `s`: `"cookie" | "local_storage" | "session_storage"` — persistence source
  - `ci`: `boolean` — case-insensitive match flag
  - `v`: `[string, string][]` — `[match_value, css_text]` pairs
- Executes synchronously before first paint (never `defer` / `async` / `type="module"`) to apply matching variant CSS to `<style data-webcompy-dynamic="{i}">.textContent` and prevent FOUC/theme flash.

### 3. `LoadingController` DOM & Accessibility Contract
- Matches the verified behavior from `_mpy_renderer/_loading.py:394` and the 5 standard stage messages from `_html.py:306-312` (`runtime_prepare`, `runtime_download`, `packages`, `runtime_ready`, `app_start`):
  - `showError(message)`: updates error text and removes `aria-hidden` from **`[data-wc-substatus]`** (NOT `#webcompy-loading`) so assistive technologies announce the failure without un-hiding decorative containers.
  - Reload button binding: clicking `[data-wc-reload]` invokes `window.location.reload()`.
  - Completion observer: attaches a `MutationObserver` watching `data-wc-complete` on `#webcompy-loading` to transition out and tear down the overlay cleanly once Python signals readiness.

### 4. `defineCustomElement` Host Bridge Contract (No `window.eval()`)
- Exposed on `globalThis.__webcompy_host__.defineCustomElement(name, observedAttrs, definitionKey, callback)` to replace `window.eval()` in `packages/webcompy/src/webcompy/ports/_browser/_custom_element.py:15-35,76-90`:
  - Checks `const existing = customElements.get(name)` first.
  - If `existing` is defined:
    - If `existing.webcompyDefinitionKey === definitionKey`, return `existing` idempotently without re-registering.
    - Otherwise throw an `Error` describing the conflicting custom element definition key.
  - Creates a `class WebComPyBridgeElement extends HTMLElement` with:
    - Static `observedAttributes` set from `observedAttrs`.
    - Static `webcompyDefinitionKey = definitionKey`.
    - Lifecycle dispatch using integer codes (`1`: connected, `2`: disconnected, `3`: attributeChanged) preferring `this.__webcompyBinding.notify(...)` when present on the element (preserving `_custom_element.py:28-30,109-121` binding semantics) and falling back to the optional registration `callback` otherwise.
  - Calls `customElements.define(name, WebComPyBridgeElement)` and returns the class so Python callers never call `customElements.define()` a second time.

### 5. `PrebuildManifest` Compatibility
- Add optional `js_runtime_files: Mapping[str, str] = field(default_factory=dict)` to `PrebuildManifest` while keeping `PREBUILD_SCHEMA_VERSION = 1`. In `PrebuildManifest.__post_init__`, wrap `self.js_runtime_files` with `MappingProxyType(dict(self.js_runtime_files))` to match the existing immutable mapping pattern in `packages/webcompy-server/src/webcompy_server/_prebuild.py:358-368`. Existing manifests without `js_runtime_files` deserialize cleanly.

## Risks / Trade-offs

- **Node.js build dependency for runtime edits**: Contributors modifying `runtime/src/**/*.ts` need Node.js 24 (`npm ci`) to run `npm run build`, while pure Python contributors and end users consume the committed artifacts under `packages/webcompy-server/src/webcompy_server/_runtime/` without requiring Node.js.
- **CI drift check**: CI (`runtime-check`) verifies that committed `_runtime/` files and `manifest.json` match the output of `runtime/scripts/build.mjs`, and `scripts/verify_built_distributions.py` checks wheel inclusion and SHA-256 parity.
