# Proposal

## Why

Running typed WebComPy RPC procedures inside non-COI (`SharedArrayBuffer`-free) Pyodide Web Workers requires resolving two foundational blockers in the core framework and server packages:

1. **Worker runtime misidentification and main-thread crashes**: `webcompy.utils._environment` currently sets `ENVIRONMENT = "pyscript"` whenever `platform.system() == "Emscripten"` and `pyscript` is importable. Because PyScript's Pyodide Web Workers satisfy both conditions while lacking `window`, `document`, DOM ports, and `RenderContext`, importing `webcompy` inside a worker crashes in `webcompy.logging` (`pyscript.context.window.console`) or enters main-thread DOM/hydration/DI-warning paths. In addition, non-COI `PyWorker` (`sync_main_only=True`) and `MessageChannel` port transfer on pinned PyScript (`2026.7.3`) must be codified as a hard-gate browser probe before building higher-level worker abstractions.
2. **Server coupling around transport-neutral JSON-RPC logic**: Client envelope helpers (`_encode_params`, `_resolve_single`) currently reside inside the HTTP-specific `webcompy.rpc._client` module and are imported privately by `_ws_client.py` and `_contracts.py`, while the JSON-RPC 2.0 dispatcher and stream execution core (`dispatch_payload`, `_process_entry`, `_classify_stream_call`, `_StreamCall`, `_ensure_async_iter`, `_decode_params`) reside in server-only `webcompy_server.rpc._dispatcher` despite having zero Starlette or ASGI dependencies.

## What Changes

- **Worker Environment Detection, Logging, and Async Scheduling (`browser-api`)**:
  - Add `IS_WORKER: Final[bool]` to `webcompy.utils._environment` and re-export it from `webcompy.utils` (`True` when running inside a PyScript Web Worker via `pyscript.RUNNING_IN_WORKER`, `False` otherwise).
  - Restrict `ENVIRONMENT == "pyscript"` strictly to main-thread PyScript runtimes (`IS_EMSCRIPTEN and _has_pyscript() and not IS_WORKER`) so PyScript Web Workers resolve `IS_EMSCRIPTEN == True`, `IS_WORKER == True`, `ENVIRONMENT == "other"`, and `browser is None`.
  - Update `webcompy.logging` to route log calls to worker `js.console` when `IS_WORKER` is `True` (without referencing `pyscript.context.window`), keeping `pyscript.context.window.console` on the main thread and `uvicorn` logger elsewhere.
  - Update `webcompy.aio._aio.aio_run` with a worker-safe path (`_aio_run_worker`) that schedules coroutines directly onto the running worker event loop via `asyncio.ensure_future()` with strong reference retention, avoiding `RenderContext` DI lookup warnings and avoiding `asyncio.run()`.
- **Non-COI `PyWorker` Messaging Browser Probe (`browser-probes`)**:
  - Add `tests/browser/probes/test_probe_worker_messaging.py` to verify on real Chromium and pinned PyScript (`2026.7.3`) without `COOP`/`COEP` headers: booting a Pyodide `PyWorker` with `sync_main_only=True`, resolving `pyscript.RUNNING_IN_WORKER`, transferring a `MessageChannel` `MessagePort`, exchanging bidirectional messages, zero-copy `ArrayBuffer` `Transferable` ownership transfer in both directions (`byteLength == 0` on sender), importing `webcompy` and `webcompy.logging` inside the worker (`IS_WORKER is True`, `ENVIRONMENT == "other"`), and cleanly terminating the worker via `terminate()`.
- **Transport-Neutral JSON-RPC Envelope and Dispatch Extraction (`json-rpc`)**:
  - Extract client envelope encoding and single-response decoding (`_encode_params`, `_resolve_single`) from `webcompy/rpc/_client.py` into `webcompy/rpc/_envelope.py`, updating `_client.py`, `_ws_client.py`, and `_contracts.py` to share it without cross-transport private imports.
  - Extract transport-neutral JSON-RPC 2.0 dispatch (`_ParamError`, `_error_body`, `_valid_id`, `_StreamCall`, `_classify_stream_call`, `_ensure_async_iter`, `_decode_params`, `_process_entry`, `dispatch_payload`, and callback-driven `run_stream_call`) into `webcompy/rpc/_dispatch.py`, including an optional result-encoder hook (defaulting to `encode_with_meta`) so future worker frames can offload binary buffers without altering strict JSON-RPC request `meta` allowlist decoding.
  - Refactor `webcompy_server/rpc/_dispatcher.py`, `_streams.py`, `_subscriptions.py`, and `_ws_endpoint.py` to delegate to `webcompy.rpc._dispatch` while preserving all existing public exports (`webcompy_server.rpc.dispatch_payload`) and internal re-exports (`webcompy_server.rpc._dispatcher.*`, `webcompy.rpc._client._resolve_single`, etc.) for full backward compatibility.

## Capabilities

### New Capabilities

(None)

### Modified Capabilities

- `browser-api`: Add `IS_WORKER` environment marker in `webcompy.utils`, keep `ENVIRONMENT == "pyscript"` main-thread only, route `webcompy.logging` to worker `js.console`, and schedule `aio_run` cleanly in PyScript Web Workers.
- `json-rpc`: Extract transport-neutral JSON-RPC envelope and dispatch/stream helpers into `webcompy.rpc` with zero server dependencies while preserving `webcompy_server.rpc` behavior and compatibility.
- `browser-probes`: Expand the core probe battery under `tests/browser/probes/` with a non-COI `PyWorker` + `MessageChannel` + `Transferable` + worker `webcompy` environment probe.

## Known Issues Addressed

- **Refines `"Browser detection is binary (Emscripten vs other)"`**: Expands runtime classification beyond a single browser-vs-other toggle by adding `IS_WORKER: Final[bool]` alongside `IS_EMSCRIPTEN` and `ENVIRONMENT`, cleanly separating main-thread PyScript (`ENVIRONMENT == "pyscript"`), PyScript Web Workers (`IS_EMSCRIPTEN == True`, `IS_WORKER == True`, `ENVIRONMENT == "other"`), server-side Emscripten (`IS_EMSCRIPTEN == True`, `IS_WORKER == False`, `ENVIRONMENT == "other"`), and CPython (`IS_EMSCRIPTEN == False`, `IS_WORKER == False`, `ENVIRONMENT == "other"`). Fine-grained partial Web API availability checks and all other open items in `openspec/config.yaml` Known Issues (`SwitchElement` / general virtual DOM diffing, reactive collection element-level granularity, MD5 component IDs, `BrowserHistoryPort.__del__`, and module-level single-app fallbacks) remain out of scope.

## Non-goals

- High-level Web Worker abstractions (`WorkerPort`, `WorkerDefinition`, `WorkerRegistry`, `WorkerClient`, `use_worker`, and `TestRenderer` `InProcessWorkerPort` — implemented in subsequent worker changes).
- Introducing a shared client base class across HTTP, WebSocket, and Worker RPC transports (`RpcTransport` Protocol remains the shared abstraction).
- Integrating worker definitions or worker package bundling/lockfile handling into `webcompy-cli` or HTML generation (implemented in subsequent build/packaging changes).
- Supporting MicroPython (`type="mpy"`) workers.
- Promoting `_dispatch` or `_envelope` helpers into `webcompy.rpc.__all__` (`webcompy_server.rpc.dispatch_payload` stays public; core extraction remains internal under `webcompy.rpc`).

## Impact

- **Core Package (`packages/webcompy/src/webcompy/`)**: `utils/_environment.py`, `utils/__init__.py`, `logging.py`, `aio/_aio.py`, `rpc/_envelope.py` (new), `rpc/_dispatch.py` (new), `rpc/_client.py`, `rpc/_ws_client.py`, `rpc/_contracts.py`.
- **Server Package (`packages/webcompy-server/src/webcompy_server/rpc/`)**: `_dispatcher.py`, `_streams.py`, `_subscriptions.py`, `_ws_endpoint.py`.
- **Docs App (`docs_app/`)**: Regenerated API reference (`documents/api_core_app_components.md`) and search index (`docs_search_index.py`) reflecting `webcompy.utils.IS_WORKER`, plus `llms_preamble.md` review/sync.
- **Tests (`tests/`)**: Environment/logging/worker-scheduler unit tests, standalone core dispatch tests (`tests/test_rpc_dispatch_core.py`), existing `tests/test_rpc_*.py` regression suite, and hard-gate browser probe `tests/browser/probes/test_probe_worker_messaging.py`.
