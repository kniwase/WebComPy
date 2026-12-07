# Design

## Context

Change 1 (`refactor-rpc-dispatch-and-worker-env`) established runtime environment detection (`IS_EMSCRIPTEN`, `IS_WORKER`, `ENVIRONMENT`), decoupled `webcompy.rpc._dispatch` and `webcompy.rpc._envelope` (with `result_encoder` / `item_encoder` hooks), added `_aio_run_worker`, and verified PyScript non-COI `PyWorker` communication using `polyscript.xworker.onmessage` and a `MessageChannel` handoff. This change builds `webcompy.worker`, worker port abstractions/provisions, zero-copy `Transferable` binary framing, DI-scoped worker connection pooling, and in-process test doubles on top of that baseline while leaving CLI packaging and build integration to Change 3. See [proposal.md](proposal.md) for motivation and scope boundaries.

## Goals / Non-Goals

**Goals:**
- Provide an ergonomic, contract-validated `WebWorker` + `WorkerRegistry` + `WorkerClient` (`RpcTransport`) API aligned with `Procedure`, `StreamingProcedure`, `batch()`, and `notify()`.
- Transfer `bytes`, `bytearray`, and `memoryview` leaves cleanly across worker boundaries without base64 bloat or mutating `BUILTIN_META_TAGS` / `encode_with_meta` internals.
- Scope worker registries to `WebComPyApp.workers` and pooled connections to per-`RenderContext` DI with deterministic proxy and channel disposal.
- Run identical binary framing and RPC dispatch inside `InProcessWorkerPort` for fast unit/component testing and inside `BrowserWorkerPort` for real PyScript workers.

**Non-Goals:**
- `webcompy-cli` worker bundling, lockfile/package rewriting, or HTML injection pipelines (deferred to Change 3).
- `Subscription` push streams over worker channels (raises `RpcError`, consistent with `RpcHttpClient`).
- Cross-tab `SharedWorker` coordination or modifying non-worker HTTP/WebSocket wire formats.

## Decisions

### 1. Package Layout & Lazy Entrypoints
- New subpackage `packages/webcompy/src/webcompy/worker/`:
  - `_definition.py`: `WebWorker(name, *, script=None, entrypoint="", config=None)` owning a dedicated `ProcedureRegistry` (`.rpc` and `.bind()`), plus `WorkerRegistry` for per-app lookup and uniqueness checks.
  - `_codec.py`: Pure-Python zero-copy `Transferable` buffer extraction/rehydration codec (`pack_frame` / `unpack_frame`).
  - `_client.py`: `WorkerClient` implementing `RpcTransport`, `_dispatch_batch`, `_dispatch_notify`, pending response correlation, stream demultiplexing (`STREAM_DONE_METHOD` / `STREAM_ERROR_METHOD`), `RpcStream.cancel()` propagation (`STREAM_CANCEL_METHOD`), and closed/SSR behavior.
  - `_runtime.py`: `WorkerServer` and `run_worker(worker)` bootstrapping the worker-side `MessageChannel` listener via `polyscript.xworker.onmessage` and dispatching incoming frames via `dispatch_payload`, `_classify_stream_call`, and `run_stream_call`.
  - `_composable.py`: `_WorkerClientPool`, `_WORKER_CLIENT_POOL_KEY`, and `use_worker(worker, *, shared=True)`.
  - `__init__.py`: Public re-exports (`WebWorker`, `WorkerRegistry`, `WorkerClient`, `WorkerServer`, `use_worker`, `run_worker`).
- `packages/webcompy/src/webcompy/__init__.py`: Register `"worker"` in `_SUBMODULES` and re-export core worker symbols lazily in `_LAZY_ATTRS` (PEP 562).
- `packages/webcompy/src/webcompy/app/_app.py`: Add lazy `WebComPyApp.workers` property caching `self._worker_registry` (`WorkerRegistry`) on first access, mirroring `WebComPyApp.rpc`.
- **Alternative rejected**: Eagerly importing `webcompy.worker` during `WebComPyApp.__init__` or putting worker logic inside `webcompy.rpc`, which would add bundle/startup weight to apps not using workers and blur HTTP/WS vs. worker ownership.

### 2. Zero-Copy `Transferable` Sidecar Codec (`_codec.py`)
- Because `webcompy.hydration._transfer_meta.encode_with_meta` converts `bytes` to base64 before evaluating `type_handlers` and rejects unknown `BUILTIN_META_TAGS` keys, binary offloading operates as a pure outer-frame layer rather than a custom `meta` tag:
  1. **Outbound extraction (pre-encode)**: Recursively walk the structured Python payload (`params`, handler result, or stream item), recording each `bytes`, `bytearray`, or `memoryview` value into an ordered buffer list (`bytes` copies for `memoryview`, raw `bytes`/`bytearray` tracked with kind `"bytes"` vs `"bytearray"`) and substituting a unique per-frame nonce marker string (`"\x00__wcp_bin_<nonce>_<idx>__"`). Because the marker is an ordinary hashable JSON string, `encode_with_meta` handles containers (`tuple`, `set`, `frozenset`, `list`, `dict`, `@dataclass`) and preserves `meta` intact.
  2. **Pointer finalization (post-encode)**: Walk the encoded JSON structure once to replace every marker string with `None` and emit its RFC 6901 JSON Pointer (`/<escaped>` -> `[idx, kind]`) into `"bin"`. Wrap as `{"rpc": payload, "bin": bin_map}` (omitting `"bin"` when empty).
  3. **Inbound rehydration (pre-decode)**: Before calling `apply_transfer_meta` / `from_json`, resolve each JSON Pointer in `frame.get("bin", {})` back to `bytes(buffers[idx])` or `bytearray(buffers[idx])`. `from_json` natively accepts live `bytes`/`bytearray` via `isinstance(value, tp)`.
- At the browser JS boundary (`BrowserWorkerPort`), `frame` travels as JSON text (`json.dumps` / `json.loads`) paired with a JS Array of detached `ArrayBuffer`s (`Uint8Array.new(buf).buffer`) passed in `postMessage(..., transfer_list)`, eliminating JS Map/Object conversion edge cases and guaranteeing genuine zero-copy `Transferable` transfer.
- **Alternative rejected**: Modifying `encode_with_meta` or adding a `"bytes_ref"` entry to `BUILTIN_META_TAGS`, which would couple worker wire mechanics into hydration and HTTP/WS RPC paths.

### 3. `WorkerPort` Abstraction & `BrowserWorkerPort` Non-COI Handshake
- `packages/webcompy/src/webcompy/ports/_worker.py` (re-exported lazily in `webcompy/ports/__init__.py`, key `WORKER_PORT_KEY` in `_keys.py`) defines callback-based `WorkerConnection` and `WorkerPort` ABCs (`noop`, `ready`, `send(payload, buffers=())`, `on_message`, `on_error`, `close()`) matching `WebSocketPort` conventions without importing components, signals, or `webcompy.worker`.
- `BrowserWorkerPort` (`packages/webcompy/src/webcompy/ports/_browser/_worker.py`) spawns a PyScript `PyWorker` using the descriptor's `script` (and optional `config`), creates a `MessageChannel`, transfers `channel.port2` via `postMessage` to `polyscript.xworker.onmessage`, attaches Pyodide `create_proxy` handlers to `channel.port1` (`onmessage`, `onmessageerror`) and `worker.onerror`, and awaits the worker's `"__webcompy_ready__"` signal before returning the `BrowserWorkerConnection`. Because PyScript's `runEvent("xworker.onmessage", ...)` looks up `"xworker"` on worker `__main__` globals, `run_worker()` ensures `xworker` is bound on `sys.modules["__main__"]` if not already present.
- `BrowserWorkerConnection.close()` and error teardown explicitly detach JS handlers (`onmessage = None`, `onerror = None`), call `port1.close()` and `worker.terminate()`, and `.destroy()` every `create_proxy` wrapper so cleanup never depends on `__del__`.
- `ServerWorkerPort` (`packages/webcompy-server/src/webcompy_server/ports/_worker.py`) sets `noop = True` and returns a no-op `WorkerConnection`, registered lazily in `ServerRenderContext._register_ports()` alongside `BrowserRenderContext._register_ports()`.

### 4. Worker-Side Async Scheduling (`_aio_run_task`)
- `webcompy/aio/_aio.py` adds an `if IS_WORKER:` branch at the top of `_aio_run_task(coro)` (before `RenderContext` / `AsyncSchedulerPort` lookup) that creates an `asyncio.Task` on the active loop and registers it in `_aio_run_worker_tasks` (with a done callback removing it upon completion).
- This keeps worker background tasks (`WorkerServer` request handlers and stream tasks) cleanly cancellable via `_aio_run_worker` teardown without emitting main-thread missing-`RenderContext` warnings or introducing bare `asyncio.create_task` outside `webcompy.aio._aio` / `AsyncSchedulerPort`.

### 5. Per-Context Pooled `use_worker` & `RenderContext.dispose()`
- `RenderContext.__init__` binds `_WORKER_CLIENT_POOL_KEY` lazily via `DIScope` so unused apps allocate nothing and each `RenderContext` remains isolated (avoiding module-level globals).
- `use_worker(worker, *, shared=True)`:
  1. Checks SSR degradation first (`ENVIRONMENT != "pyscript" and getattr(port, "noop", False)` -> returns a non-spawning closed SSR `WorkerClient` handle).
  2. Resolves `_WorkerClientPool` via `inject(_WORKER_CLIENT_POOL_KEY)`. When `shared=True`, acquires or creates a single underlying `WorkerConnection` keyed by worker identity (`worker.name` checked for descriptor consistency), increments its refcount, and returns a per-caller `WorkerClient` lease whose `_register_before_destroy_chained` teardown decrements the refcount and closes the connection only when refcount reaches 0. When `shared=False`, creates an isolated connection registered for teardown on component unmount and tracked on the pool for context disposal.
  3. Because `WorkerConnection` spawning is async (`await port.spawn(...)`), `WorkerClient` lazily triggers / shares an in-flight connection `asyncio.Task` awaited transparently by the first `call()`, `notify()`, `stream()`, or `batch()`, rather than forcing `use_worker()` itself to become `async` inside synchronous `define` components.
- `RenderContext.dispose()` checks whether `_WORKER_CLIENT_POOL_KEY` was materialized in `self._di_scope` and triggers synchronous/scheduled teardown (`dispose_sync()` detaching proxies/terminating workers cleanly + scheduling async `close()` where needed).

### 6. `rpc.batch()` / `rpc.notify()` Extensibility Hooks
- `webcompy/rpc/_contracts.py` preserves `RpcHttpClient` and `RpcWsClient` fast paths and adds duck-typed delegation checks (`_dispatch_notify` in `notify()`, `_dispatch_batch` in `batch()`) after common upfront validation (empty input, mixed transport rejection, rejecting `StreamingProcedure` and `Subscription`). `WorkerClient` implements both hooks cleanly without importing `WorkerClient` from `webcompy.rpc`.

### 7. `InProcessWorkerPort` & API Reference Registration
- `webcompy_testing` adds `InProcessWorkerPort(workers=...)` executing `pack_frame`/`unpack_frame` + `WorkerServer` RPC dispatch over an in-process async queue pair against `worker.rpc`, automatically wired in `TestRenderer.render()` (seeded with `app.workers`) and exposed as `TestRendererResult.worker_port`.
- `scripts/generate_api_reference.py` registers `ApiClusterRule("Web Workers", ("webcompy.worker",))` under `api_core_data.md` so doc checks succeed cleanly.

## Risks / Trade-offs

- **PyWorker cold-start latency during initial RPC call** → Mitigation: Connection initialization begins on first RPC operation (or explicit `connect()`), reuses a single in-flight future so concurrent calls never double-spawn, and `shared=True` amortizes cold start across sibling components.
- **Async connection close inside synchronous `RenderContext.dispose()`** → Mitigation: `WorkerConnection` provides synchronous JS proxy destruction and channel/worker termination fallback triggered immediately by `dispose()` while also supporting `await client.close()` / async refcount release.
- **Unwrapped binary values inside dict keys** → Mitigation: Document standard JSON key rules for RPC types; binary leaves inside tuples, sets, frozensets, lists, dicts (values), and dataclasses are fully supported by nonce marker replacement before `encode_with_meta`.
- **Change 2 standalone usage prior to Change 3 `webcompy-cli` bundling** → Mitigation: `WebWorker.script` accepts an explicit URL (and optional `config`) for direct PyScript `PyWorker` usage today while storing `entrypoint` metadata ready for Change 3 CLI auto-generation.
