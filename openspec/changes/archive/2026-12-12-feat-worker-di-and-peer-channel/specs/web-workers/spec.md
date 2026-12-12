# Spec Delta

## MODIFIED Requirements

### Requirement: Worker entrypoint runtime shall dispatch single, batch, notify, and stream calls

`webcompy.worker` SHALL expose a worker entrypoint runtime (`run_worker` / `WorkerServer`) that owns a worker-lifetime `DIScope` (`server.di_scope`), supports multiplexing multiple logical channels via `server.attach_channel(send) -> int` and `server.detach_channel(channel_id) -> None` (with optional constructor `send` attached as channel `0`), negotiates the main-thread `MessageChannel` handoff (`wc_init`) and peer `MessagePort` attachments (`wc_peer_attach`) in PyScript workers, processes incoming framed single requests, batch arrays, notifications, streaming calls, and `STREAM_CANCEL_METHOD` notifications per `channel_id` using `webcompy.rpc._dispatch` inside a per-call child `DIScope` providing `contextlib.AsyncExitStack`, keys active streams by `(channel_id, req_id)`, and posts framed responses with extracted transfer buffers back solely to the originating channel's sender.

#### Scenario: Dispatching single, batch, and notification frames in a worker
- **WHEN** the worker runtime receives framed single-request, batch-array, or id-less notification messages on an attached channel
- **THEN** it SHALL enter a per-call child `DIScope` with an `AsyncExitStack`, invoke `dispatch_payload` against the worker's `ProcedureRegistry`, emit no response for notifications, post framed results with transferables solely to that channel's sender for requests and batches, and await `AsyncExitStack.aclose()` before disposing the child `DIScope`

#### Scenario: Streaming dispatch honors STREAM_CANCEL_METHOD
- **WHEN** a worker starts a `StreamingProcedure` task via `run_stream_call` and subsequently receives `STREAM_CANCEL_METHOD` for that request `id`
- **THEN** the worker runtime SHALL cancel the active stream task and clean up its tracking entry

#### Scenario: Multi-channel multiplexing isolates overlapping request IDs and stream cancellation
- **WHEN** two independent `WorkerClient` channels attached via `attach_channel` concurrently send unary or `StreamingProcedure` requests sharing the same integer `req_id` (e.g. `1`) and one channel emits `STREAM_CANCEL_METHOD` for `id=1` or detaches via `detach_channel`
- **THEN** `WorkerServer` SHALL track streams by `(channel_id, req_id)`, deliver responses and stream items exclusively to each requester's channel, and cancel only the cancelling or detaching channel's stream while the other channel's stream continues uninterrupted

## ADDED Requirements

### Requirement: inject_worker_peer shall establish main-brokered direct P2P MessageChannel transports between workers

`webcompy.worker` SHALL expose `inject_worker_peer(target: str | WebWorker, *, shared: bool = True) -> WorkerClient` (lazily re-exported from top-level `webcompy`). `inject_worker_peer` SHALL validate `target` (non-empty `str` or `WebWorker`) and `shared` (`bool`), reject direct self-targeting (`target_name == self_worker_name`) synchronously with `WebComPyException`, and return a lazy-connecting `WorkerClient` synchronously. Inside a worker runtime, the first RPC transmission on a peer session SHALL send `wc_peer_request` over the caller's control channel so the main-thread broker resolves/spawns the target worker (sharing the single pooled target instance with `use_worker(target, shared=True)` when `shared=True`, or allocating a releasable `lease_id` session released via `wc_peer_release` when `shared=False`) and transfers a dedicated `MessageChannel` (`wc_peer_attach` to target, `wc_peer_ready` to caller, or `wc_peer_error` on failure). Subsequent RPC frames and `Transferable` binary buffers SHALL flow directly peer-to-peer over that `MessageChannel` without main-thread RPC relay, and `shared=True` peer sessions SHALL be pooled per target name on the caller worker's `di_scope` across repeated handler invocations.

#### Scenario: Worker-to-worker P2P RPC shares a Single-Writer worker with main-thread use_worker
- **WHEN** a UI component acquires `use_worker(db_worker, shared=True)` and a separate compute worker calls `peer = inject_worker_peer("local-db")` (or `inject_worker_peer(db_worker)`) and invokes typed `Procedure` or `StreamingProcedure` calls carrying `bytes` / `bytearray` payloads
- **THEN** the broker SHALL attach a new `MessageChannel` to the single running `db_worker` instance (`WorkerServer.attach_channel`) rather than spawning a duplicate worker
- **AND** after handshake, RPC frames and zero-copy `Transferable` buffers SHALL travel directly between the compute worker and `db_worker` without main-thread RPC relay

#### Scenario: Self-targeting and target spawn failures fail deterministically without deadlocking
- **WHEN** code running inside worker `"alpha"` calls `inject_worker_peer("alpha")` or `inject_worker_peer(WebWorker("alpha"))`
- **THEN** `inject_worker_peer()` SHALL immediately raise `WebComPyException` synchronously
- **WHEN** `inject_worker_peer("missing-worker")` is invoked and the broker cannot resolve or spawn `"missing-worker"`
- **THEN** the broker SHALL return `wc_peer_error` and the awaited RPC call SHALL reject with `RpcError` without hanging
