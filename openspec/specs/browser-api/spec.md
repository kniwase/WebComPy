# Browser API Abstraction

## Purpose

WebComPy applications need to interact with browser APIs — the DOM, event system, fetch, history, and more. These APIs only exist in the browser environment, but the same Python codebase must also run on the server for static site generation. The browser API abstraction layer solves this by providing a `browser` object that is `None` on the server and a dynamic proxy in the browser, allowing all browser-dependent code to be gated behind a simple `if browser:` check.

## Requirements

### Requirement: Browser API access shall be gated with explicit checks
All code that uses browser APIs SHALL check `if browser:` or `IS_BROWSER_MAIN` (or `IS_BROWSER` / `IS_WORKER` where worker-safe) before accessing browser-dependent functionality. Code that cannot function without browser APIs SHALL raise a clear error when `browser` is `None` or `IS_BROWSER_MAIN` is `False`.

#### Scenario: Creating a DOM element
- **WHEN** the framework attempts to create a DOM element
- **AND** `browser` is `None` (server or non-main-thread environment)
- **THEN** `WebComPyException` with message "Not in Browser environment." SHALL be raised

### Requirement: Element system accesses DOMPort
The elements package SHALL obtain DOM port references through `inject(DOM_PORT_KEY)` from the DI system rather than importing `browser` directly. Legacy `ENVIRONMENT == "pyscript"` checks in elements SHALL use `IS_BROWSER_MAIN` (or `is_live_client()` where context-scoped).

#### Scenario: Element creates DOM element via port
- **WHEN** `ElementBase._create_node()` needs to create a DOM element
- **THEN** it SHALL call `inject(DOM_PORT_KEY).create_element(self._tag_name)` when `IS_BROWSER_MAIN` is `True`
- **AND** raise `WebComPyException` otherwise

#### Scenario: Event handler creates proxy via FFIPort
- **WHEN** `_generate_event_handler()` creates an event handler
- **THEN** it SHALL call `inject(FFI_PORT_KEY).create_proxy(handler)` when `IS_BROWSER_MAIN` is `True`
- **AND** return the raw Python handler otherwise

#### Scenario: SwitchElement schedules macro task via port
- **WHEN** `SwitchElement._refresh()` has deferred callbacks
- **THEN** it SHALL call `inject(HOST_PORT_KEY).schedule_macro_task(callback)` when `IS_BROWSER_MAIN` is `True`

#### Scenario: RepeatElement uses ENVIRONMENT for runtime branching
- **WHEN** `RepeatElement._on_set_parent()` or `_update_dom_range()` runs
- **THEN** it SHALL use `IS_BROWSER_MAIN` instead of `browser` truthiness checks
- **AND** behavior SHALL be identical to the pre-port implementation

### Requirement: JavaScript proxy objects shall be created and destroyed properly
Browser ports SHALL use `pyodide.ffi` (`create_proxy`, `create_once_callable`, `to_js`, `jsnull`) and `js` directly (removing `_pyscript.py` and cleaning up `_raw.pyi`), defaulting `BrowserFFIPort.to_js()` to `dict_converter=js.Object.fromEntries`. All four verified Pyodide `314.0.3` FFI fixes SHALL be applied and proxies destroyed on cleanup.

#### Scenario: Registering an event handler
- **WHEN** a DOM event handler is registered
- **THEN** the handler SHALL be wrapped with `pyodide.ffi.create_proxy()`
- **AND** when the element is removed, `destroy()` SHALL be called on the proxy

#### Scenario: Cleanup on element removal
- **WHEN** an element with registered event handlers is removed from the DOM
- **THEN** `removeEventListener` SHALL be called for each handler
- **AND** each proxy SHALL be `destroy()`ed to release the JavaScript reference

#### Scenario: Event and binding FFI calls succeed under Pyodide 314.0.3
- **WHEN** overlay focus trapping (`_overlay_utils.py:276,283`), history state push/replace (`_history.py:63,66`), custom element binding (`_ffi.py:30-31` & `_custom_element.py:121`), or FormData fetch (`_fetch.py:262,265` converting headers via `to_js_object` instead of `create_proxy`) executes under Pyodide `314.0.3`
- **THEN** no `DestroyedProxyError`, `DataCloneError`, undefined `notify` binding, or invalid `fetch` headers proxy conversion occurs

### Requirement: AJAX accesses fetch via port
The `webcompy.ajax` module SHALL obtain HTTP functionality through `inject(FETCH_PORT_KEY)` rather than raw `browser.fetch`, except for FormData requests which SHALL fall back to raw `browser` directly (converting headers with `to_js_object(req_headers)`) until a FormData-capable port exists.

#### Scenario: Ajax uses injected FetchPort
- **WHEN** `webcompy.ajax._fetch` performs an HTTP request with JSON or string body
- **THEN** it SHALL call `inject(FETCH_PORT_KEY).fetch(...)` instead of raw `browser.fetch(...)`

#### Scenario: Ajax uses raw browser for FormData
- **WHEN** `webcompy.ajax._fetch` performs an HTTP request with FormData body
- **THEN** it SHALL use raw `browser.fetch` directly with `browser.FormData` and `to_js_object(req_headers)`

### Requirement: Effect scheduling uses HostPort.schedule_macro_task
The signal effect system SHALL schedule deferred callbacks through `inject(HOST_PORT_KEY).schedule_macro_task()`.

#### Scenario: Effects scheduled via port
- **WHEN** `_schedule_effect` runs on the browser main thread (`IS_BROWSER_MAIN == True`)
- **THEN** it SHALL use `inject(HOST_PORT_KEY).schedule_macro_task(_flush_pending_effects)`
- **AND** fall back to synchronous execution if injection fails

### Requirement: HostPort provides window-level operations
A `HostPort` SHALL provide the `schedule_macro_task`, `create_js_global_getter`, and `add_window_event_listener` methods for window-level operations, separate from `DOMPort`'s document-level operations.

#### Scenario: schedule_macro_task deferred via HostPort
- **WHEN** framework code calls `host_port.schedule_macro_task(callback)`
- **THEN** in the browser, the callback SHALL be deferred via `window.setTimeout(callback, 0)`
- **AND** in the server, the call SHALL be a no-op

#### Scenario: add_window_event_listener registers window listeners
- **WHEN** framework code calls `host_port.add_window_event_listener("resize", handler)`
- **THEN** in the browser, the handler SHALL be invoked when the window fires a `resize` event
- **AND** the returned cleanup function SHALL remove the listener when called
- **AND** in the server, the call SHALL return a no-op cleanup function

#### Scenario: create_js_global_getter resolves window globals
- **WHEN** `create_js_global_getter("hljs")` is called in the browser
- **THEN** the returned zero-arg function SHALL resolve `hljs` from the window object via `getattr(window, "hljs", None)`
- **AND** if `wrapper` is provided, the wrapper function SHALL always be called — receiving the resolved global (or `None` if missing)
- **AND** if the global is missing and no `wrapper` is provided, the result SHALL be `None` (or `default`, if provided)

#### Scenario: create_js_global_getter returns default on server
- **WHEN** `create_js_global_getter("hljs")` is called on the server (SSG)
- **THEN** the returned zero-arg function SHALL return `None` (or `default`, if provided)
- **AND** if `wrapper` is provided, it SHALL be called with `None` (the global is always missing on the server)

#### Scenario: DOMPort no longer carries schedule_macro_task
- **WHEN** code inspects `DOMPort` ABC
- **THEN** `schedule_macro_task` SHALL NOT be present

### Requirement: BrowserHistoryPort shall safely convert JavaScript history state to Python dicts
When reading `window.history.state` during `popstate` events (`_on_popstate`) or window state synchronization (`refresh_from_window`), `BrowserHistoryPort` SHALL convert non-null JavaScript proxy values to Python mappings via `pyodide.ffi` conversion rather than invoking `.to_dict()`, and SHALL fall back to `None` when the state is null, undefined, or not a mapping.

#### Scenario: Popstate with non-null JSON history state
- **WHEN** the user triggers browser Back/Forward (`popstate`) onto an entry whose `window.history.state` is a JavaScript object created by `pushState`
- **THEN** `BrowserHistoryPort` SHALL extract the state as a Python `dict` without raising `AttributeError`
- **AND** the router SHALL navigate to the restored path cleanly

#### Scenario: Refreshing from window when history.state is non-dict
- **WHEN** `refresh_from_window()` runs and `window.history.state` is null or a non-object JS value
- **THEN** `BrowserHistoryPort` SHALL normalize state to `None` without raising an exception

### Requirement: Three-value browser environment detection at import time
The framework SHALL compute `IS_EMSCRIPTEN`, `ENVIRONMENT: Final[Literal["browser-main", "browser-worker", "server"]]`, `IS_BROWSER`, `IS_BROWSER_MAIN`, `IS_WORKER`, and `IS_SERVER` at import time without importing `pyscript`. Main-thread DOM modules (17 files) SHALL gate on `IS_BROWSER_MAIN`, while `aio/_aio.py:78` and `ports/_browser/_globals.py:111` preserve worker-safe branching.

#### Scenario: Running on the browser main thread
- **WHEN** `platform.system() == "Emscripten"` with `js.window` and `js.document` present
- **THEN** `IS_EMSCRIPTEN`, `IS_BROWSER`, and `IS_BROWSER_MAIN` SHALL be `True`, `IS_WORKER` SHALL be `False`, `ENVIRONMENT` SHALL be `"browser-main"`, and `browser` SHALL be a live proxy

#### Scenario: Running inside a browser Web Worker
- **WHEN** `platform.system() == "Emscripten"` with `WorkerGlobalScope` or `globalThis.__webcompy_worker_host__` present
- **THEN** `IS_EMSCRIPTEN`, `IS_BROWSER`, and `IS_WORKER` SHALL be `True`, `IS_BROWSER_MAIN` SHALL be `False`, `ENVIRONMENT` SHALL be `"browser-worker"`, and `browser` SHALL be `None`

#### Scenario: Running on a standard Python server
- **WHEN** `platform.system() != "Emscripten"`
- **THEN** `IS_EMSCRIPTEN` and `IS_BROWSER` SHALL be `False`, `IS_SERVER` SHALL be `True`, `ENVIRONMENT` SHALL be `"server"`, and `browser` SHALL be `None`

#### Scenario: Running on non-browser Emscripten SSR
- **WHEN** `platform.system() == "Emscripten"` without `window`/`document` or `WorkerGlobalScope`
- **THEN** `IS_EMSCRIPTEN` and `IS_SERVER` SHALL be `True`, `IS_WORKER` SHALL be `False`, `ENVIRONMENT` SHALL be `"server"`, and `browser` SHALL be `None`
- **AND** components and SSR rendering SHALL take server-side code paths rather than browser hydration/DOM paths

### Requirement: Direct Pyodide browser proxy exposes live window APIs lazily
When running on the browser main thread, `browser` (`ports/_browser/_raw.py`, replacing retired `_pyscript.py`) SHALL lazily expose `document`, `window`, `pyodide`, `fetch`, `FormData`, and live JS `window` properties via `__getattr__` without iterating `dir(js)` at import time or caching mutable properties.

#### Scenario: Accessing the document object
- **WHEN** `browser.document` is accessed in the browser
- **THEN** the actual `window.document` SHALL be returned so DOM methods like `createElement` and `getElementById` work directly

#### Scenario: Initializing browser proxy avoids eager dir(js) enumeration
- **WHEN** `webcompy.ports._browser._raw` initializes on the browser main thread
- **THEN** initialization SHALL NOT iterate over `dir(js)` or prefetch arbitrary `window` properties across the FFI boundary
- **AND** `js` and `pyodide` SHALL remain immediately available on `browser`

#### Scenario: Late-attached window globals resolve without stale caching
- **WHEN** a third-party or plugin script assigns or replaces a property on `window` (for example `window.hljs`) after `browser` was initialized
- **THEN** reading `getattr(browser, "hljs")` SHALL return the current live JavaScript value and `dir(browser)` SHALL include both module attributes and `dir(js)` names

### Requirement: Worker async scheduling runs on the browser worker event loop
Inside a browser Web Worker (`IS_WORKER == True`), `webcompy.aio._aio.aio_run` and `_aio_run_task` SHALL delegate to `ASYNC_SCHEDULER_PORT_KEY` when `is_live_client()` is `True` and a scheduler is provided, and otherwise schedule directly onto the running worker event loop without `RenderContext` warnings or `asyncio.run()`.

#### Scenario: Scheduling async work inside a browser Web Worker
- **WHEN** compute worker code calls `aio_run` while `IS_WORKER` is `True` and `is_live_client()` is `False`
- **THEN** the coroutine runs on the active worker event loop and is retained until completion without `asyncio.run()` or missing-context warnings

#### Scenario: Scheduling async work inside a live-client worker RenderContext
- **WHEN** `aio_run` runs while `IS_WORKER` is `True`, `is_live_client()` is `True`, and an `AsyncSchedulerPort` is provided
- **THEN** `aio_run` delegates to `AsyncSchedulerPort.schedule()` so `await scheduler.await_pending()` tracks and drains the task

### Requirement: ContextVar-scoped live-client runtime detection with three-value ENVIRONMENT
`webcompy.utils.is_live_client() -> bool` SHALL resolve by strict precedence: (1) bound live-client `ContextVar`; (2) `True` if `IS_BROWSER_MAIN` is `True`; (3) active undisposed live-client `RenderContext` stack fallback, or `False` otherwise.

#### Scenario: Main-thread direct Pyodide defaults to live-client mode
- **WHEN** `is_live_client()` runs on `"browser-main"` (`IS_BROWSER_MAIN == True`)
- **THEN** it SHALL return `True`

#### Scenario: Compute browser Web Worker defaults to non-live-client mode
- **WHEN** `is_live_client()` runs on `"browser-worker"` (`IS_WORKER == True`) with no live-client `RenderContext`
- **THEN** it SHALL return `False` while `ENVIRONMENT` remains `"browser-worker"`

#### Scenario: Live-client RenderContext inside a worker activates live-client mode across JS callbacks
- **WHEN** a `RenderContext` subclass with `is_live_client == True` is active inside a non-main-thread runtime (such as a Pyodide Web Worker)
- **THEN** `is_live_client()` SHALL return `True` both inside its `ContextVar` scope and across FFI callbacks where `ContextVar` bindings drop, returning `False` once disposed

#### Scenario: ServerRenderContext and TestRenderer isolate live-client state
- **WHEN** `ServerRenderContext` or `TestRenderer.render()` runs concurrently or nested with a live-client `RenderContext`
- **THEN** `is_live_client()` inside them SHALL return `False`

### Requirement: Logging routes to js.console in browser and worker runtimes
The `webcompy.logging` module SHALL route log calls (`debug`, `info`, `warn`, `warning`, `error`) directly to `js.console` when `IS_BROWSER_MAIN` or `IS_WORKER` is `True` (without importing `pyscript` or accessing `window` in workers), and to the `uvicorn` logger when `IS_SERVER` is `True`.

#### Scenario: Logging outputs to browser console
- **WHEN** any logging level (`debug`, `info`, `warn`, `error`) is called in the browser main-thread environment
- **THEN** it SHALL output via the corresponding method on `js.console` without importing `pyscript`

#### Scenario: Logging inside a browser Web Worker uses worker console without COOP/COEP
- **WHEN** `webcompy.logging` is imported and any logging level is called inside a browser Web Worker without COOP/COEP headers
- **THEN** it SHALL output via worker `js.console` without accessing `window` or raising a `SharedArrayBuffer` error
