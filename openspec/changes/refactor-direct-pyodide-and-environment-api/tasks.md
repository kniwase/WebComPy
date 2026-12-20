# Tasks: Direct Pyodide Cutover and Environment API Modernization

## 1. HTML Cutover, Head Ordering, and Custom Elements

- [ ] 1.1 Update `webcompy_server/_html.py` and `elements/_head.py` to emit the ordered `<head>` sequence (`<style data-webcompy-dynamic="...">` -> `#wc-pre-paint` -> synchronous `pre-paint.<hash>.js` -> `<link rel="stylesheet">` + `<link rel="modulepreload">` for `main.<hash>.js`) plus `#wc-manifest`, removing `<script type="py">` and inline executable scripts.
- [ ] 1.2 Migrate `packages/webcompy/src/webcompy/ports/_browser/_custom_element.py` to delegate to `globalThis.__webcompy_host__.defineCustomElement(...)` (no second `customElements.define()` call; `window.eval()` fallback only when bridge is absent).
- [ ] 1.3 Rename profiling readiness key `"pyscript_ready"` -> `"runtime_ready"` in `app/_app.py:173-180`, `tests/test_profiling.py`, and `e2e/core/test_profiling.py`.

## 2. Environment API, Pyodide 314.0.3 FFI Fixes, and Worker Integration

- [ ] 2.1 Refactor `utils/_environment.py` to 3-value `ENVIRONMENT` (`"browser-main" | "browser-worker" | "server"`), keep `IS_EMSCRIPTEN`, add `IS_BROWSER` / `IS_BROWSER_MAIN` / `IS_WORKER` / `IS_SERVER` / `is_live_client()`, update the 17 main-thread DOM modules to `IS_BROWSER_MAIN`, and preserve `aio/_aio.py:78` and `ports/_browser/_globals.py:111`.
- [ ] 2.2 Remove `ports/_browser/_pyscript.py`, clean up `ports/_browser/_raw.pyi`, and migrate all `pyscript.*` references (incl. `storage/_composable.py`, `app/styles.py`, `logging.py`, `worker/_peer.py`) to `pyodide.ffi` / `js`.
- [ ] 2.3 Apply the 4 verified Pyodide `314.0.3` FFI fixes: `_overlay_utils.py:276,283` (retained `create_proxy` + `destroy()`), `_history.py:63,66` (`to_js_object()` state), `_ffi.py:30-31` & `_custom_element.py:121` (default `to_js_object()` plain JS object), and `_fetch.py:262,265` (`to_js_object(req_headers)` instead of `create_proxy(req_headers)`).
- [ ] 2.4 Update `worker/_runtime.py:run_worker()` (L623-642) to skip `"wc_init"` wait when `globalThis.__webcompy_worker_host__` exists, migrate `BrowserWorkerPort` to `globalThis.__webcompy_host__.workerHost`, integrate `_wc_executor-<hash8>.py` into `worker-entry.ts` (`role: "executor"`), and prepend `./_wc_worker_deps` to `sys.path` during worker init.
- [ ] 2.5 Fix SVG/MathML static subtree namespace propagation (`foreign_ns`) in `template/_parser.py`.

## 3. Lockfile v3, Prebuild v2, and PWA Precache

- [ ] 3.1 Bump `LOCKFILE_VERSION = 3` in `_lockfile.py`, drop `pyscript_version`, record only the 5 Pyodide core files in `runtime_assets`, emit an explicit migration error when loading `version == 2`, and keep `version == 1` (or other legacy versions) returning `None` to trigger regeneration.
- [ ] 3.2 Bump `PREBUILD_SCHEMA_VERSION = 2` and rename `pyscript_version` -> `pyodide_version` across `webcompy_server/_prebuild.py`, `_asgi.py`, and `webcompy_cli/_prebuild.py` (superseding Change 2's transitional `schema_version = 1` `js_runtime_files` requirement on archive).
- [ ] 3.3 Update `RUNTIME_ASSET_PREFIX` (`_pwa.py:32`) to `PYODIDE_VERSION`, update `runtime_entry_urls()` (`_pwa.py:305-321`) to return absolute CDN URLs for the 5 Pyodide files (`get_pyodide_runtime_assets()`) under `precache_runtime=True`, and update `precache_entries_for_artifacts()` (`_pwa.py:433-474`) so the 3 scope-relative `_webcompy-runtime/<name>.<hash>.js` bundles are precached under `precache="auto"` in both SSG and dynamic (`dist_dir=None`) modes.

## 4. Test Harnesses, Docs, and Verification

- [ ] 4.1 Migrate `packages/webcompy-cli/src/webcompy_cli/_browser_test_harness.py` (L40, 261-334, 606-672, 778-944) to emit `#wc-manifest` + `main.<hash>.js` so browser probes and `webcompy inspect pyexec` (`_inspect_pyexec.py:145`) run without PyScript.
- [ ] 4.2 Migrate `packages/webcompy-testing/src/webcompy_testing/browser_runner/_runner.py:148` from `importlib.import_module("pyscript").ffi` to `pyodide.ffi` and exclude `_runtime/*.js` from VFS mounts.
- [ ] 4.3 Update `.github/workflows/browser-version-sweep.yml`, unit/E2E tests, `openspec/config.yaml:4,27`, `.agents/skills/webcompy-review/SKILL.md`, `openspec/SPEC_INDEX.md`, and `docs_app/llms_preamble.md` (canonical specs `overview`, `architecture`, `template-engine`, `browser-test-harness`, `browser-api`, `custom-element-components`, `loading-screen`, `lockfile`, `prebuild`, `pwa`, `ts-runtime`, and `pyscript-bundle` are synced via this change's delta specs on archive).
- [ ] 4.4 Run browser probes, Strict CSP (`script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'`) E2E, plain PyScript smoke test (`import webcompy + app.run()`), `pytest`, `python3 scripts/check-doc-spec-refs.py`, `python3 scripts/check_llms_docs.py`, and Cold TTI benchmark gate (`<= -15%` vs baseline).
