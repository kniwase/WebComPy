# Spec Delta

## ADDED Requirements

### Requirement: BrokeredWorkerPort shall spawn and bridge workers from inside an App Worker via wc_peer protocol

Inside `WorkerAppRenderContext`, `WORKER_PORT_KEY` SHALL resolve to `BrokeredWorkerPort` backed by the active `RemoteTransport`. `BrokeredWorkerPort` SHALL translate `use_worker(worker, shared=...)` and `inject_worker_peer(target, shared=...)` connection requests into `wc_peer_request` envelopes (`shared=True` for pooled spawns and `shared=False` for dedicated spawns, emitting `wc_peer_release` when a dedicated connection closes), accept the transferred `MessagePort` (or in-process `WorkerConnection` in headless tests) via `wc_peer_ready`, propagate `wc_peer_error` failures as `WebComPyException` / `RpcError`, and exchange subsequent `wc_rpc` frames and `Transferable` binary buffers directly peer-to-peer with the target worker without main-thread RPC relay.

#### Scenario: App Worker component use_worker shares a Single-Writer worker with a sibling Compute Worker
- **WHEN** a component mounted inside `WorkerAppRenderContext` calls `use_worker(db_worker, shared=True)` and a sibling compute worker calls `inject_worker_peer("local-db")`
- **THEN** `BrokeredWorkerPort` and `inject_worker_peer` SHALL both negotiate via `wc_peer_request` / `wc_peer_ready` to attach independent channels onto the single shared `db_worker` `WorkerServer` instance and exchange binary payloads directly peer-to-peer
