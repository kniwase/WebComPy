# Browser Test Harness

## Purpose

WebComPy validates browser-runtime behavior at unit granularity inside a real Direct Pyodide runtime (main thread, real DOM, real browser ports) — a harness server booting the interpreter once per session, an in-page runner executing test functions, and a pytest integration that collects tests/browser/** normally and dispatches each test id to the page, returning JSON results as pytest outcomes.

## Requirements

### Requirement: Supply mode for framework code under test
The harness SHALL support wheel mode (default, framework wheels declared in `#wc-manifest`) and source-mount mode (`WEBCOMPY_BROWSER_SOURCE=1`, sources mapped into Emscripten FS via `#wc-manifest` `pyodide.files`, excluding `_runtime/*.js`, with bootstrap prepending mapped paths to `sys.path`). Test files under `tests/browser/` SHALL be source-mounted via `pyodide.files` in both modes.

#### Scenario: Default supply mode
- **WHEN** `WEBCOMPY_BROWSER_SOURCE` is not set to `1`
- **THEN** the harness `#wc-manifest` SHALL declare framework packages via wheel/archive URLs

#### Scenario: Source-mount supply mode
- **WHEN** `WEBCOMPY_BROWSER_SOURCE=1` is set
- **THEN** the harness `#wc-manifest` SHALL map files under `packages/webcompy/src`, `packages/webcompy-testing/src`, and `packages/webcompy-server/src` (excluding `_runtime/*.js`) via `pyodide.files` and prepend mapped paths to `sys.path`

#### Scenario: Test files are always source-mounted
- **WHEN** any harness run executes
- **THEN** every file under `tests/browser/` SHALL be exposed via `pyodide.files` regardless of the framework supply mode

### Requirement: In-page runner discovery, fixture registry, and isolated execution
The in-page runner (`webcompy_testing.browser_runner._runner`) SHALL run directly inside Pyodide using `pyodide.ffi`, discover tests by module/node id, resolve registered fixtures (`app`, `dom_root`), fail explicitly on unknown fixtures, await `async def` tests, and execute each test in an isolated `BrowserRenderContext` with real browser ports under `IS_BROWSER_MAIN == True`.

#### Scenario: Sync test passes via in-page runner
- **WHEN** a sync browser test function is dispatched as `module::test_name`
- **THEN** the in-page runner SHALL execute it inside the direct-Pyodide browser runtime and return `{status: "passed"}`

#### Scenario: Async test is awaited
- **WHEN** an `async def` browser test function is dispatched
- **THEN** the in-page runner SHALL `await` it before returning the result

#### Scenario: Fixture injection
- **WHEN** a browser test function declares parameters `app` and/or `dom_root`
- **THEN** the in-page runner SHALL resolve them from the fixture registry before calling the test function

#### Scenario: Unknown fixture fails explicitly
- **WHEN** a browser test function declares a parameter whose name is not in the fixture registry
- **THEN** the test SHALL return `{status: "failed"}` with an error message naming the unknown fixture

#### Scenario: Per-test isolation includes real browser ports
- **WHEN** a test under `ENVIRONMENT == "browser-main"` (`IS_BROWSER_MAIN == True`) creates a `WebComPyApp` via the `app` fixture and calls `app.create_render_context()`
- **THEN** the resulting render context SHALL be a `BrowserRenderContext` provisioning real `BrowserDOMPort`, `BrowserFFIPort`, and other browser ports

### Requirement: Pytest integration collects normally and dispatches each test id to the page
`tests/browser/**` modules SHALL be collected by standard CPython pytest with function-local `js`/`pyodide` imports (top-level `js`/`pyscript`/`pyodide` and fake-port imports forbidden). `pytest_pyfunc_call` SHALL dispatch each `test_id` via `window.__webcompy_test__.run_one(id)`, rewrite remote traceback paths to repo-relative form, and map JSON outcomes (`passed`, `failed`, `skipped`) to pytest results.

#### Scenario: CPython-importability invariant
- **WHEN** a browser test module imports `js`, `pyodide`, or `pyscript` at top level
- **THEN** a lint rule guarding `tests/browser/**` SHALL fail locally and in CI explaining that such imports must be function-local

#### Scenario: Parametrize is round-tripped
- **WHEN** a browser test is annotated with `@pytest.mark.parametrize`
- **THEN** the driver SHALL include the parametrize suffix in `test_id` and the in-page runner SHALL resolve the parametrization payload

#### Scenario: Remote failure maps to pytest failure
- **WHEN** the in-page runner returns `{status: "failed", traceback: "...", stdout: "..."}`
- **THEN** the pytest item SHALL fail with the remote Pyodide traceback rewritten to repo-relative paths

### Requirement: Session boot amortization and browser parity
The browser-test session SHALL boot a single Playwright Chromium page loading `/testharness`, wait for `<html data-webcompy-test-ready="1">`, capture console errors across the session, and reuse that direct-Pyodide interpreter sequentially for all tests. `WEBCOMPY_RUN_BROWSER=1` (set by `scripts/run-browser-tests.sh`) SHALL gate collection/execution.

#### Scenario: Single boot per session
- **WHEN** a browser-test session contains N test items
- **THEN** the harness SHALL perform exactly one direct-Pyodide boot unless a page crash forces a restart

#### Scenario: Opt-in guard
- **WHEN** `WEBCOMPY_RUN_BROWSER=1` is not set
- **THEN** pytest SHALL skip (or fail to collect, referencing `scripts/run-browser-tests.sh`) any item under `tests/browser/` without launching a browser or harness server

#### Scenario: Canonical entry point sets the gate
- **WHEN** `scripts/run-browser-tests.sh` runs (with optional selectors forwarded to pytest)
- **THEN** pytest SHALL receive `WEBCOMPY_RUN_BROWSER=1` and execute the browser tier

### Requirement: Crash containment and console-error capture

The driver SHALL capture browser console errors emitted after the harness page has loaded (at least every `type == "error"` console message). A per-test delta SHALL be included in the JSON result; the tier MAY promote non-empty deltas to a test failure in strict mode (default: included but advisory). If `page.evaluate` fails because the page has closed or the wasm runtime has aborted, the driver SHALL treat the item as a single error, attach the page console tail to that error, restart the browser and page, re-wait for `data-webcompy-test-ready`, and resume with the next item.

#### Scenario: Console-error delta included
- **WHEN** a browser test triggers a browser console error during its execution
- **THEN** the returned JSON SHALL contain a non-empty `console_error_delta` and the item SHALL surface that delta in its pytest report

#### Scenario: Page crash is contained
- **WHEN** the page crashes (or wasm aborts) during a test
- **THEN** that single test SHALL be reported as an error with the console tail attached
- **AND** the harness SHALL restart the browser and page and continue with the next test in the session

### Requirement: Harness server shall serve local direct-Pyodide runtime and harness endpoints
The harness server (`_browser_test_harness.py`, incl. `webcompy inspect pyexec`) SHALL run on Starlette on an ephemeral port, serving local Pyodide assets, hashed TS bundles (`/_webcompy-runtime/<name>.<hash>.js`), `/_webcompy-test/manifest.json`, and `/testharness` with `#wc-manifest`, `main.<hash>.js`, and a per-test mount container. `_runner.py:148` SHALL use `pyodide.ffi` and exclude `_runtime/*.js` from VFS mounts.

#### Scenario: Harness server exposes required routes
- **WHEN** the browser-test session starts for `pyodide_version`
- **THEN** the harness server SHALL respond `200` to `/_webcompy-runtime/main.<hash>.js`, `/_webcompy-assets/{pyodide_version}/pyodide/pyodide.mjs`, `/_webcompy-test/manifest.json`, and `/testharness`

#### Scenario: Runtime version parity
- **WHEN** the harness `#wc-manifest` payload is generated
- **THEN** its Pyodide `index_url` and `lockfile_url` values SHALL match the shape produced by `webcompy_server._html` for `runtime_serving == "local"` at the same `pyodide_version`

#### Scenario: Running browser probes and inspect pyexec without PyScript
- **WHEN** a browser probe or `webcompy inspect pyexec` runs
- **THEN** the harness serves direct-Pyodide boot HTML with `#wc-manifest` and executes Python assertions via `pyodide.ffi` with zero PyScript references
