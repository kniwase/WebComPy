# Delta for browser-api

## REMOVED Requirements

### Requirement: AJAX accesses fetch via port [REQ-BAPI-004]
**Reason**: Incorrectly stated FormData requests use raw `browser.fetch` with `to_js_object(headers)`; `ajax/_fetch.py` encodes `form_data` via pure-Python `encode_multipart` and routes through `FETCH_PORT_KEY`, reserving raw `browser.fetch` solely for `form_element` (`DomNodeRef`) with `FFI_PORT_KEY.to_js`.
**Migration**: Replaced by `Ajax requests route through FetchPort except form_element [REQ-BAPI-004]`.

### Requirement: Worker async scheduling runs on the browser worker event loop [REQ-BAPI-010]
**Reason**: Scenario title referenced a removed `"live-client worker render context"` hybrid runtime concept.
**Migration**: Replaced by `Worker async scheduling runs on the browser worker event loop [REQ-BAPI-010]`? Wait — reworded to `Compute worker async scheduling runs on the worker event loop [REQ-BAPI-010]`.

## MODIFIED Requirements

### Requirement: Direct Pyodide browser proxy exposes live window APIs lazily [REQ-BAPI-009]

- **Boundary**: `contract`

On the browser main thread, the lazy browser proxy SHALL expose `document`, `window`, `pyodide`, `fetch`, `FormData`, and live JS `window` properties on attribute access (and SHALL NOT expose `js`). Proxy initialization SHALL NOT enumerate JS globals or cache mutable properties at import time.

#### Scenario: [Contract] Accessing the document object

- **WHEN** `browser.document` is accessed in the browser
- **THEN** the actual `window.document` SHALL be returned so DOM methods like `createElement` and `getElementById` work directly

#### Scenario: [Contract] Initializing browser proxy avoids eager JS global enumeration

- **WHEN** the lazy browser proxy initializes on the browser main thread
- **THEN** initialization SHALL NOT iterate `dir(js)` or prefetch arbitrary `window` properties across the FFI boundary
- **AND** `pyodide` SHALL remain immediately available on `browser`, while `browser.js` SHALL raise `AttributeError`

#### Scenario: [Contract] Late-attached window globals resolve without stale caching

- **WHEN** a script assigns or replaces a property on `window` (for example `window.hljs`) after the proxy was initialized
- **THEN** reading that attribute SHALL return the current live JavaScript value
- **AND** `dir(browser)` SHALL include both module attributes and `dir(js)` names

### Requirement: ContextVar-scoped live-client runtime detection with three-value ENVIRONMENT [REQ-BAPI-011]

- **Boundary**: `api`

`is_live_client()` SHALL resolve by strict precedence: (1) the explicitly bound live-client context value, (2) `True` when `IS_BROWSER_MAIN` is `True`, (3) the fallback registered by an active undisposed `BrowserRenderContext`, otherwise `False`.

#### Scenario: [API] Main-thread direct Pyodide defaults to live-client mode

- **WHEN** `is_live_client()` runs on `"browser-main"` (`IS_BROWSER_MAIN` is `True`)
- **THEN** it SHALL return `True`

#### Scenario: [API] Compute browser Web Worker defaults to non-live-client mode

- **WHEN** `is_live_client()` runs on `"browser-worker"` (`IS_WORKER` is `True`) with no live-client render context
- **THEN** it SHALL return `False` while `ENVIRONMENT` remains `"browser-worker"`

#### Scenario: [API] Live-client render context inside a worker activates live-client mode across JS callbacks

- **WHEN** a `BrowserRenderContext` with live-client mode active runs in a non-main context
- **THEN** `is_live_client()` SHALL return `True` inside its context scope and across FFI callbacks where the context binding drops
- **AND** it SHALL return `False` once the context is disposed

#### Scenario: [API] Server render context and test renderer isolate live-client state

- **WHEN** a server render context or test renderer runs nested with a live-client render context
- **THEN** `is_live_client()` inside it SHALL return `False`

## ADDED Requirements

### Requirement: Ajax requests route through FetchPort except form_element [REQ-BAPI-004]

- **Boundary**: `contract`

`webcompy.ajax` SHALL encode `form_data` mappings via pure-Python multipart encoding and dispatch JSON, `body_data`, and `form_data` requests through `inject(FETCH_PORT_KEY)`. Only `form_element` (`DomNodeRef`) requests SHALL use raw `browser.fetch` with `browser.FormData` and `inject(FFI_PORT_KEY).to_js(headers)`.

#### Scenario: [Contract] Ajax dispatches JSON, bytes, and form_data via injected FetchPort

- **WHEN** a request with JSON, `body_data`, or `form_data` is sent
- **THEN** `inject(FETCH_PORT_KEY).fetch(...)` SHALL be called without accessing raw `browser.fetch`

#### Scenario: [Contract] Ajax uses raw browser FormData only for form_element

- **WHEN** a request with `form_element` is sent
- **THEN** raw `browser.fetch` SHALL be used with `browser.FormData` and headers converted through `inject(FFI_PORT_KEY).to_js(headers)`
- **AND** outside a browser environment it SHALL raise `WebComPyHttpClientException`

### Requirement: Compute worker async scheduling runs on the worker event loop [REQ-BAPI-010]

- **Boundary**: `contract`

Inside a browser compute Web Worker (`IS_WORKER` true), async scheduling SHALL execute on the active worker event loop without `asyncio.run()` or missing-context warnings, delegating to an injected `AsyncSchedulerPort` if `is_live_client()` is true.

#### Scenario: [Contract] Scheduling async work inside a compute Web Worker

- **WHEN** compute worker code schedules a coroutine while `IS_WORKER` is `True` and `is_live_client()` is `False`
- **THEN** the coroutine SHALL run on the active worker event loop until completion without `asyncio.run()` or missing-context warnings

#### Scenario: [Contract] Scheduling async work when a live-client scheduler port is active

- **WHEN** `IS_WORKER` is `True`, `is_live_client()` is `True`, and an async scheduler port is provided
- **THEN** scheduling SHALL delegate to the scheduler port so pending tasks can be awaited and drained
