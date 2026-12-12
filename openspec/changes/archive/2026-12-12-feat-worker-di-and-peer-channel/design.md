# Design

## Context

See `proposal.md` (`Why`) for problem background. Across WebComPy's three coordinated post-`v0.0.17` architecture tracks—(1) the MicroPython Main-Thread + Pyodide App Worker hybrid runtime, (2) Local-First I/O & `IndexedDBPort`, and (3) `webcompy-data` (`SqliteWorkerConnection` single-writer in-browser database & WCPB binary relay)—Web Workers transition from isolated leaf compute runners into first-class DI participants and peer-connected services:

- **Single-Writer Worker Multiplexing**: Both UI components (`use_worker(db_worker, shared=True)` on the Pyodide main thread or inside the Pyodide App Worker) and background compute workers (`inject_worker_peer("local-db")` or `inject_worker_peer(db_worker)`) must talk concurrently to the *same* `WorkerServer` instance without racing on IndexedDB snapshots or duplicating heavy WASM worker heaps.
- **Zero-Copy Worker-to-Worker Data Plane**: Headless Chromium + PyScript `2026.7.3` (non-COI) probing verified that when the main thread spawns a target worker and transfers a fresh `MessageChannel` (`port2` to target, `port1` to caller), subsequent RPC frames and `Transferable` `ArrayBuffer` payloads travel directly between workers (`p2p_rtt_ms: 4.7`, sender `byteLength: 4 -> 0`, `mpy_rpc_frames_seen: 0` on the main thread).
- **Unified Broker Protocol Across Runtime Modes**: Standardizing on `wc_peer_request` / `wc_peer_attach` / `wc_peer_ready` / `wc_peer_error` / `wc_peer_release` now means `BrowserWorkerPort` (in `pyodide` mode), `BrokeredWorkerPort` (in Change 3's Pyodide App Worker), and the MicroPython main-thread worker broker (in Change 4) speak one identical control protocol.

## Goals / Non-Goals

**Goals:**
- Fix `DIScope` child retention so `child.dispose()` detaches `child` from `parent._children` in `O(1)` amortized time for sequential teardowns while keeping `parent._children` an insertion-ordered `list[DIScope]`.
- Equip `WorkerServer` with a worker-lifetime `di_scope`, per-RPC-call child `DIScope` + `contextlib.AsyncExitStack` cleanup, and multi-channel multiplexing (`attach_channel` / `detach_channel`, `(channel_id, req_id)` stream tracking).
- Provide `inject_worker_peer(target: str | WebWorker, *, shared: bool = True) -> WorkerClient` with synchronous lazy-connect ergonomics matching `use_worker()`, worker-lifetime peer session pooling, immediate self-target deadlock rejection, and zero-copy P2P `MessageChannel` execution.
- Keep `webcompy.ports` completely free of `Component`, `Signal`, or `webcompy.worker` imports by expressing peer channel brokering as minimal transport hooks on `WorkerConnection` and `WorkerPort`.
- Reproduce shared `WorkerServer` multiplexing, `DIScope` fake-port inheritance, and P2P worker calls deterministically in CPython via `InProcessWorkerPort` without a browser.

**Non-Goals:**
- Multi-tab `SharedWorker` or `BroadcastChannel` coordination.
- Implementing `BrokeredWorkerPort` or MicroPython main-thread brokering (implemented in Changes 3 and 4 against this protocol).
- Registering `BrowserIndexedDBPort` or `BrowserBlobUrlPort` in `run_worker()` (implemented in Local-First `feat-blob-and-file-ports` and `feat-indexeddb-storage` once those ports exist).

## Decisions

### 1. Order-Preserving `DIScope` Child Detachment (`webcompy.di._scope`)
- **Decision**: Retain `self._children: list[DIScope]` (preserving `parent_di_scope._children[-1]` indexing in `webcompy/components/_component.py:286-287`) while updating `DIScope.dispose()` to:
  1. Return early if `self._disposed` is already `True`.
  2. Mark `self._disposed = True`.
  3. If `self._parent is not None and not self._parent._disposed`: detach `self` from `self._parent._children` using a fast tail check (`if children and children[-1] is self: children.pop()`) falling back to `with contextlib.suppress(ValueError): children.remove(self)`.
  4. Snapshot and clear `children = self._children[:]; self._children.clear()` before iterating `for child in children: child.dispose()`, preventing list-mutation skipping during recursive parent disposal.
  5. Clear `self._providers.clear()`.
- **Rationale**: Sequential per-call scopes hit the `O(1)` tail `pop()` path; concurrent scopes have `len(parent._children)` bounded by active in-flight concurrency rather than total historical call count (`len(parent._children) == 0` after 10,000 completed calls), and `_component.py` requires zero changes.

### 2. Multi-Channel `WorkerServer` & Per-Call `DIScope` / `AsyncExitStack` (`webcompy.worker._runtime`)
- **Decision**:
  - Extend `WorkerServer.__init__(self, worker: WebWorker, send: Callable[[str, tuple[bytes, ...]], None] | None = None, *, task_runner: TaskRunner | None = None, parent_scope: DIScope | None = None)`:
    - Initialize `self._di_scope = parent_scope.create_child() if parent_scope is not None else DIScope()`, exposed via `@property def di_scope(self) -> DIScope`.
    - Maintain `self._channels: dict[int, Callable[[str, tuple[bytes, ...]], None]] = {}` and `self._channel_counter = itertools.count(1)`. If `send is not None`, register channel `0` (`self._channels[0] = send`) so existing `WorkerServer(worker, send_fn)` callers and `server.handle_message(raw, bufs)` (default `channel_id: int = 0`) remain 100% backward-compatible.
    - Provide `attach_channel(send) -> int` (returning a fresh `channel_id >= 1`, or `0` if slot `0` is unused) and `detach_channel(channel_id: int) -> None`.
    - Key `self._stream_tasks` by `tuple[int, int | str]` (`(channel_id, req_id)`):
      - `STREAM_CANCEL_METHOD` received on `channel_id` cancels only `self._stream_tasks.pop((channel_id, cancel_id), None)`.
      - `detach_channel(channel_id)` removes `self._channels.pop(channel_id, None)` and cancels every `(cid, rid)` stream task where `cid == channel_id` without disturbing other channels.
      - `close()` detaches all channels, cancels all stream and dispatch tasks, closes the worker's peer client pool (if present), and disposes `self._di_scope`.
  - Wrap every `_run_dispatch(payload, channel_id)` and `_run_stream(call, channel_id)` task in a per-call child `DIScope` + `contextlib.AsyncExitStack`:
    ```python
    call_scope = self._di_scope.create_child()
    try:
        with call_scope:
            async with contextlib.AsyncExitStack() as stack:
                call_scope.provide(contextlib.AsyncExitStack, stack)
                ...
    finally:
        call_scope.dispose()
    ```
- **Rationale**:
  - Keeping `with call_scope:` *outside* `async with AsyncExitStack()` ensures resources registered via `stack.enter_async_context(...)` or `stack.push_async_callback(...)` still have active DI resolution during `await stack.aclose()`.
  - Because each `_run_dispatch` and `_run_stream` executes in its own `asyncio.Task` via `self._schedule(...)`, Python's `ContextVar` isolation prevents concurrent RPC handlers or interleaved stream generators on the same `WorkerServer` from clobbering each other's `_active_di_scope`.
  - Using `contextlib.AsyncExitStack` directly as a class-type DI key follows `di-injection/spec.md` (*"Class-type keys shall resolve service instances"*) and aligns with `feat-server-rpc-request-context`.

### 3. Unified `wc_peer_*` Handshake & Transport Hooks (`webcompy.ports._worker`, `webcompy.ports._browser._worker`, `webcompy.worker._peer`)
- **Decision**:
  - **Wire Protocol**:
    1. **Request (`Caller Worker -> Main Broker` on caller's control `MessagePort`)**:
       `{"type": "wc_peer_request", "req_id": <int>, "target": "<name>", "shared": <bool>, "script": <str|None>, "entrypoint": "<str>", "config": <dict|None>, "inherit_config": <bool>}`
    2. **Target Attachment (`Main Broker -> Target Worker` on target's control `MessagePort`, transferring `[channel.port2]`)**:
       `{"type": "wc_peer_attach"}` with `event.ports == [port2]`. Upon receipt, `run_worker` attaches `port2` to `server.attach_channel(...)`, binds `port2.onmessage` (detaching the channel on `close` / error), calls `port2.start()`, and posts `{"type": "__webcompy_ready__"}` on `port2`. (For resilience across brokers, `run_worker` also accepts `wc_peer_attach` on `xworker.onmessage` if delivered directly to the worker global.)
    3. **Caller Handoff (`Main Broker -> Caller Worker` on caller's control `MessagePort`, transferring `[channel.port1]`)**:
       `{"type": "wc_peer_ready", "req_id": <int>, "lease_id": <str|None>}` with `event.ports == [port1]`. Caller binds `port1.onmessage`, calls `port1.start()`, and awaits `{"type": "__webcompy_ready__"}` on `port1` (which HTML `MessageChannel` queues losslessly even if target posted before caller called `port1.start()`).
    4. **Error Propagation (`Main Broker -> Caller Worker`)**:
       `{"type": "wc_peer_error", "req_id": <int>, "error": "<message>"}` when target resolution or `spawn()` fails, rejecting the caller's pending connection future with `RpcError(SERVER_ERROR, error)`.
    5. **Dedicated Lease Release (`Caller Worker -> Main Broker`)**:
       `{"type": "wc_peer_release", "lease_id": "<str>"}` when a `shared=False` peer `WorkerClient` closes (plus automatic broker cleanup of all leases owned by a caller connection if that caller closes or errors).
  - **Port Boundary Separation**:
    - `webcompy.ports._worker` defines `PeerChannelRequest` (frozen dataclass), default non-abstract hooks on `WorkerConnection` (`on_peer_request`, `on_peer_release`, `reject_peer_request`), and `WorkerPort.bridge_peer(caller, target, *, req_id, lease_id=None)`.
    - `_WorkerClientPool` (`webcompy.worker._composable`) registers `on_peer_request` / `on_peer_release` on every spawned `WorkerConnection`. When a `PeerChannelRequest` arrives:
      - Rejects self-targeting (`req.target == caller_worker_name`) via `caller.reject_peer_request(...)`.
      - Resolves the target descriptor from active `_shared[req.target]`, `app.workers.get(req.target)` (when `_APP_KEY` is available in the owning `RenderContext`), or a descriptor synthesized from `PeerChannelRequest`.
      - Acquires a ref-counted shared lease (`req.shared=True`, sharing the exact same `WorkerConnection` as `use_worker(target, shared=True)`) or dedicated lease (`req.shared=False`, tracked by `lease_id` and tied to caller connection teardown), awaits `target_session.ensure_connected()`, and invokes `port.bridge_peer(caller_conn, target_conn, req_id=req.req_id, lease_id=lease_id)`.

### 4. `inject_worker_peer` Resolution & Pooling Semantics (`webcompy.worker._peer`)
- **Decision**:
  - Signature: `inject_worker_peer(target: str | WebWorker, *, shared: bool = True) -> WorkerClient`.
  - Validates `target` (`WebWorker` or non-empty `str`; empty/whitespace `str` raises `ValueError`; other types raise `TypeError`) and `shared` (`bool`; non-`bool` raises `TypeError`).
  - **Resolution inside a `WorkerServer` DI scope** (via `_WORKER_PEER_POOL_KEY` provided in `server.di_scope`, plus worker module-level scope fallback installed by `run_worker()` for JS callbacks in `IS_WORKER == True`):
    - Checks `target_name == pool.self_worker_name` and raises `WebComPyException` synchronously on match.
    - When `shared=True`, returns a `WorkerClient` lease backed by a pooled `_WorkerSession` over `_PeerWorkerConnection` per `target_name` for the worker's lifetime (so repeated RPC calls calling `inject_worker_peer("local-db")` reuse the single established P2P `MessagePort` without re-handshaking). If conflicting explicit `WebWorker` configs/scripts are passed for the same pooled `target_name`, raises `ValueError` (matching `_WorkerClientPool`).
    - When `shared=False`, creates a dedicated `_WorkerSession` over `_PeerWorkerConnection(shared=False)`; if an active per-call `contextlib.AsyncExitStack` is present in the current child `DIScope`, registers `client.close` on the stack so per-call dedicated peer handles never leak if the caller forgets `await client.close()`.
  - **Resolution inside a `RenderContext` / `TestRenderer` DI scope** (main thread or future `WorkerAppRenderContext`, where `_WORKER_CLIENT_POOL_KEY` + `WORKER_PORT_KEY` are provided and `_WORKER_PEER_POOL_KEY` is absent):
    - Degrades to `WorkerClient._ssr_handle(...)` when `not is_live_client() and getattr(port, "noop", False)` (or `ENVIRONMENT != "pyscript" and getattr(port, "noop", False)` prior to Change 1 merge), and otherwise acquires a shared or dedicated `WorkerClient` from `_WorkerClientPool` (resolving string `target` via `app.workers.get(target)` or a name-only `WorkerDescriptor`). This lets shared data-access helpers call `inject_worker_peer(...)` identically from main-thread/App-Worker services and Compute Workers.
  - Outside any DI scope: raises `InjectionError`.

### 5. `InProcessWorkerPort` Multi-Channel Server Sharing & DI Inheritance (`webcompy_testing._worker`)
- **Decision**:
  - Extend `InProcessWorkerPort.__init__(self, *, noop: bool = False, resolve_entrypoints: bool = False, parent_scope: DIScope | None = None)` (validating `parent_scope is None or isinstance(parent_scope, DIScope)`). `TestRenderer.render()` passes `InProcessWorkerPort(parent_scope=scope)` when provisioning the default `WORKER_PORT_KEY`.
  - Separate `_InProcessServerEntry` (`WorkerServer` + attached channel map + `target: WebWorker` + `parent_scope`) from `InProcessWorkerConnection` (which represents one attached channel on that `WorkerServer`):
    - Shared spawns (`port.spawn(worker)`) reuse an active `_InProcessServerEntry` for `worker.name` *when* `entry.target is target` (so re-registering a mock via `port.register(new_worker)` cleanly starts a server bound to `new_worker`, preserving existing override tests in `tests/test_worker_testing.py`), while dedicated spawns (`_spawn_dedicated(worker)` used by `shared=False`) always allocate an isolated `WorkerServer`.
    - Closing one `InProcessWorkerConnection` calls `server.detach_channel(channel_id)` and closes `server` only when its last attached channel detaches; `port.fail_worker(name, err)` closes the backing `WorkerServer`(s) for `name` and triggers `on_error` on all active connections and attached peer connections targeting `name`.
    - Each `WorkerServer` created by `InProcessWorkerPort` receives `parent_scope = self._parent_scope or _active_di_scope.get(None)` and installs an in-process `_PeerClientPool` into `server.di_scope`, plus a built-in fallback peer broker on `InProcessWorkerPort` so `inject_worker_peer(...)` works both under `TestRenderer` (`_WorkerClientPool`) and in standalone `InProcessWorkerPort` unit tests.

## Risks / Trade-offs

- **[Risk] Circular synchronous peer RPC wait (`Worker A` awaits `Worker B` while `Worker B` awaits `Worker A` inside a single call chain)** → **Mitigation**: Direct self-targeting (`A -> A`) is rejected synchronously with `WebComPyException`. Indirect two-worker request cycles (`A -> B -> A`) do not block channel attachment (because `WorkerServer` dispatches asynchronously on the event loop and handles multiple concurrent calls across channels), unless a user's own business logic creates an infinite recursion; document DAG worker topology best practices in `inject_worker_peer` docstrings.
- **[Risk] Pyodide `create_proxy` or `MessagePort` leaks when peer channels attach and detach dynamically** → **Mitigation**: Track every per-peer `MessagePort` and `create_proxy` handle inside `run_worker` and `_PeerWorkerConnection`, explicitly detaching `onmessage`/`onmessageerror`, calling `port.close()`, destroying proxies (`if hasattr(p, "destroy"): p.destroy()`), and calling `server.detach_channel(channel_id)` on teardown.
- **[Risk] Ordering when Change 1 (`refactor-live-client-environment-detection`) and Change 2 (`feat-worker-di-and-peer-channel`) are developed sequentially or in parallel** → **Mitigation**: Change 2 touches `worker/_composable.py` cleanly around `_WorkerClientPool` and uses `is_live_client()` if Change 1 has landed first (or a 2-line `getattr(_env, "is_live_client", None)` helper if branched straight off `v0.0.17`).
