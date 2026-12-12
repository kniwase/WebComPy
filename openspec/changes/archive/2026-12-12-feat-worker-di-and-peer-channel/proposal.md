# Proposal

## Why

WebComPy `v0.0.16`–`v0.0.17` introduced typed PyScript Web Workers (`WebWorker`, `WorkerClient`, `WorkerServer`, `use_worker`, `run_worker`) with non-COI `MessageChannel` transport, zero-copy `Transferable` binary sidecars, and per-worker dependency isolation. However, three structural gaps prevent Web Workers from serving as a unified foundation across the hybrid MicroPython main-thread + Pyodide App Worker runtime, Local-First browser I/O (`IndexedDBPort`, `BlobUrlPort`), and single-writer worker services (such as in-browser SQLite workers in `webcompy-data`):

1. **Unbounded `DIScope._children` growth on long-lived parent scopes**: `DIScope.create_child()` appends each child to `self._children`, and `child.dispose()` never removes the disposed child from its parent. Creating per-request or per-RPC child scopes under a long-lived worker or server parent `DIScope` leaks every disposed child scope for the lifetime of the parent.
2. **No `DIScope` hierarchy, per-call `AsyncExitStack`, or multi-channel multiplexing in `WorkerServer`**: `WorkerServer` currently runs handlers outside any `DIScope` (preventing worker handlers from resolving DI-provided ports like `INDEXED_DB_PORT_KEY` identically across browser workers and `InProcessWorkerPort` unit tests), accepts only a single `send` callback, and tracks active streams solely by `req_id` (`int | str`). Attaching multiple independent `WorkerClient` peers (each numbering `req_id = 1, 2, ...` independently) to one shared single-writer `WorkerServer` would collide on `req_id` and misroute responses or stream cancellations.
3. **No worker-to-worker direct P2P `MessageChannel` transport**: Dedicated Web Workers cannot invoke PyScript's main-thread `PyWorker` API or inspect `<meta name="webcompy-workers">` / `<meta name="webcompy-worker-configs">` directly, yet routing worker-to-worker binary payloads (such as Arrow buffers or `.db` snapshots) through the main thread blocks UI responsiveness and—under a MicroPython main thread—incurs heavy `bytes` ↔ `Uint8Array` conversion overhead. Workers need a main-thread-brokered, P2P-connected `MessageChannel` mechanism (`inject_worker_peer`) unified on a single control protocol (`wc_peer_request` / `wc_peer_attach` / `wc_peer_ready` / `wc_peer_error` / `wc_peer_release`) shared by both `BrowserWorkerPort` (`pyodide` mode) and the upcoming hybrid runtime broker (`micropython-worker` mode).

## What Changes

- **Detach Disposed Child `DIScope`s from Long-Lived Parents (`webcompy.di._scope`, `di-scope`)**:
  - Update `DIScope.dispose()` to be idempotent, snapshot-and-clear `self._children` before recursive disposal, and remove `self` from `self._parent._children` when `self._parent` is alive—retaining insertion-ordered `list[DIScope]` compatibility for component setup (`_component.py`) while guaranteeing zero retained disposed child scopes across repeated `create_child()` / `child.dispose()` cycles.
- **Multi-Channel `WorkerServer` with Worker-Lifetime & Per-Call `DIScope` + `AsyncExitStack` (`webcompy.worker._runtime`, `web-workers`, `di-injection`)**:
  - Add `WorkerServer.di_scope -> DIScope` (created as `parent_scope.create_child()` when `parent_scope` is supplied, else a root `DIScope()`), disposed when `WorkerServer.close()` runs.
  - Execute every RPC dispatch (unary or batch) and every streaming call inside a fresh child `DIScope` of `server.di_scope` providing a `contextlib.AsyncExitStack` (resolvable via `inject(AsyncExitStack)`), guaranteeing `await stack.aclose()` followed by `call_scope.dispose()` on normal completion, error, or cancellation.
  - Add `WorkerServer.attach_channel(send) -> int` and `WorkerServer.detach_channel(channel_id) -> None`, route responses and stream frames exclusively to the originating `channel_id`'s sender (`handle_message(..., channel_id=0)`), key `_stream_tasks` by `(channel_id, req_id)`, and scope `STREAM_CANCEL_METHOD` and channel teardown to `channel_id` so multiple independent `WorkerClient`s safely multiplex one `WorkerServer`.
  - Update `run_worker(worker, *, parent_scope=None)` to attach the initial `wc_init` port as channel `0`, accept dynamically transferred peer `MessagePort`s via `wc_peer_attach` (posting `{"type": "__webcompy_ready__"}` on the attached peer port), and install the worker's peer client pool into `server.di_scope`.
- **Main-Brokered Direct P2P Worker Transport via `inject_worker_peer` (`webcompy.worker._peer`, `webcompy.ports._worker`, `webcompy.ports._browser._worker`, `web-workers`, `port-abstraction`)**:
  - Expose `inject_worker_peer(target: str | WebWorker, *, shared: bool = True) -> WorkerClient` in `webcompy.worker` and lazily re-export it at top-level `webcompy` via PEP 562.
  - Return a lazy-connecting `WorkerClient` synchronously (matching `use_worker()` DX) while immediately rejecting self-targeting (`target_name == self_worker_name`) with `WebComPyException` to prevent self-deadlock.
  - Define `PeerChannelRequest` and transport-level peer brokering hooks (`WorkerConnection.on_peer_request`, `on_peer_release`, `reject_peer_request`, and `WorkerPort.bridge_peer`) in `webcompy.ports` with zero UI/component/`webcompy.worker` imports.
  - Implement the unified `wc_peer_request` / `wc_peer_attach` / `wc_peer_ready` / `wc_peer_error` / `wc_peer_release` broker flow across `_WorkerClientPool` and `BrowserWorkerPort`: on first RPC send, the main-thread pool ensures the target worker session (sharing the single pooled instance with `use_worker(target, shared=True)` when `shared=True`, or tracking a releasable `lease_id` when `shared=False`) and transfers the two ends of a fresh `MessageChannel` directly to the target worker (`wc_peer_attach`) and caller worker (`wc_peer_ready`). All subsequent RPC frames and `Transferable` `ArrayBuffer` buffers travel directly peer-to-peer with zero main-thread involvement.
- **Shared-Instance & DI-Inheriting `InProcessWorkerPort` + Non-COI Browser P2P Probe (`webcompy_testing._worker`, `testing-module`, `browser-probes`)**:
  - Update `InProcessWorkerPort(*, noop=False, resolve_entrypoints=False, parent_scope=None)` (and `TestRenderer.render`) to inherit the active test `DIScope` as the parent of each in-process `WorkerServer.di_scope`, share a single `WorkerServer` instance per `(worker_name, target)` across shared connections and `inject_worker_peer(..., shared=True)` channels (while isolating `shared=False` dedicated spawns and newly re-registered `register()` overrides), and execute `bridge_peer` P2P multi-channel routing in-process without a browser.
  - Add a headless Chromium non-COI probe (`tests/browser/probes/test_probe_worker_peer_channel.py`) verifying main-brokered P2P `MessageChannel` handoff between two Pyodide `PyWorker`s, zero main-thread RPC relay frames after handshake, and direct worker-to-worker `ArrayBuffer` zero-copy ownership detachment.

## Capabilities

### New Capabilities

- None

### Modified Capabilities

- `di-scope`: Detach disposed child `DIScope` instances from their parent's `_children` list on `dispose()` to prevent memory accumulation in long-lived parent scopes.
- `di-injection`: Provide hierarchical worker-lifetime (`WorkerServer.di_scope`) and per-RPC-call child `DIScope` resolution (including `inject(contextlib.AsyncExitStack)`) inside worker handlers and stream generators.
- `web-workers`: Add multi-channel `WorkerServer` (`attach_channel`, `detach_channel`, `(channel_id, req_id)` stream multiplexing, DI & `AsyncExitStack` lifecycle), `wc_peer_attach` handling in `run_worker`, and `inject_worker_peer(target, *, shared=True) -> WorkerClient` over the `wc_peer_*` main-brokered P2P `MessageChannel` protocol.
- `port-abstraction`: Add `PeerChannelRequest` and transport-level peer channel brokering hooks on `WorkerConnection` and `WorkerPort` (`BrowserWorkerPort` `MessageChannel` bridging and `ServerWorkerPort` SSR no-op parity) without UI or worker-runtime imports.
- `testing-module`: Extend `InProcessWorkerPort` and `TestRenderer` with `parent_scope` DI inheritance, shared `WorkerServer` multi-channel pooling per worker name, and browserless P2P `inject_worker_peer` simulation.
- `browser-probes`: Add non-COI worker-to-worker P2P `MessageChannel` and zero-copy `ArrayBuffer` transfer verification to the browser probe battery.

## Known Issues Addressed

- **None directly from `openspec/config.yaml` Known Issues**: The listed Signal, Component MD5, Element diffing, `BrowserHistoryPort.__del__`, partial Web API probing, and main-thread multi-app module-fallback items are orthogonal and remain unchanged. This change resolves a newly discovered `DIScope._children` retention leak on long-lived scopes before `WorkerServer` and server RPC introduce per-call child DI scopes.

## Non-goals

- Cross-tab worker sharing via `SharedWorker` or `BroadcastChannel` (this change targets single-page `DedicatedWorkerGlobalScope` P2P channels via `MessageChannel`).
- Implementing `RemoteDOMPort`, `WorkerAppRenderContext`, `BrokeredWorkerPort`, or the MicroPython main-thread JSONL renderer / broker (deferred to `feat-remote-dom-protocol-and-ports` and `feat-micropython-main-thread-renderer`, which consume the `wc_peer_*` protocol established here).
- Implementing `IndexedDBPort`, `BlobUrlPort`, `FilePort`, `DownloadPort`, or `SqliteWorkerConnection` (deferred to the Local-First and `webcompy-data` tracks, which consume `WorkerServer.di_scope` and `inject_worker_peer`).
- Server-side HTTP/WebSocket `RpcRequestContext` DI (tracked separately in `feat-server-rpc-request-context`).

## Impact

- **Core Package (`packages/webcompy/src/webcompy/`)**:
  - `di/_scope.py`, `di/_keys.py`
  - `ports/_worker.py`, `ports/__init__.py`, `ports/_browser/_worker.py`
  - `worker/_runtime.py`, `worker/_peer.py` (new), `worker/_client.py`, `worker/_composable.py`, `worker/__init__.py`
  - `__init__.py` (PEP 562 lazy re-export of `inject_worker_peer`)
- **Server Package (`packages/webcompy-server/src/webcompy_server/`)**: `ports/_worker.py` (`ServerWorkerPort.bridge_peer` SSR no-op parity).
- **Testing Package (`packages/webcompy-testing/src/webcompy_testing/`)**: `_worker.py` (`InProcessWorkerPort` shared `WorkerServer` channels, `parent_scope` inheritance, in-process peer brokering), `_renderer.py` (`InProcessWorkerPort(parent_scope=scope)` wiring).
- **Docs App (`docs_app/`)**: Regenerated API reference (`documents/api_core_data.md`, `documents/api_server_cli.md`, `documents/api_testing.md`), search index (`docs_search_index.py`), and `llms_preamble.md` cheat-sheet update for `inject_worker_peer`.
- **Tests (`tests/`)**: Unit tests for 10,000-cycle `DIScope` child disposal, `WorkerServer` multi-channel `req_id` isolation and per-call `AsyncExitStack` teardown, `inject_worker_peer` pooling/dedicated/self-target/error semantics, `InProcessWorkerPort` fake-port DI inheritance and Single-Writer sharing with `use_worker`, real PyScript browser tests (`tests/browser/test_worker_browser.py`), and non-COI browser probe (`tests/browser/probes/test_probe_worker_peer_channel.py`).
