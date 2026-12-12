# Proposal

## Why

WebComPy `v0.0.16`–`v0.0.17` established three static import-time runtime markers in `webcompy.utils._environment`: `IS_EMSCRIPTEN`, `IS_WORKER`, and `ENVIRONMENT` (`"pyscript"` on the PyScript browser main thread, `"other"` inside PyScript Web Workers and on CPython/Emscripten servers). While that split cleanly prevents compute Web Workers (`WorkerServer`) from touching `window` or `document` at import time, it conflates two distinct questions across 37 files in `webcompy`:

1. **"Does this runtime have direct main-thread PyScript/Window FFI access (`window`, `document`, `localStorage`, `PyWorker`)?"** — answered by `ENVIRONMENT == "pyscript"`.
2. **"Is the currently executing `RenderContext` driving a live interactive client application (DOM hydration, `ClientOnly` browser branch, `Suspense` client branch, `Teleport` live anchoring, incremental `<head>`/scoped-CSS updates, `Router` lazy preloading, and live realtime/RPC/worker composables) rather than one-shot SSR/SSG HTML serialization or headless `TestRenderer`?"** — currently *also* gated on `ENVIRONMENT == "pyscript"`.

In the upcoming hybrid runtime mode (`runtime_mode = "micropython-worker"`), the entire `WebComPyApp` component tree, router, hydration engine, and reactive ports execute inside a dedicated Pyodide Web Worker (`IS_EMSCRIPTEN == True`, `IS_WORKER == True`, `ENVIRONMENT == "other"`) backed by `RemoteDOMPort` and `RemoteHistoryPort`, while compute workers (`WorkerServer`) in the same runtime *also* have `IS_WORKER == True` and `ENVIRONMENT == "other"`, and in-process unit tests may run `TestRenderer` or `ServerRenderContext` alongside a live worker `RenderContext` in the same Python process. Mutating `ENVIRONMENT` to `"pyscript"` inside a worker breaks compute-worker contracts (`test_probe_worker_messaging.py`) and crashes `webcompy.logging` / `app/_app.py` / `router/_lazy.py` on `pyscript.context.window`. WebComPy therefore needs a dedicated, `ContextVar`-scoped live-client axis (`is_live_client()`) cleanly decoupled from main-thread `ENVIRONMENT == "pyscript"` and `IS_WORKER`.

## What Changes

- **`ContextVar`-Scoped Live-Client Detection (`webcompy.utils`, `browser-api`, `render-context`)**:
  - Add `is_live_client() -> bool` to `webcompy.utils._environment` and re-export it in `webcompy.utils.__all__`, keeping `IS_EMSCRIPTEN`, `IS_WORKER`, and `ENVIRONMENT` (`Literal["pyscript", "other"]`) completely unchanged at import time.
  - Back `is_live_client()` with a `ContextVar[bool | None]` bound per `RenderContext` (`RenderContext.is_live_client: bool`, defaulting to `False` on `RenderContext` / `ServerRenderContext` and `True` on `BrowserRenderContext` and future worker live-client `RenderContext` subclasses), plus a stack-restored live-client fallback matching `_app_instance` / `_app_di_scope` for Emscripten JS→Python proxy callbacks that lose `ContextVar` bindings.
  - Enforce strict `ContextVar` precedence so `ServerRenderContext` and `TestRenderer` explicitly bind `False` in their `ContextVar` execution context, guaranteeing isolation even when a live-client `RenderContext` coexists in the same Python process.
- **Dynamic `WebComPyApp._hydrate` Evaluation (`app-config`, `app-lifecycle`)**:
  - Convert `WebComPyApp._hydrate` from an import-time boolean attribute (`self._config.hydrate and ENVIRONMENT == "pyscript"` evaluated in `__init__` before any `RenderContext` exists) into a dynamic property evaluating `bool(self._config.hydrate and is_live_client())` (with a setter storing an explicit override so existing unit tests assigning `app._hydrate = True` / `False` remain 100% compatible while keeping `WebComPyApp` immutable across requests).
- **3-Bucket Audit and Migration of Core `ENVIRONMENT` Guards (`browser-api`, `client-only`, `scoped-css-incremental`)**:
  - **Retain `ENVIRONMENT == "pyscript"`** on all main-thread direct FFI/DOM modules: `webcompy/ports/_browser/*` (16 modules), `WebComPyApp.run()`, `BrowserRenderContext._register_ports()` (`BrowserScrollManager`), direct `window.localStorage` / `window.sessionStorage` accessors in `app/styles.py` and `storage/_composable.py` (until `StoragePort` is introduced in a later change), and `webcompy_testing.browser_runner`.
  - **Retain `IS_WORKER` branching** in `webcompy.logging` and `webcompy.aio._aio`, while enhancing `_aio_run_worker` and `_aio_run_task` to delegate through `inject(ASYNC_SCHEDULER_PORT_KEY, default=None)` when `is_live_client()` is `True` so `await scheduler.await_pending()` drains tasks scheduled inside a live-client worker `RenderContext`.
  - **Migrate live-client lifecycle guards to `is_live_client()`** across `app/_app.py` (`set_path`, `_emit_profile_summary`), `app/_render_context.py` (Emscripten fallback registration, theme cookie & SSR variant hydration sync), `app/_root_component.py` (post-render hydration finalize, loading-screen removal via `DOMPort`, `_active_di_scope` retention, `_init_node` mount lookup, `_mount_node`), `components/_generator.py`, `components/_libs.py`, `elements/_head.py`, `elements/types/{_client_only,_error_boundary,_suspense,_teleport}.py`, `router/{_lazy,_router}.py`, `realtime/{_sse,_ws}.py`, `rpc/{_client,_ws_client}.py`, and `worker/_composable.py`.
  - Replace direct `pyscript.context.window.console` calls in `app/_app.py:_emit_profile_summary` and `router/_lazy.py` with worker-safe `webcompy.logging` calls so live-client execution inside a Web Worker never touches `context.window`.

## Capabilities

### New Capabilities

(None)

### Modified Capabilities

- `browser-api`: Expose `is_live_client()` in `webcompy.utils` alongside unchanged `IS_EMSCRIPTEN`, `IS_WORKER`, and `ENVIRONMENT`, and delegate worker `aio_run` / `_aio_run_task` to `AsyncSchedulerPort` when `is_live_client()` is active.
- `render-context`: Add `RenderContext.is_live_client` (`True` on `BrowserRenderContext`, `False` on `ServerRenderContext`) with per-context `ContextVar` binding, Emscripten callback fallback registration/restoration on `dispose()`, and `TestRenderer` isolation.
- `app-config`: Evaluate `WebComPyApp._hydrate` against `is_live_client()` rather than snapshotting `ENVIRONMENT == "pyscript"` at `WebComPyApp.__init__` time.
- `app-lifecycle`: Preserve defense-in-depth hydration gating via dynamic `is_live_client()` evaluation while keeping SSR/SSG hydration disabled.
- `client-only`: Gate `ClientOnlyElement` client vs. fallback rendering on `is_live_client()` instead of main-thread-only `ENVIRONMENT == "pyscript"`.
- `scoped-css-incremental`: Gate live `<head>` scoped-CSS reconciliation on `is_live_client()` instead of main-thread-only `ENVIRONMENT == "pyscript"`.

## Known Issues Addressed

- **Refines `"No fine-grained partial Web API availability checks (runtime axes are exposed via IS_EMSCRIPTEN, IS_WORKER, and ENVIRONMENT, ...)"`**: Introduces a fourth orthogonal, `ContextVar`-scoped execution-role axis (`is_live_client()`) separating *live interactive client `RenderContext` execution* from *main-thread direct Window/DOM FFI availability* (`ENVIRONMENT == "pyscript"`) and *worker global scope* (`IS_WORKER`). General per-Web-API feature probing and all other open items in `openspec/config.yaml` Known Issues remain out of scope.

## Non-goals

- Implementing `RemoteDOMPort`, `RemoteHistoryPort`, `RemoteCustomElementPort`, `BrokeredWorkerPort`, or `WorkerAppRenderContext` (deferred to subsequent changes `feat-worker-di-and-peer-channel` and `feat-remote-dom-protocol-and-ports`).
- Implementing the MicroPython main-thread JSONL renderer or `<script type="mpy">` HTML generation (deferred to `feat-micropython-main-thread-renderer` and `feat-hybrid-runtime-mode-cli-and-server`).
- Abstracting `window.localStorage` / `window.sessionStorage` behind a `StoragePort` in `app/styles.py` and `storage/_composable.py` (deferred to `feat-hybrid-runtime-advanced-ports`).
- Altering `IS_EMSCRIPTEN`, `IS_WORKER`, or `ENVIRONMENT` values in any existing runtime mode.

## Impact

- **Core Package (`packages/webcompy/src/webcompy/`)**: `utils/_environment.py`, `utils/__init__.py`, `aio/_aio.py`, `app/_app.py`, `app/_render_context.py`, `app/_root_component.py`, `components/_generator.py`, `components/_libs.py`, `elements/_head.py`, `elements/types/_client_only.py`, `elements/types/_error_boundary.py`, `elements/types/_suspense.py`, `elements/types/_teleport.py`, `router/_lazy.py`, `router/_router.py`, `realtime/_sse.py`, `realtime/_ws.py`, `rpc/_client.py`, `rpc/_ws_client.py`, `worker/_composable.py`.
- **Testing Package (`packages/webcompy-testing/src/webcompy_testing/`)**: `_renderer.py` (explicitly binding non-live-client `ContextVar` state inside `TestRenderer.render` so headless component tests stay isolated when coexisting with a live-client context).
- **Docs App (`docs_app/`)**: Regenerated API reference (`documents/api_core_app_components.md`) and search index (`docs_search_index.py`) for `webcompy.utils.is_live_client` and `RenderContext.is_live_client`, plus `llms_preamble.md` review/sync.
- **Tests (`tests/`)**: New unit tests covering `is_live_client()` across all runtime modes, live-client `RenderContext` lifecycle/disposal, JS-callback fallback restoration, in-process coexistence of `TestRenderer` + `ServerRenderContext` + live-client custom `RenderContext`, worker-safe profile/lazy logging, and full existing unit + browser probe regression suite.
