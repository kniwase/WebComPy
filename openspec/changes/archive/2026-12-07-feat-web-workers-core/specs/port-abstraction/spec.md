## ADDED Requirements

### Requirement: WorkerPort and WorkerConnection shall abstract worker messaging without UI imports

`webcompy.ports` SHALL define `WorkerConnection`, `WorkerPort` ABCs, and `WORKER_PORT_KEY` for spawning workers and exchanging messages with transferable buffers. Implementations SHALL expose `noop` (`False` default), `on_message`/`on_error` callbacks, `send()`, and explicit `close()` cleanup without importing components, `Signal`s, or `webcompy.worker` internals.

#### Scenario: Spawning and closing a WorkerConnection cleans up listeners

- **WHEN** `conn = await worker_port.spawn(worker_spec)` establishes a connection and `await conn.close()` is subsequently called
- **THEN** `conn.ready` SHALL transition from `True` to `False` and attached message/error callbacks or Pyodide proxies SHALL be detached and destroyed explicitly

#### Scenario: ServerWorkerPort acts as a no-op port during SSR

- **WHEN** `ServerWorkerPort.spawn(worker_spec)` is called in `webcompy_server`
- **THEN** `ServerWorkerPort.noop` and the returned connection's `noop` SHALL be `True` without spawning background threads or worker processes
