## MODIFIED Requirements

### Requirement: Worker entrypoint runtime shall dispatch single, batch, notify, and stream calls [REQ-WORKER-003]

- **Boundary**: `contract`

The worker entrypoint runtime (`run_worker`, `WorkerServer`) SHALL run with a worker-lifetime DI scope, multiplex channels via `attach_channel` / `detach_channel`, and attach directly to `globalThis.__webcompy_worker_host__.controlPort` in Pyodide workers, raising `WebComPyException` when the host bridge or control port is absent. Each call SHALL dispatch in a child DI scope keyed by `(channel_id, req_id)`.

#### Scenario: [Contract] Dispatching single, batch, and notification frames in a worker

- **WHEN** the worker runtime receives framed single-request, batch-array, or id-less notification messages on an attached channel
- **THEN** it SHALL dispatch in a per-call child DI scope, emit no response for notifications, post framed results with transferables only to that channel's sender, and dispose the child scope after dispatch completes

#### Scenario: [Contract] Streaming dispatch honors stream cancellation

- **WHEN** a worker starts a `StreamingProcedure` task and subsequently receives a stream-cancel frame for that request id
- **THEN** the worker runtime SHALL cancel the active stream task and remove its tracking entry

#### Scenario: [Contract] Multi-channel multiplexing isolates overlapping request IDs and stream cancellation

- **WHEN** two channels attached via `attach_channel` concurrently send requests sharing the same integer `req_id` and one channel cancels its stream or detaches via `detach_channel`
- **THEN** streams SHALL be tracked by `(channel_id, req_id)`, responses SHALL reach only each requester's channel, and only the cancelling or detaching channel's stream SHALL stop

#### Scenario: [Contract] run_worker rejects missing host bridge or control port

- **WHEN** `run_worker()` is invoked in a worker without `globalThis.__webcompy_worker_host__` or without its `controlPort`
- **THEN** `run_worker()` SHALL raise `WebComPyException` without registering fallback message handlers
