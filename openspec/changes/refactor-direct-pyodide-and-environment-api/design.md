# Design: Direct Pyodide Cutover and Environment API Modernization

## Context

Change 2 delivered the standalone TypeScript runtime (`pre-paint.js`, `main.js`, `worker-entry.js`, and `manifest.json`). Change 3 removes PyScript completely and switches all application HTML emission, browser test harnesses, workers, lockfiles, prebuild manifests, and PWA precaching to direct Pyodide.

## Decisions

### 1. Deterministic `<head>` Ordering & `#wc-manifest` / `#wc-pre-paint`
- `webcompy_server/_html.py` and `elements/_head.py` emit standard HTML without executable inline `<script>` tags:
  1. `<style data-webcompy-dynamic="...">`
  2. `<script type="application/json" id="wc-pre-paint">`
  3. Synchronous `<script src="${base_url}_webcompy-runtime/pre-paint.<hash>.js"></script>` (no `defer`, `async`, or `type="module"`)
  4. `<link rel="stylesheet">` (plus `<link rel="modulepreload" href="${base_url}_webcompy-runtime/main.<hash>.js">`)
- Boot configuration, PWA registration, dev live-reload URL, and worker entries live in `<script type="application/json" id="wc-manifest">` (`WcManifestV2`), loaded by `<script type="module" src="${base_url}_webcompy-runtime/main.<hash>.js">`.

### 2. Pyodide `314.0.3` FFI Fixes & `pyodide.ffi` Consolidation
- Remove `ports/_browser/_pyscript.py` and migrate all `pyscript.*` references (including `packages/webcompy-testing/src/webcompy_testing/browser_runner/_runner.py:148`) to `pyodide.ffi` / `js`.
- Standardize `to_js_object(val)` (`pyodide.ffi.to_js(val, dict_converter=js.Object.fromEntries)`), `is_js_none(val)` (`val is None or val is pyodide.ffi.jsnull or val is js.undefined`), and `BrowserFFIPort.assign(target, source)` (`js.Object.assign(target, to_js_object(source))`).
- Apply the four verified Pyodide `314.0.3` fixes:
  1. `packages/webcompy/src/webcompy/ui/headless/_overlay_utils.py:276,283`: wrap `_on_keydown` with `create_proxy`, retain reference, call `removeEventListener` and `proxy.destroy()` on cleanup (`DestroyedProxyError` fix).
  2. `packages/webcompy/src/webcompy/ports/_browser/_history.py:63,66`: convert `self._serialize_state(state)` via `to_js_object()` before `history.pushState` / `replaceState` (`DataCloneError` fix).
  3. `packages/webcompy/src/webcompy/ports/_browser/_ffi.py:30-31` & `_custom_element.py:121`: make `BrowserFFIPort.to_js()` default to `to_js_object()` so `{"notify": proxy}` becomes a plain JS object rather than a JS `Map` (prevents `this.__webcompyBinding.notify === undefined`).
  4. `packages/webcompy/src/webcompy/ajax/_fetch.py:262,265`: replace `ffi_port.create_proxy(req_headers)` with `to_js_object(req_headers)` (the proxy is already destroyed in `finally:` on line 284; the bug is passing a Python dict proxy instead of a plain JS object as `fetch` headers).
- Clean up PyScript references from `packages/webcompy/src/webcompy/ports/_browser/_raw.pyi`.

### 3. 3-Value `ENVIRONMENT` API, Worker Host Detection & `./_wc_worker_deps`
- Update `utils/_environment.py` to expose `IS_EMSCRIPTEN`, `ENVIRONMENT: Final[Literal["browser-main", "browser-worker", "server"]]`, `IS_BROWSER`, `IS_BROWSER_MAIN`, `IS_WORKER`, `IS_SERVER`, and `is_live_client()`. Non-browser Emscripten (Node/Workerd SSR) maps to `IS_EMSCRIPTEN == True` and `IS_SERVER == True`.
- Apply `IS_BROWSER_MAIN` strictly across the 17 main-thread DOM modules (`app/_app.py`, `app/_render_context.py`, `app/styles.py`, `storage/_composable.py`, and 13 `ports/_browser/` modules) while preserving the 3-way branch in `aio/_aio.py:78` and 2-way branch in `ports/_browser/_globals.py:111`.
- In `worker/_runtime.py:run_worker()` (L623-642), when `globalThis.__webcompy_worker_host__` is defined, skip waiting for legacy `polyscript.xworker` `"wc_init"` messages, call `controlPort.start()`, register handlers, and send `{"type": "__webcompy_ready__"}`.
- In `worker-entry.ts`, prepend `./_wc_worker_deps` to `sys.path` when present before importing the worker entry module (`webcompy_cli/_workers.py:381-398`).

### 4. Custom Element Delegation Without Double Registration
- `packages/webcompy/src/webcompy/ports/_browser/_custom_element.py` (`ensure_defined()`) delegates class creation and registration to `globalThis.__webcompy_host__.defineCustomElement(name, observed_attributes, definition_key)` (relying on `this.__webcompyBinding.notify` set by `bind()`, falling back to `window.eval()` only when the host bridge is absent on plain PyScript pages).
- Because the TypeScript bridge already calls `customElements.define(name, BridgeClass)`, `_custom_element.py` MUST NOT call `registry.define(name, cls)` a second time when the bridge is used.

### 5. Browser Test Harness & `webcompy inspect pyexec` Migration
- `packages/webcompy-cli/src/webcompy_cli/_browser_test_harness.py` (L40, 261-334, 606-672, 778-944) constructs its own boot HTML and serves `webcompy inspect pyexec` (`_inspect_pyexec.py:145`).
- Migrate `_browser_test_harness.py` to emit `<script type="application/json" id="wc-manifest">` + `main.<hash>.js`, and exclude `_runtime/*.js` from VFS mounts in `browser_runner`.

### 6. Lockfile v3, Prebuild Schema v2, PWA Precache, SVG Fix, Ship Gate, and Profiling Key
- `LOCKFILE_VERSION = 3`: Drop `pyscript_version` (recording only the 5 Pyodide core files in `runtime_assets`, not wheel-bundled `_runtime/*.js`) and report an explicit migration message when loading `version == 2` in `_lockfile.py:163-164` (keeping `version == 1` / other legacy versions returning `None` to trigger regeneration).
- `PREBUILD_SCHEMA_VERSION = 2`: Replace `pyscript_version` with `pyodide_version` in `webcompy_server/_prebuild.py`, `_asgi.py`, and `webcompy_cli/_prebuild.py`, and retire `_wc_executor-<hash8>.py` generation in favor of `worker-entry.ts` (`role: "executor"`). When archiving Change 3 after Change 2, remove the transitional `schema_version = 1` requirement added by Change 2 (`PrebuildManifest stores optional JS runtime file map under schema version 1`).
- `packages/webcompy-cli/src/webcompy_cli/_pwa.py:32,305-321,433-474`: Update `RUNTIME_ASSET_PREFIX` to `get_runtime_asset_prefix(PYODIDE_VERSION)`, update `runtime_entry_urls()` to return absolute CDN URLs for the 5 Pyodide files (`get_pyodide_runtime_assets(pyodide_version)`) when `precache_runtime=True` in CDN mode, and update `precache_entries_for_artifacts()` so the 3 scope-relative `_webcompy-runtime/<name>.<hash>.js` bundles are precached under `precache="auto"` in both SSG (`dist_dir`) and dynamic (`dist_dir=None`) modes.
- `template/_parser.py`: Propagate `foreign_ns: Literal["svg", "math"] | None` in `_analyze_static_subtree()` so `<svg>` / `<math>` descendants (outside `<foreignObject>`) are not assigned `_StaticChildrenSpec`.
- Profiling key: Rename `"pyscript_ready"` -> `"runtime_ready"` in `app/_app.py:173-180`, `tests/test_profiling.py`, and `e2e/core/test_profiling.py`.
- Ship Gates: Verify Strict CSP header (`script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'`) E2E, plain `<script type="py">` smoke test (`import webcompy + app.run()`), and `docs_app` home Cold TTI `<= -15%` vs PyScript baseline with no SPA transition regression.

## Risks / Trade-offs

- **Breaking lockfile, prebuild, and profiling key changes**: Documented clearly in error messages (`LOCKFILE_VERSION = 3`, `PREBUILD_SCHEMA_VERSION = 2`) and updated across all unit and E2E tests in the same PR.
- **Plain PyScript fallback**: Keeps main-thread `import webcompy + app.run()` working on `<script type="py">` pages; `WorkerPoolExecutor` requires an explicit user script outside `webcompy_server`.
