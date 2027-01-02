## MODIFIED Requirements

### Requirement: Worker entrypoint dispatch verification [TEST-WORKER-003]

- **Traces**: `REQ-WORKER-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract — single, batch, notify, stream cancel, shared `req_id` across two channels, detach, missing host or `controlPort`
- **Pass-Criteria**: SHALL hold: notifications emit no frame, replies stay on the caller channel, stream-cancel and detach stop only their targets, and missing host or `controlPort` raises `WebComPyException` with no fallback handler.

#### Scenario: Traced requirement 003 holds

- **WHEN** single, batch, and notification frames are dispatched, streams on two channels share one `req_id`, one stream is cancelled, one channel detaches, and `run_worker()` runs without `globalThis.__webcompy_worker_host__` or `controlPort`
- **THEN** per-channel frames, surviving streams, disposed child scopes, and raised `WebComPyException` errors SHALL match expectations exactly
