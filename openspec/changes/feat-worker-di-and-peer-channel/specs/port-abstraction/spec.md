# Spec Delta

## MODIFIED Requirements

### Requirement: WorkerPort and WorkerConnection shall abstract worker messaging without UI imports

`webcompy.ports` SHALL define `WorkerDescriptor`, `PeerChannelRequest`, `WorkerConnection`, `WorkerPort` ABCs, and `WORKER_PORT_KEY` for spawning workers, exchanging messages with transferable buffers, and brokering direct peer-to-peer worker channels. `WorkerConnection` SHALL expose `noop` (`False` default), `on_message`/`on_error` callbacks, `send()`, `close()` cleanup, and transport-level peer brokering hooks (`on_peer_request`, `on_peer_release`, `reject_peer_request`), and `WorkerPort` SHALL expose `bridge_peer(caller, target, *, req_id, lease_id=None)` without importing components, `Signal`s, or `webcompy.worker` internals.

#### Scenario: Spawning and closing a WorkerConnection cleans up listeners
- **WHEN** `conn = await worker_port.spawn(worker_spec)` establishes a connection and `await conn.close()` is subsequently called
- **THEN** `conn.ready` SHALL transition from `True` to `False` and attached message/error/peer callbacks or Pyodide proxies SHALL be detached and destroyed explicitly

#### Scenario: BrowserWorkerPort bridges a fresh MessageChannel between caller and target connections
- **WHEN** a spawned `BrowserWorkerConnection` receives a `wc_peer_request` control message and the pool invokes `browser_worker_port.bridge_peer(caller_conn, target_conn, req_id=req_id, lease_id=lease_id)`
- **THEN** `BrowserWorkerPort` SHALL allocate a new browser `MessageChannel`, transfer `port2` via `wc_peer_attach` to `target_conn`, and transfer `port1` via `wc_peer_ready` (carrying `req_id` and `lease_id`) to `caller_conn`

#### Scenario: ServerWorkerPort acts as a no-op port during SSR
- **WHEN** `ServerWorkerPort.spawn(worker_spec)` is called in `webcompy_server`
- **THEN** `ServerWorkerPort.noop` and the returned connection's `noop` SHALL be `True` without spawning background threads or worker processes, and `ServerWorkerPort.bridge_peer()` SHALL perform no operation
