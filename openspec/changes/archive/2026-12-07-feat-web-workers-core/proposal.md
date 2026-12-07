# Proposal

## Why

WebComPy executes all application Python code on the browser main thread, which blocks UI responsiveness during heavy computation and leaves no structured RPC abstraction for offloading work to background threads. Building on the worker runtime environment detection (`IS_WORKER`, `ENVIRONMENT`) and decoupled RPC dispatch/envelope helpers (`webcompy.rpc._dispatch`, `webcompy.rpc._envelope`) introduced in `refactor-rpc-dispatch-and-worker-env`, WebComPy now needs a core Web Worker runtime, RPC client/entrypoint protocol, zero-copy `Transferable` binary framing, and DI-scoped lifecycle management before integrating worker bundling into `webcompy-cli`.

## What Changes

- Introduce the `webcompy.worker` subpackage (and lazy PEP 562 re-exports in `webcompy`) providing `WebWorker`, `WorkerRegistry`, `WorkerClient`, `use_worker`, and worker entrypoint runtime dispatch.
- Add lazy `WebComPyApp.workers` (`WorkerRegistry`) provisioning and worker-thread `_aio_run_task` support routed through `_aio_run_worker_tasks`.
- Define `WorkerPort` and `WORKER_PORT_KEY` in `webcompy.ports`, implemented lazily by `BrowserWorkerPort` (using PyScript `PyWorker` / `polyscript.xworker.onmessage` / `MessageChannel` handshakes with explicit proxy and port cleanup) and no-op `ServerWorkerPort` in `webcompy-server`.
- Scope shared worker connections per `RenderContext` via a DI-managed connection pool with reference-counted `use_worker` handles released on component teardown and full session disposal on `RenderContext.dispose()`.
- Implement automatic zero-copy `Transferable` binary buffer extraction and rehydration in `webcompy.worker` via an outer-frame JSON Pointer sidecar map (`{"rpc": ..., "bin": ...}`), leaving existing JSON-RPC `meta` tags and HTTP/WebSocket serializers untouched.
- Extend `webcompy.rpc` `batch()` and `notify()` orchestration with transport dispatch hooks so `WorkerClient` satisfies `RpcTransport` for `Procedure`, `StreamingProcedure`, `batch`, and `notify` while rejecting `Subscription` with `RpcError`.
- Add `InProcessWorkerPort` and `TestRendererResult.worker_port` to `webcompy-testing` for deterministic worker RPC testing without a browser runtime.
- Register `webcompy.worker` in the API reference generator so generated docs stay in sync.

## Capabilities

### New Capabilities

- `web-workers`: Core `webcompy.worker` worker declarations (`WebWorker`), per-app `WorkerRegistry`, worker-side RPC entrypoint & loop, `WorkerClient` (`RpcTransport`), `use_worker` composable lifecycle, per-context ref-counted connection pooling, and zero-copy `Transferable` sidecar binary codec.

### Modified Capabilities

- `port-abstraction`: Add the `WorkerPort` abstract port interface and connection contract to `webcompy.ports`.
- `port-provisioning`: Add lazy `WORKER_PORT_KEY` port provisioning in browser and server `RenderContext` subclasses, lazy `WebComPyApp.workers` provisioning, DI-scoped pool teardown on `RenderContext.dispose()`, and worker-thread `_aio_run_task` scheduling.
- `rpc-contracts`: Generalize `notify` and `batch` contract dispatch so transports providing custom dispatch hooks (such as `WorkerClient`) execute notifications and batches cleanly alongside `RpcHttpClient` and `RpcWebSocketClient`.
- `testing-module`: Add `InProcessWorkerPort` and `TestRendererResult.worker_port` to execute real `WebWorker` / `WorkerRegistry` handlers in-process during unit and component tests.

## Known Issues Addressed

- **Runtime axis vs. per-API probing**: Uses Change 1's `IS_WORKER` and `ENVIRONMENT` runtime axes and SSR `noop` port degradation (consistent with `use_websocket`) rather than adding partial browser Web API feature probing.
- **Module-level single-app fallbacks (`_app_di_scope`, `_app_instance`)**: Scopes worker registries to `WebComPyApp.workers` and worker connection pools to per-instance `RenderContext` DI rather than adding module-level worker globals.
- **Explicit proxy/listener disposal (`BrowserHistoryPort.__del__` anti-pattern)**: `BrowserWorkerPort` and worker connection pools explicitly remove event listeners, close `MessagePort` channels, and destroy Pyodide `create_proxy` handles in `close()` / `RenderContext.dispose()` without relying on `__del__`.
- **Unaddressed known issues**: Element-level signal granularity, component MD5 IDs, virtual DOM diffing, and `BrowserHistoryPort.__del__` itself are unrelated and remain unchanged.

## Non-goals

- `webcompy-cli` worker script bundling, package/lockfile distribution, dev/SSG HTML worker injection, and worker build commands (deferred to Change 3).
- `SharedWorker` or cross-tab shared worker sessions.
- Supporting `Subscription` (long-lived server push streams) over `WorkerClient` (calling `subscribe()` raises `RpcError`, matching `RpcHttpClient`).
- Modifying `BUILTIN_META_TAGS`, `_transfer_meta.py`, or HTTP/WebSocket `_serde.py` serialization behavior.

## Impact

- `packages/webcompy`: new `webcompy.worker` module; updates to `webcompy/__init__.py`, `webcompy.app`, `webcompy.aio`, `webcompy.ports`, and `webcompy.rpc`.
- `packages/webcompy-server`: new `ServerWorkerPort` and lazy registration in `ServerRenderContext`.
- `packages/webcompy-testing`: new `InProcessWorkerPort` and `TestRendererResult.worker_port` wiring.
- `scripts/generate_api_reference.py`: register `webcompy.worker` page clustering; subsequent doc/skill/spec sync tracked in tasks.
