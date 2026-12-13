# Spec Delta

## ADDED Requirements

### Requirement: Harness server shall support opt-in micropython-worker hybrid runtime execution

`create_harness_app()` (`webcompy_cli._browser_test_harness`) SHALL accept an optional `runtime_mode: Literal["pyodide", "micropython-worker"] | None = None` parameter (defaulting to `os.environ.get("WEBCOMPY_BROWSER_RUNTIME_MODE", "pyodide")`). When `runtime_mode == "micropython-worker"`:
1. The harness server SHALL download and serve local MicroPython runtime assets (`/_webcompy-assets/{pyscript_version}/micropython/micropython.mjs` and `micropython.wasm`) alongside local PyScript core and Pyodide worker assets.
2. `/testharness` SHALL boot `<script type="mpy">` with `webcompy._mpy_renderer` on the main thread (via `webcompy_mpy-0+harness.zip` in `wheel` supply mode or mounted `_mpy_renderer` sources plus a MicroPython-safe `webcompy/__init__.py` stub in `source` supply mode), spawn a Pyodide harness App Worker loaded with the test manifest, framework packages, and third-party Pyodide dependencies, and wire `MessageChannel` control transport between them.
3. `window.__webcompy_test__.run_one(test_id)` and `window.__webcompy_test__.evaluate(code)` SHALL forward execution requests over the control channel to the Pyodide harness App Worker—where per-test fixtures provision a fresh `WebComPyApp` and `WorkerAppRenderContext` flushing UI IR / JSONL patches to the live MicroPython DOM—and set `<html data-webcompy-test-ready="1">` only after the worker runner completes initialization.

#### Scenario: Hybrid harness boots MicroPython main thread and executes tests inside Pyodide App Worker
- **WHEN** `create_harness_app(..., runtime_mode="micropython-worker")` (or `WEBCOMPY_BROWSER_RUNTIME_MODE=micropython-worker`) starts a browser test session
- **THEN** `/testharness` SHALL boot `<script type="mpy">` on the main thread, initialize the Pyodide App Worker runner, expose `window.__webcompy_test__.run_one` and `evaluate`, and mark `<html data-webcompy-test-ready="1">`
- **AND** dispatching an eligible test via `run_one(test_id)` SHALL execute inside the Pyodide Worker under `WorkerAppRenderContext` and return the standard `{status, duration_ms, exc_type, traceback, stdout, stderr, console_error_delta}` JSON result

#### Scenario: Default harness mode remains main-thread pyodide
- **WHEN** `WEBCOMPY_BROWSER_RUNTIME_MODE` is unset and `runtime_mode` is omitted
- **THEN** `/testharness` SHALL boot `<script type="py">` on the main thread with `BrowserRenderContext`, preserving 100% compatibility with main-thread DOM browser tests
