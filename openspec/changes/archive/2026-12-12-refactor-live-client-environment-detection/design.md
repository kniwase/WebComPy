# Design

## Context

See `proposal.md` (`Why`) for background. In WebComPy `v0.0.17`, `webcompy.utils._environment` exposes three static import-time booleans/literals:

```text
Runtime                         IS_EMSCRIPTEN   IS_WORKER   ENVIRONMENT
-----------------------------------------------------------------------
Browser Main (PyScript)         True            False       "pyscript"
Browser Worker (PyScript)       True            True        "other"
Server Emscripten (CF Worker)   True            False       "other"
Standard CPython (Server/CLI)   False           False       "other"
```

End-to-end Stage 2 prototyping of the hybrid MicroPython main-thread + Pyodide App Worker runtime on real Chromium (`PyScript 2026.7.3`, non-COI) confirmed that `WebComPyApp`, hydration, `Signal`/`Computed`, `RepeatElement`, `Router`, and `ErrorBoundary` run unmodified inside a Pyodide Web Worker once port-driven client branches activate — *except* that forcing `ENVIRONMENT = "pyscript"` globally inside the worker violates the compute-worker contract (`ENVIRONMENT == "other"` when `IS_WORKER == True`) and triggers `AttributeError: Unable to use window or document in worker` at any call site reaching `pyscript.context.window` (`logging.py`, `app/_app.py:_emit_profile_summary`, `router/_lazy.py`, `app/styles.py`, `storage/_composable.py`, and `ports/_browser/*`).

Furthermore, `WebComPyApp` instances are defined at module top level (`app = WebComPyApp(...)`) *before* any `RenderContext` is entered, and a single Python process (during unit/integration tests or future in-process harnesses) may execute both headless `TestRenderer` / `ServerRenderContext` renders and a live-client `RenderContext`. Therefore, live-client status MUST be scoped per `RenderContext` via `ContextVar` rather than fixed as a module-level import constant.

## Goals / Non-Goals

**Goals:**
- Preserve the exact import-time semantics and types of `IS_EMSCRIPTEN`, `IS_WORKER`, and `ENVIRONMENT` (`Literal["pyscript", "other"]`) across all four runtime environments.
- Provide `is_live_client() -> bool` in `webcompy.utils` backed by a `ContextVar[bool | None]` with Emscripten JS-callback fallback support tied to the active live-client `RenderContext` stack.
- Ensure `TestRenderer` and `ServerRenderContext` remain strictly isolated (`is_live_client() is False`) even when a live-client `RenderContext` is simultaneously alive in the same Python process.
- Make `WebComPyApp._hydrate` evaluate dynamically against `is_live_client()` while keeping backward compatibility for tests that explicitly set `app._hydrate = True` / `False`.
- Audit all 37 files referencing `ENVIRONMENT` in `packages/webcompy/src/webcompy/` and cleanly separate main-thread FFI guards from port-driven live-client guards, eliminating `pyscript.context.window.console` access from live-client paths.

**Non-Goals:**
- Introducing `RemoteDOMPort`, `RemoteHistoryPort`, `RemoteCustomElementPort`, `BrokeredWorkerPort`, or `WorkerAppRenderContext` (implemented in subsequent changes).
- Introducing `StoragePort` or changing `window.localStorage` / `window.sessionStorage` guards in `app/styles.py` and `storage/_composable.py`.
- Changing `TestRenderer` component rendering semantics (`TestRenderer` continues to run with `is_live_client() == False`, exercising synchronous CPython fake-DOM component mounting as before).

## Decisions

### 1. `is_live_client()` Resolution Precedence & Emscripten Fallback (`webcompy.utils._environment`)
- **Decision**: Add `_live_client_cv: ContextVar[bool | None] = ContextVar("_webcompy_live_client", default=None)` and a module-level fallback boolean `_live_client_fallback: bool = False` (managed exclusively by `RenderContext` lifecycle hooks alongside `_app_instance` / `_app_di_scope`) in `packages/webcompy/src/webcompy/utils/_environment.py`, and export `is_live_client` from `webcompy.utils`:
  ```python
  def is_live_client() -> bool:
      """Return whether execution is currently inside a live interactive client context."""
      explicit = _live_client_cv.get()
      if explicit is not None:
          return explicit
      if ENVIRONMENT == "pyscript":
          return True
      return _live_client_fallback
  ```
- **Rationale**:
  1. **Explicit `ContextVar` wins first (`explicit is not None`)**: Inside `BrowserRenderContext` or a future `WorkerAppRenderContext`, `_live_client_cv` is bound to `True`. Inside `ServerRenderContext` or `TestRenderer.render()`, `_live_client_cv` is explicitly bound to `False`. Consequently, if a test creates a live-client `WorkerAppRenderContext` (setting `_live_client_fallback = True`) and then invokes `TestRenderer.render(...)` or `ServerRenderContext` in the same process, `explicit` is `False` and `is_live_client()` returns `False` with zero cross-contamination.
  2. **Main-thread PyScript compatibility (`ENVIRONMENT == "pyscript"`)**: Code executed on the PyScript main thread before `app.run()` creates `BrowserRenderContext` (or inside raw JS callbacks where `_live_client_cv` is `None`) still observes `is_live_client() is True`, matching prior `ENVIRONMENT == "pyscript"` behavior 100%.
  3. **Worker JS→Python callback resilience (`_live_client_fallback`)**: Inside a Pyodide App Worker (`ENVIRONMENT == "other"`, `IS_WORKER == True`), `MessagePort.onmessage` callbacks invoked via `pyodide.ffi.create_proxy` run without the startup task's `ContextVar` snapshot. Tying `_live_client_fallback` to the same stack-restored active client fallback chain as `_app_instance` and `_app_di_scope` guarantees that DOM event dispatch and `popstate` callbacks inside an active `WorkerAppRenderContext` resolve `is_live_client() is True`, while compute workers (`WorkerServer`, which never instantiate a live-client `RenderContext`) always resolve `is_live_client() is False`.
  4. **Zero cold-start overhead**: `contextvars` is already imported by `webcompy.di` and `webcompy.signal`; `webcompy/__init__.py` PEP 562 lazy exports remain untouched.

### 2. `RenderContext.is_live_client` Contract & Lifecycle Restoration (`webcompy.app._render_context`, `webcompy_testing._renderer`)
- **Decision**:
  - Define class attribute `_is_live_client: ClassVar[bool] = False` and read-only property `is_live_client -> bool` (`return self._is_live_client`) on `RenderContext`.
  - Set `_is_live_client: ClassVar[bool] = True` on `BrowserRenderContext` (while `ServerRenderContext` inherits `False`, and any future `WorkerAppRenderContext` or unit-test live-client `RenderContext` subclass simply sets `_is_live_client = True`).
  - In `RenderContext.__init__`:
    - Save `self._prev_live_client_cv = _live_client_cv.get()` and bind `self._live_client_token = _live_client_cv.set(self.is_live_client)` immediately alongside `_active_app_context` and `_render_context_cv`.
    - Replace `if ENVIRONMENT == "pyscript":` at line 158 (which registers `_app_instance` and `_app_di_scope` fallbacks) with `if self.is_live_client:`, and update `_set_live_client_fallback(True)` at registration time.
  - In `RenderContext.dispose()` and `_restore_browser_fallback()`:
    - Reset `_live_client_cv` using the same surviving-context walk used for `_active_app_context` (restoring `live.is_live_client` if an outer undisposed `RenderContext` exists, else `None`).
    - When `_restore_browser_fallback()` walks `self._prev_app_instance` to restore or clear `_app_instance` / `_app_di_scope`, also set `_set_live_client_fallback(bool(candidate is not None and candidate.is_live_client))`.
  - In `TestRenderer.render()` (`packages/webcompy-testing/src/webcompy_testing/_renderer.py`):
    - Bind `_live_client_cv.set(False)` inside the copied `contextvars.Context` for `_render_async()` so `TestRenderer` always runs with `is_live_client() is False` even if an undisposed live-client `RenderContext` exists in the process.

### 3. Dynamic `WebComPyApp._hydrate` Property (`webcompy.app._app`)
- **Decision**: Replace the eager boolean assignment `self._hydrate = self._config.hydrate and ENVIRONMENT == "pyscript"` in `WebComPyApp.__init__` with `self._hydrate_override: bool | None = None` and a `@property` / `@_hydrate.setter`:
  ```python
  @property
  def _hydrate(self) -> bool:
      if self._hydrate_override is not None:
          return self._hydrate_override
      return bool(self._config.hydrate and is_live_client())

  @_hydrate.setter
  def _hydrate(self, value: bool) -> None:
      self._hydrate_override = bool(value)
  ```
- **Rationale**:
  - When `app = WebComPyApp(...)` is imported at module top level inside a Pyodide App Worker, `is_live_client()` is `False` at import time (`app._hydrate is False`), and automatically becomes `bool(self._config.hydrate)` as soon as a live-client `RenderContext` (`_is_live_client = True`) is entered—without mutating `WebComPyApp` state across contexts.
  - Existing unit tests (`tests/test_full_hydration.py`, `tests/test_reactive_app_style.py`, `tests/test_theme.py`) that read `app._hydrate` outside PyScript (`False`) or assign `app._hydrate = True` continue to pass unchanged.

### 4. Exhaustive 3-Bucket Classification of All `ENVIRONMENT` Sites
- **Decision**: Classify every `ENVIRONMENT` reference in `packages/webcompy/src/webcompy/` into three strict buckets:

  | Bucket | Rule | Files & Call Sites |
  | :--- | :--- | :--- |
  | **Bucket A: Main-thread direct Window/PyScript FFI** | **Keep `ENVIRONMENT == "pyscript"`** | `ports/_browser/*` (all 16 files), `app/_app.py:516` (`WebComPyApp.run`), `app/_render_context.py:799` (`BrowserRenderContext._register_ports` `BrowserScrollManager`), `app/styles.py:212,220,230` (`_local_storage`, `_session_storage`, `_is_storage_missing`), `storage/_composable.py:59,290,319` (`_is_missing`, `use_local_storage`, `use_session_storage`), plus `webcompy_testing/browser_runner/_runner.py:91` |
  | **Bucket B: Runtime console & event-loop primitive routing** | **Keep `ENVIRONMENT == "pyscript"` / `IS_WORKER` / `IS_EMSCRIPTEN`, plus scheduler delegation** | `logging.py:20` (unchanged), `aio/_aio.py:70,196` & `elements/types/_dynamic.py:75` (keep `IS_EMSCRIPTEN` sync-vs-async signal contract per `async-rendering/spec.md`, while updating `_aio_run_worker` & `_aio_run_task` to use `inject(ASYNC_SCHEDULER_PORT_KEY, default=None)` when `is_live_client()` is `True`) |
  | **Bucket C: Port-driven live-client lifecycle & hydration** | **Migrate to `is_live_client()`** | `app/_app.py:85,185,316` (`_hydrate`, `_emit_profile_summary`, `set_path`), `app/_render_context.py:158,177,194` (`self.is_live_client` fallback setup, `read_theme_cookie_value()` via `COOKIE_PORT_KEY`, SSR `<style>` theme detection via `DOM_PORT_KEY`), `app/_root_component.py:156,217,222,263` (hydration finalize & loading removal via `DOM_PORT_KEY`/`HOST_PORT_KEY`, `_active_di_scope` retention, `_init_node` selector query, `_mount_node`), `components/_generator.py:406` (incremental scoped style injection via `DOM_PORT_KEY`), `components/_libs.py:186` (reactive scoped style binding via `DOM_PORT_KEY`), `elements/_head.py:81,201,288,376,384,408,421` (reactive `<head>` & `<html>` updates via `DOM_PORT_KEY`), `elements/types/_client_only.py:35`, `elements/types/_error_boundary.py:258`, `elements/types/_suspense.py:150`, `elements/types/_teleport.py:433`, `router/_lazy.py:73`, `router/_router.py:593,668`, `realtime/_sse.py:507,520`, `realtime/_ws.py:388`, `rpc/_client.py:169`, `rpc/_ws_client.py:231`, `worker/_composable.py:131` |

### 5. Eliminating `pyscript.context.window.console` from Bucket C Sites
- **Decision**:
  - In `app/_app.py:_emit_profile_summary` (line 185): when `is_live_client()` is `True`, emit `output` through `webcompy.logging.info(output)` (or `context.window.console.log` when `ENVIRONMENT == "pyscript"`, `js.console.log` when `IS_WORKER`, and `webcompy.logging.info` otherwise) instead of unconditionally importing `from pyscript import context; context.window.console.log(output)`.
  - In `router/_lazy.py` (line 73): when `is_live_client()` is `True`, call `webcompy.logging.warn(f"[WebComPy] Failed to preload lazy route '{self._import_path}'")` instead of `pyscript.context.window.console.warn(...)`.
- **Rationale**: Both sites execute inside live-client mode (`profile=True` startup summary and lazy route preloading) and would otherwise raise `AttributeError` on `context.window` inside a non-COI Pyodide App Worker.
