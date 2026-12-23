# Spec Delta

## ADDED Requirements

### Requirement: Browser API access shall be gated with explicit checks [REQ-BAPI-001]

- **Boundary**: `api`

Framework code that uses browser APIs SHALL gate access on `IS_BROWSER_MAIN` (or `IS_BROWSER` / `IS_WORKER` where worker-safe) or on the lazy browser proxy being non-`None`. Code that cannot run without browser APIs SHALL raise `AssertionError` when the proxy is absent instead of accessing JS globals.

#### Scenario: [API] Creating a DOM element without a browser proxy

- **WHEN** framework code creates a DOM element while the lazy browser proxy is `None` (server or worker runtime)
- **THEN** direct browser API access SHALL raise `AssertionError` before any JS global is accessed
- **AND** element creation SHALL proceed through the injected server DOM port as a virtual node

### Requirement: Element system accesses DOMPort [REQ-BAPI-002]

- **Boundary**: `contract`

The elements package SHALL obtain DOM, FFI, and host port references through `inject(...)` with the public port keys rather than importing the lazy browser proxy. Runtime branching SHALL use `IS_BROWSER_MAIN` (or `is_live_client()` where context-scoped) instead of proxy truthiness.

#### Scenario: [Contract] Element creates DOM element via port

- **WHEN** an element node is created and `IS_BROWSER_MAIN` is `True`
- **THEN** `inject(DOM_PORT_KEY).create_element(tag)` SHALL be called
- **AND** on the server the injected server DOM port SHALL create a virtual node instead

#### Scenario: [Contract] Event handler creates proxy via FFIPort

- **WHEN** an element registers an event handler and `IS_BROWSER_MAIN` is `True`
- **THEN** `inject(FFI_PORT_KEY).create_proxy(handler)` SHALL be called
- **AND** otherwise the raw Python handler SHALL be returned

#### Scenario: [Contract] SwitchElement schedules macro task via port

- **WHEN** a conditional element has deferred callbacks and `IS_BROWSER_MAIN` is `True`
- **THEN** `inject(HOST_PORT_KEY).schedule_macro_task(callback)` SHALL be called

#### Scenario: [Contract] RepeatElement uses environment flags for runtime branching

- **WHEN** a repeat element attaches or updates its DOM range
- **THEN** `IS_BROWSER_MAIN` SHALL decide the branch instead of proxy truthiness
- **AND** observable rendering behavior SHALL be identical across both branches

### Requirement: JavaScript proxy objects shall be created and destroyed [REQ-BAPI-003]

- **Boundary**: `contract`

Browser ports SHALL create JS proxies through `pyodide.ffi` (`create_proxy`, `create_once_callable`, `to_js`, `jsnull`) and the `js` module. `BrowserFFIPort.to_js()` SHALL default to `dict_converter=js.Object.fromEntries` via the shared conversion helper. Every created proxy SHALL be destroyed on cleanup.

#### Scenario: [Contract] Registering an event handler

- **WHEN** a DOM event handler is registered
- **THEN** the handler SHALL be wrapped with `pyodide.ffi.create_proxy()`
- **AND** when the element is removed, `destroy()` SHALL be called on the proxy

#### Scenario: [Contract] Cleanup on element removal

- **WHEN** an element with registered event handlers is removed from the DOM
- **THEN** `removeEventListener` SHALL be called for each handler
- **AND** each proxy SHALL be destroyed to release the JavaScript reference

#### Scenario: [Contract] Event and binding FFI calls succeed under the pinned Pyodide runtime

- **WHEN** overlay focus trapping, history state push/replace, custom element binding, or a FormData fetch with converted headers executes under the pinned Pyodide runtime
- **THEN** no `DestroyedProxyError`, `DataCloneError`, undefined binding, or invalid header conversion SHALL occur

### Requirement: AJAX accesses fetch via port [REQ-BAPI-004]

- **Boundary**: `contract`

The `webcompy.ajax` module SHALL obtain HTTP functionality through `inject(FETCH_PORT_KEY)` instead of the raw lazy browser proxy, except for FormData requests. FormData requests SHALL use the raw proxy with headers converted by the shared object conversion until a FormData-capable port exists.

#### Scenario: [Contract] Ajax uses injected FetchPort

- **WHEN** a request with a JSON or string body is sent
- **THEN** `inject(FETCH_PORT_KEY).fetch(...)` SHALL be called instead of raw `browser.fetch(...)`

#### Scenario: [Contract] Ajax uses raw browser for FormData

- **WHEN** a request with a FormData body is sent
- **THEN** raw `browser.fetch` SHALL be used directly with `browser.FormData` and headers converted through `to_js_object(headers)`

### Requirement: Effect scheduling uses HostPort.schedule_macro_task [REQ-BAPI-005]

- **Boundary**: `contract`

The signal effect system SHALL schedule deferred effect flushes through `inject(HOST_PORT_KEY).schedule_macro_task(...)`. If port injection fails, the pending effect SHALL run synchronously instead of being dropped.

#### Scenario: [Contract] Effects scheduled via port

- **WHEN** an effect is scheduled on the browser main thread (`IS_BROWSER_MAIN` is `True`)
- **THEN** the flush SHALL be deferred through `inject(HOST_PORT_KEY).schedule_macro_task(...)`
- **AND** if injection fails, the effect SHALL run synchronously

### Requirement: HostPort provides window-level operations [REQ-BAPI-006]

- **Boundary**: `contract`

`HostPort` SHALL provide `schedule_macro_task`, `create_js_global_getter`, and `add_window_event_listener` for window-level operations, separate from `DOMPort` document-level operations. On the server, macro-task callbacks SHALL execute synchronously, window listener registration SHALL return a no-op cleanup, and global getters SHALL remain inert.

#### Scenario: [Contract] schedule_macro_task deferred via HostPort

- **WHEN** framework code calls `host_port.schedule_macro_task(callback)`
- **THEN** in the browser the callback SHALL be deferred via `window.setTimeout(callback, 0)`
- **AND** on the server the callback SHALL execute synchronously before the call returns

#### Scenario: [Contract] add_window_event_listener registers window listeners

- **WHEN** framework code calls `host_port.add_window_event_listener("resize", handler)`
- **THEN** in the browser the handler SHALL be invoked when the window fires a `resize` event
- **AND** the returned cleanup function SHALL remove the listener when called
- **AND** on the server the call SHALL return a no-op cleanup function

#### Scenario: [Contract] create_js_global_getter resolves window globals

- **WHEN** `create_js_global_getter("hljs")` is called in the browser
- **THEN** the returned zero-argument function SHALL resolve `hljs` via `getattr(window, "hljs", None)`
- **AND** if `wrapper` is provided, it SHALL always be called receiving the resolved global or `None`
- **AND** if the global is missing and no `wrapper` is provided, the result SHALL be `None` or the supplied `default`

#### Scenario: [Contract] create_js_global_getter returns default on server

- **WHEN** `create_js_global_getter("hljs")` is called on the server (SSG)
- **THEN** the returned zero-argument function SHALL return `None` or `default` if provided
- **AND** if `wrapper` is provided, it SHALL be called with `None`

#### Scenario: [Contract] DOMPort no longer carries schedule_macro_task

- **WHEN** code inspects the `DOMPort` ABC
- **THEN** `schedule_macro_task` SHALL NOT be present on `DOMPort`

### Requirement: BrowserHistoryPort shall convert JavaScript history state to Python dicts [REQ-BAPI-007]

- **Boundary**: `contract`

When reading `window.history.state` during `popstate` handling or window state synchronization, `BrowserHistoryPort` SHALL convert non-null JS proxy values to Python mappings through the JS `to_py` conversion. Null, undefined, or non-mapping state SHALL normalize to `None`.

#### Scenario: [Contract] Popstate with non-null JSON history state

- **WHEN** the user triggers browser Back/Forward (`popstate`) onto an entry whose `window.history.state` is a JavaScript object created by `pushState`
- **THEN** `BrowserHistoryPort` SHALL extract the state as a Python `dict` without raising `AttributeError`
- **AND** the router SHALL navigate to the restored path

#### Scenario: [Contract] Refreshing from window when history.state is non-dict

- **WHEN** window state refresh runs and `window.history.state` is null or a non-object JS value
- **THEN** `BrowserHistoryPort` SHALL normalize the state to `None` without raising an exception

### Requirement: Three-value browser environment detection at import time [REQ-BAPI-008]

- **Boundary**: `api`

`IS_EMSCRIPTEN`, `ENVIRONMENT`, `IS_BROWSER`, `IS_BROWSER_MAIN`, `IS_WORKER`, and `IS_SERVER` SHALL be computed at import time from the active runtime. `ENVIRONMENT` SHALL be exactly one of `"browser-main"`, `"browser-worker"`, or `"server"`. Main-thread DOM modules SHALL gate on `IS_BROWSER_MAIN` and worker-safe modules on `IS_WORKER`.

#### Scenario: [API] Running on the browser main thread

- **WHEN** `platform.system()` is `"Emscripten"` with `js.window` and `js.document` present
- **THEN** `IS_EMSCRIPTEN`, `IS_BROWSER`, and `IS_BROWSER_MAIN` SHALL be `True`, `IS_WORKER` SHALL be `False`, `ENVIRONMENT` SHALL be `"browser-main"`, and the lazy browser proxy SHALL be live

#### Scenario: [API] Running inside a browser Web Worker

- **WHEN** `platform.system()` is `"Emscripten"` with `WorkerGlobalScope` or a worker-host marker present
- **THEN** `IS_EMSCRIPTEN`, `IS_BROWSER`, and `IS_WORKER` SHALL be `True`, `IS_BROWSER_MAIN` SHALL be `False`, `ENVIRONMENT` SHALL be `"browser-worker"`, and the lazy browser proxy SHALL be `None`

#### Scenario: [API] Running on a standard Python server

- **WHEN** `platform.system()` is not `"Emscripten"`
- **THEN** `IS_EMSCRIPTEN` and `IS_BROWSER` SHALL be `False`, `IS_SERVER` SHALL be `True`, `ENVIRONMENT` SHALL be `"server"`, and the lazy browser proxy SHALL be `None`

#### Scenario: [API] Running on non-browser Emscripten SSR

- **WHEN** `platform.system()` is `"Emscripten"` without `window`/`document` or `WorkerGlobalScope`
- **THEN** `IS_EMSCRIPTEN` and `IS_SERVER` SHALL be `True`, `IS_WORKER` SHALL be `False`, `ENVIRONMENT` SHALL be `"server"`, and the lazy browser proxy SHALL be `None`
- **AND** components and SSR rendering SHALL take server-side code paths rather than browser hydration/DOM paths

### Requirement: Direct Pyodide browser proxy exposes live window APIs lazily [REQ-BAPI-009]

- **Boundary**: `contract`

On the browser main thread, the lazy browser proxy SHALL expose `document`, `window`, `pyodide`, `fetch`, `FormData`, and live JS `window` properties on attribute access. Proxy initialization SHALL NOT enumerate JS globals or cache mutable properties at import time.

#### Scenario: [Contract] Accessing the document object

- **WHEN** `browser.document` is accessed in the browser
- **THEN** the actual `window.document` SHALL be returned so DOM methods like `createElement` and `getElementById` work directly

#### Scenario: [Contract] Initializing browser proxy avoids eager JS global enumeration

- **WHEN** the lazy browser proxy initializes on the browser main thread
- **THEN** initialization SHALL NOT iterate `dir(js)` or prefetch arbitrary `window` properties across the FFI boundary
- **AND** `js` and `pyodide` SHALL remain immediately available on `browser`

#### Scenario: [Contract] Late-attached window globals resolve without stale caching

- **WHEN** a script assigns or replaces a property on `window` (for example `window.hljs`) after the proxy was initialized
- **THEN** reading that attribute SHALL return the current live JavaScript value
- **AND** `dir(browser)` SHALL include both module attributes and `dir(js)` names

### Requirement: Worker async scheduling runs on the browser worker event loop [REQ-BAPI-010]

- **Boundary**: `contract`

Inside a browser Web Worker, worker async scheduling SHALL delegate to the injected async scheduler port when a live-client context is active and a scheduler is provided. Otherwise the coroutine SHALL run on the active worker event loop without `asyncio.run()` or missing-context warnings.

#### Scenario: [Contract] Scheduling async work inside a browser Web Worker

- **WHEN** compute worker code schedules a coroutine while `IS_WORKER` is `True` and `is_live_client()` is `False`
- **THEN** the coroutine SHALL run on the active worker event loop until completion without `asyncio.run()` or missing-context warnings

#### Scenario: [Contract] Scheduling async work inside a live-client worker render context

- **WHEN** `IS_WORKER` is `True`, `is_live_client()` is `True`, and an async scheduler port is provided
- **THEN** scheduling SHALL delegate to the scheduler port so pending tasks can be awaited and drained

### Requirement: ContextVar-scoped live-client runtime detection with three-value ENVIRONMENT [REQ-BAPI-011]

- **Boundary**: `api`

`is_live_client()` SHALL resolve by strict precedence: (1) the explicitly bound live-client context value, (2) `True` when `IS_BROWSER_MAIN` is `True`, (3) the fallback registered by an active undisposed live-client render context, otherwise `False`.

#### Scenario: [API] Main-thread direct Pyodide defaults to live-client mode

- **WHEN** `is_live_client()` runs on `"browser-main"` (`IS_BROWSER_MAIN` is `True`)
- **THEN** it SHALL return `True`

#### Scenario: [API] Compute browser Web Worker defaults to non-live-client mode

- **WHEN** `is_live_client()` runs on `"browser-worker"` (`IS_WORKER` is `True`) with no live-client render context
- **THEN** it SHALL return `False` while `ENVIRONMENT` remains `"browser-worker"`

#### Scenario: [API] Live-client render context inside a worker activates live-client mode across JS callbacks

- **WHEN** a render context with live-client mode active runs inside a non-main-thread runtime (such as a Pyodide Web Worker)
- **THEN** `is_live_client()` SHALL return `True` inside its context scope and across FFI callbacks where the context binding drops
- **AND** it SHALL return `False` once the context is disposed

#### Scenario: [API] Server render context and test renderer isolate live-client state

- **WHEN** a server render context or test renderer runs nested with a live-client render context
- **THEN** `is_live_client()` inside it SHALL return `False`

### Requirement: Logging routes to js.console in browser and worker runtimes [REQ-BAPI-012]

- **Boundary**: `api`

The `webcompy.logging` module SHALL route `debug`, `info`, `warn`, `warning`, and `error` calls to the JS console when `IS_BROWSER_MAIN` or `IS_WORKER` is `True`, without accessing `window` in workers. On the server it SHALL route to the `uvicorn` logger.

#### Scenario: [API] Logging outputs to browser console

- **WHEN** any logging level (`debug`, `info`, `warn`, `error`) is called in the browser main-thread environment
- **THEN** it SHALL output via the corresponding method on the JS console

#### Scenario: [API] Logging inside a browser Web Worker uses worker console

- **WHEN** logging is imported and called inside a browser Web Worker
- **THEN** output SHALL go through the worker JS console without accessing `window`

## REMOVED Requirements

### Requirement: Browser API access shall be gated with explicit checks
**Reason**: Refreshed with a REQ-BAPI identifier, a single Boundary, and the verified assertion-based failure behavior.
**Migration**: Replaced by REQ-BAPI-001 in the ADDED Requirements of this delta.

### Requirement: Element system accesses DOMPort
**Reason**: Refreshed with a REQ-BAPI identifier and a single Boundary; private element internals scrubbed.
**Migration**: Replaced by REQ-BAPI-002 in the ADDED Requirements of this delta.

### Requirement: JavaScript proxy objects shall be created and destroyed properly
**Reason**: Refreshed with a REQ-BAPI identifier; vague wording and private file references scrubbed.
**Migration**: Replaced by REQ-BAPI-003 in the ADDED Requirements of this delta.

### Requirement: AJAX accesses fetch via port
**Reason**: Refreshed with a REQ-BAPI identifier and a single Boundary; private module paths scrubbed.
**Migration**: Replaced by REQ-BAPI-004 in the ADDED Requirements of this delta.

### Requirement: Effect scheduling uses HostPort.schedule_macro_task
**Reason**: Refreshed with a REQ-BAPI identifier and a single Boundary; private scheduler internals scrubbed.
**Migration**: Replaced by REQ-BAPI-005 in the ADDED Requirements of this delta.

### Requirement: HostPort provides window-level operations
**Reason**: Refreshed with a REQ-BAPI identifier and a single Boundary.
**Migration**: Replaced by REQ-BAPI-006 in the ADDED Requirements of this delta.

### Requirement: BrowserHistoryPort shall safely convert JavaScript history state to Python dicts
**Reason**: Refreshed with a REQ-BAPI identifier; vague wording scrubbed and the verified `to_py` conversion stated.
**Migration**: Replaced by REQ-BAPI-007 in the ADDED Requirements of this delta.

### Requirement: Three-value browser environment detection at import time
**Reason**: Refreshed with a REQ-BAPI identifier and a single Boundary; legacy runtime wording and private file references scrubbed.
**Migration**: Replaced by REQ-BAPI-008 in the ADDED Requirements of this delta.

### Requirement: Direct Pyodide browser proxy exposes live window APIs lazily
**Reason**: Refreshed with a REQ-BAPI identifier and a single Boundary; private proxy class and module paths scrubbed.
**Migration**: Replaced by REQ-BAPI-009 in the ADDED Requirements of this delta.

### Requirement: Worker async scheduling runs on the browser worker event loop
**Reason**: Refreshed with a REQ-BAPI identifier and a single Boundary; private async internals scrubbed.
**Migration**: Replaced by REQ-BAPI-010 in the ADDED Requirements of this delta.

### Requirement: ContextVar-scoped live-client runtime detection with three-value ENVIRONMENT
**Reason**: Refreshed with a REQ-BAPI identifier and a single Boundary.
**Migration**: Replaced by REQ-BAPI-011 in the ADDED Requirements of this delta.

### Requirement: Logging routes to js.console in browser and worker runtimes
**Reason**: Refreshed with a REQ-BAPI identifier and a single Boundary; legacy runtime wording scrubbed.
**Migration**: Replaced by REQ-BAPI-012 in the ADDED Requirements of this delta.
