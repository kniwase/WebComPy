# Proposal: Direct Pyodide Cutover and Environment API Modernization

## Why

With hybrid mode removed (Change 1) and the TypeScript host runtime built and verified (Change 2), WebComPy can now retire PyScript completely and cut over to direct Pyodide loading. Removing PyScript eliminates an unnecessary abstraction layer, resolves four verified Pyodide `314.0.3` FFI proxy/conversion bugs observed in Chromium probes, removes `window.eval()` from custom element registration, simplifies lockfiles and PWA precaching, and unifies browser/worker/server-Emscripten environment detection.

## What Changes

- **Cut over HTML emission and `<head>` ordering (Strict CSP)**: Replace `<script type="py">` and inline loading/pre-paint/PWA/dev-reload `<script>` blocks with `<script type="application/json" id="wc-pre-paint">`, `<script type="application/json" id="wc-manifest">`, synchronous `pre-paint.<hash>.js`, `<link rel="modulepreload" href="...main.<hash>.js">`, and `main.<hash>.js`. Strict `<head>` ordering: (1) `<style data-webcompy-dynamic="...">`, (2) `#wc-pre-paint`, (3) synchronous `pre-paint.<hash>.js` (no `defer`/`async`/`type="module"`), (4) `<link rel="stylesheet">`.
- **Migrate Browser Test Harness and Runner**: Update `packages/webcompy-cli/src/webcompy_cli/_browser_test_harness.py` (including `webcompy inspect pyexec` via `_inspect_pyexec.py:145`) to emit direct-Pyodide boot HTML (`#wc-manifest` + `main.<hash>.js`) instead of PyScript, and migrate `packages/webcompy-testing/src/webcompy_testing/browser_runner/_runner.py:148` from `importlib.import_module("pyscript").ffi` to `pyodide.ffi`.
- **Environment API & Pyodide `314.0.3` FFI safety**: Replace `ENVIRONMENT: Literal["pyscript", "other"]` with 3-value `ENVIRONMENT: Literal["browser-main", "browser-worker", "server"]` (preserving `IS_EMSCRIPTEN` and adding `IS_BROWSER`, `IS_BROWSER_MAIN`, `IS_WORKER`, `IS_SERVER`, `is_live_client()`), apply `IS_BROWSER_MAIN` across all 17 main-thread DOM files, detect workers via `globalThis.__webcompy_worker_host__` (skipping legacy `"wc_init"` wait in `run_worker()`), apply all four verified Pyodide `314.0.3` FFI fixes (`_overlay_utils.py`, `_history.py`, `_ffi.py`/`_custom_element.py`, `_fetch.py`), fix SVG/MathML static subtree analysis (`template/_parser.py`), and clean up `packages/webcompy/src/webcompy/ports/_browser/_raw.pyi`.
- **Worker isolated deps & eval-free custom elements**: Prepend `./_wc_worker_deps` to `sys.path` inside `worker-entry.ts` before importing the worker module, and delegate custom element registration in `_custom_element.py` to `globalThis.__webcompy_host__.defineCustomElement(...)` (falling back to `window.eval()` only on uninjected plain PyScript pages) without calling `customElements.define()` a second time.
- **Lockfile v3, Prebuild Schema v2, PWA precache, and profiling rename**:
  - Bump `LOCKFILE_VERSION = 3` (dropping `pyscript_version`) with an explicit error on v2 lockfiles instructing regeneration.
  - Bump `PREBUILD_SCHEMA_VERSION = 2` and rename `pyscript_version` to `pyodide_version` on `PrebuildManifest` (superseding Change 2's transitional `schema_version = 1` `js_runtime_files` requirement).
  - Update `packages/webcompy-cli/src/webcompy_cli/_pwa.py:32,305-321,433-474` (`RUNTIME_ASSET_PREFIX`, `runtime_entry_urls()` returning the 5 CDN Pyodide URLs, and `precache_entries_for_artifacts()` precaching the 3 scope-relative `_webcompy-runtime/<name>.<hash>.js` bundles under `precache="auto"`).
  - Rename profiling mark `"pyscript_ready"` to `"runtime_ready"`.
- **Retire `pyscript-bundle` canonical spec & sync dependent specs**: Mark `retire_capabilities: true` in `.openspec.yaml`, remove all 6 canonical requirements in `openspec/specs/pyscript-bundle/spec.md`, and include delta specs for `overview`, `architecture`, `template-engine`, `browser-api`, `browser-test-harness`, `custom-element-components`, `loading-screen`, `lockfile`, `prebuild`, `pwa`, and `ts-runtime`.

## Non-goals

- Do not implement `single_file=True` inline HTML output in this change (deferred to `feat-single-file-html-output`).
- Do not introduce a TypeScript DOM engine (`JsDomHost`) or worker UI rendering mode.
- Do not bring `docs_app/static/_demos/standard.html` interactive iframe demos or user-authored inline `PluginScript` entries into Strict CSP scope.

## Known Issues Addressed

- Fixes four verified Pyodide `314.0.3` FFI bugs: `_overlay_utils.py:276,283` (unwrapped listener proxy lifecycle), `_history.py:63,66` (`DataCloneError` on history state), `_ffi.py:30-31` & `_custom_element.py:121` (dict converted to JS `Map` instead of plain object), and `_fetch.py:262,265` (Python dict proxy passed via `create_proxy` instead of plain JS object via `to_js_object` as `fetch` headers; the proxy itself is already destroyed in `finally:` on line 284).
- Fixes SVG/MathML static subtree namespace corruption in `template/_parser.py`.
- Eliminates `window.eval()` from standard custom-element registration and inline `<script>` blocks from standard HTML output.

## Impact

- **Removed**: `pyscript-bundle` capability, `ports/_browser/_pyscript.py`, `polyscript.xworker` dependency, `#357` `_wc_executor-<hash8>.py` wrapper (integrated into `worker-entry.ts` `role: "executor"`).
- **Breaking**: `LOCKFILE_VERSION = 3` (v2 lockfiles fail with an explicit migration error), `PREBUILD_SCHEMA_VERSION = 2`, 3-value `ENVIRONMENT` API, profiling key renamed `"pyscript_ready"` -> `"runtime_ready"`.
