# Spec Delta

## ADDED Requirements

### Requirement: Network Web API browser ports shall support Pyodide Web Worker global scope

`BrowserFetchPort`, `BrowserWebSocketPort`, and `BrowserEventSourcePort` in `webcompy.ports._browser` SHALL be instantiable and operational both on the PyScript main thread (`ENVIRONMENT == "pyscript"`) and inside a PyScript Pyodide Web Worker (`IS_EMSCRIPTEN == True` and `IS_WORKER == True`), resolving `fetch`, `Headers`, `AbortController`, `TextDecoder`, `WebSocket`, `EventSource`, and FFI proxy/conversion helpers from `DedicatedWorkerGlobalScope` when `_raw_browser` is `None`. Instantiating any of the three ports in CPython or in server-side Emscripten runtimes (`IS_EMSCRIPTEN == True`, `IS_WORKER == False`, `ENVIRONMENT == "other"`) SHALL continue to raise `WebComPyException`.

#### Scenario: BrowserFetchPort, BrowserWebSocketPort, and BrowserEventSourcePort operate in a PyScript Web Worker
- **WHEN** `BrowserFetchPort()`, `BrowserWebSocketPort()`, or `BrowserEventSourcePort()` is constructed inside a Pyodide Web Worker (`IS_EMSCRIPTEN == True`, `IS_WORKER == True`, `ENVIRONMENT == "other"`)
- **THEN** instantiation SHALL succeed without accessing `window` or `document` and operations SHALL delegate to the worker global `fetch`, `WebSocket`, and `EventSource` APIs

#### Scenario: Server-side Emscripten still rejects browser network ports
- **WHEN** `BrowserFetchPort()`, `BrowserWebSocketPort()`, or `BrowserEventSourcePort()` is constructed in a server-side Emscripten runtime (`IS_EMSCRIPTEN == True`, `IS_WORKER == False`, `ENVIRONMENT == "other"`) or standard CPython
- **THEN** `WebComPyException` SHALL be raised

### Requirement: Remote UI and worker-hosted port implementations shall exist in core

`webcompy.ports._remote` SHALL provide `RemoteDOMPort` (`DOMPort`), `RemoteHistoryPort` (`HistoryPort`), `RemoteCustomElementPort` (`CustomElementPort`), `WorkerAsyncSchedulerPort` (`AsyncSchedulerPort`), `WorkerFFIPort` (`FFIPort`), `WorkerHostPort` (`HostPort`), and `BrokeredWorkerPort` (`WorkerPort`) without importing `Component` classes or `webcompy_server`. `WorkerAsyncSchedulerPort.await_pending(only_render=True)` SHALL await only tasks scheduled with `schedule(coro, render=True)` while leaving non-render background tasks unblocked.

#### Scenario: WorkerAsyncSchedulerPort drains render tasks without blocking on background pumps
- **WHEN** a never-ending background task is scheduled via `scheduler.schedule(pump(), render=False)` alongside a hydration task scheduled via `scheduler.schedule(render_step(), render=True)` on `WorkerAsyncSchedulerPort`
- **THEN** `await scheduler.await_pending(only_render=True)` SHALL complete as soon as `render_step()` finishes without waiting for `pump()`
