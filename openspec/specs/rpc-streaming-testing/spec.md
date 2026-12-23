# rpc-streaming-testing Specification

## Purpose

Verification specification for `rpc-streaming`: each requirement traces exactly one `REQ-RPCSTR-*` requirement to deterministic tier-1 pass criteria, driven by fake streams, fake fetch/WebSocket transports, and in-process ASGI receive/send control. No wall-clock thresholds SHALL be used; cancellation and chunk-boundary cases SHALL be sequenced by test-controlled control flow.

## Requirements

### Requirement: Streaming registration verification [TEST-RPCSTR-001]

- **Traces**: `REQ-RPCSTR-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; async and sync generator registration, unsubscripted and non-iterable annotation rejection, mismatched generator kind and element type rejection, non-generator and duplicate-name rejection
- **Pass-Criteria**: Binding outcomes SHALL match exactly: async.

#### Scenario: Traced requirement 001 holds

- **WHEN** valid async/sync generator bindings and each invalid binding form are registered against `StreamingProcedure` contracts in-process
- **THEN** registered streaming flags, result schemas, and rejection outcomes SHALL match expectations exactly
- **AND** Sync generator functions with subscripted iterable annotations register with the element schema, while bare, mismatched-kind, non-generator, non-iterable, element-mismatched, and duplicate-name bindings are rejected.

### Requirement: RpcStream iteration and lifecycle verification [TEST-RPCSTR-002]

- **Traces**: `REQ-RPCSTR-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; per-item typed decoding, normal exhaustion CLOSED state, mid-stream error RpcError FAILED state, idempotent close and async with exit
- **Pass-Criteria**: Items SHALL be decoded per item, exhaustion SHALL end iteration in `CLOSED`, a mid-stream error SHALL raise `RpcError` in `FAILED`, double `close()` SHALL be a no-op, and `async with` exit SHALL close the stream, all sequenced by a fake stream transport.

#### Scenario: Traced requirement 002 holds

- **WHEN** a fake transport delivers typed items, then a terminal error, a normal finish, a double close, and an `async with` exit in separate cases
- **THEN** yielded instances, raised errors, states, and delivered-item counts SHALL match expectations exactly

### Requirement: Client-close cancellation verification [TEST-RPCSTR-003]

- **Traces**: `REQ-RPCSTR-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; HTTP close aborts fetch and stops generator, WebSocket close sends cancel notification and stops generator
- **Pass-Criteria**: HTTP close SHALL abort the fake fetch and WebSocket close SHALL send the stream-cancel notification, and in both cases the server generator SHALL stop with no further items produced, sequenced by fake transport and ASGI disconnect control.

#### Scenario: Traced requirement 003 holds

- **WHEN** active HTTP and WebSocket streams over fake transports are closed mid-stream
- **THEN** abort/cancel records, generator stop records, and post-close item counts SHALL match expectations exactly

### Requirement: Component-destroy stream cleanup verification [TEST-RPCSTR-004]

- **Traces**: `REQ-RPCSTR-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; component destroy closes active stream, destroy cancels transport and stops server generator
- **Pass-Criteria**: A stream created during component setup SHALL be closed on component destroy, its transport SHALL be cancelled, and its server-side generator SHALL stop, with no explicit `close()` call from the test.

#### Scenario: Traced requirement 004 holds

- **WHEN** a component with an active fake-transport stream created in setup is destroyed
- **THEN** stream state, cancel records, and generator stop records SHALL match expectations exactly

### Requirement: SSR empty-stream verification [TEST-RPCSTR-005]

- **Traces**: `REQ-RPCSTR-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; non-live client emits UserWarning and empty CLOSED stream, zero request and dispatch, no hydration transfer entries
- **Pass-Criteria**: Outside a live browser client, stream calls SHALL emit a `UserWarning`, return an immediately empty `CLOSED` stream, issue no request or in-process dispatch, and add no entries to the hydration transfer payload.

#### Scenario: Traced requirement 005 holds

- **WHEN** a stream client API is called with a non-live-client fetch port recording every dispatch attempt
- **THEN** the warning, empty iteration, `CLOSED` state, zero dispatch records, and empty payload SHALL match expectations exactly

### Requirement: WCPB binary stream reassembly verification [TEST-RPCSTR-006]

- **Traces**: `REQ-RPCSTR-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; split and coalesced frame reassembly to CLOSED, zero or oversized prefix RpcError FAILED, truncated stream and trailing bytes RpcError FAILED, error frame RpcError and byte-stream close
- **Pass-Criteria**: Length-prefixed frames SHALL reassemble across single-byte and coalesced fake byte chunks in order to `CLOSED`.

#### Scenario: Traced requirement 006 holds

- **WHEN** fake byte streams deliver split/coalesced valid frames, an oversized prefix, a mid-frame close, trailing bytes after `done`, and an `error` frame in separate cases
- **THEN** yielded items, order, raised errors, states, and byte-stream close records SHALL match expectations exactly
- **AND** Zero or over-limit prefixes, truncated streams, and trailing bytes after `done` SHALL raise `RpcError` in `FAILED` and close the byte stream; `error` frames SHALL raise `RpcError`.
