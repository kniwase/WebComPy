# rpc-websocket-testing Specification

## Purpose

Verification specification for `rpc-websocket`: each requirement traces exactly one `REQ-RPCWS-*` requirement to deterministic, environment-independent pass criteria. Every requirement is verifiable in-process with a fake WebSocket port or an in-process ASGI WebSocket client, so every requirement is `tier-1` and no listening socket is required. Assertions compare exact frame types, envelope fields, cursor values, error codes, and call counts.

## Requirements

### Requirement: shared WebSocket call verification [TEST-RPCWS-001]

- **Traces**: `REQ-RPCWS-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; single call, error, batch, empty batch/notify, disconnect
- **Pass-Criteria**: The traced behavior SHALL hold exactly: call returns `5`; error code `-32601`; `batch` one array frame, ordered tuple; empty `batch()` returns `()` with zero frames; `notify` one id-less array frame, `None`; empty `notify()` `None`, zero frames; in-flight raises `RpcError` on disconnect, no retry frame.

#### Scenario: Traced requirement 001 holds

- **WHEN** calls, batch, notify, and an in-flight disconnect run against a fake WebSocket port
- **THEN** every stated pass criterion SHALL hold with exact frame, value, code, and frame-count equality
- **AND** the recorded envelopes SHALL equal the expected `method`, `params`, and `id` fields exactly

### Requirement: subscription event delivery verification [TEST-RPCWS-002]

- **Traces**: `REQ-RPCWS-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; cursor order, unsubscribe, late response
- **Pass-Criteria**: The traced behavior SHALL hold exactly: cursors `1`, `2` yield typed events in order with `last_cursor` equal to `2`; detach sends one `_webcompy.unsubscribe` with the exact `subscription_id`; the iterator finishes; a late event yields nothing and state remains `CLOSED`.

#### Scenario: Traced requirement 002 holds

- **WHEN** a subscription receives two cursor-bearing event frames on a fake port, then detaches, then receives a late event
- **THEN** every stated pass criterion SHALL hold with exact value, cursor, and frame equality

### Requirement: rejoin and catch-up verification [TEST-RPCWS-003]

- **Traces**: `REQ-RPCWS-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; rejoin `41`, rejoin `0`, replay order, overflow
- **Pass-Criteria**: The traced behavior SHALL hold exactly: rejoin sends `last_cursor` equal to `41`; replay is cursors `42`, `43`, `44` before live `45`; rejoin at `0` replays the covering buffer or answers `resync_required`; overflow sets `RESYNC_REQUIRED` with `subscription_id` equal to `null` and no later re-subscribe frame.

#### Scenario: Traced requirement 003 holds

- **WHEN** a fake-port client rejoins at cursors `41` and `0`, and an in-process ASGI server replays and overflows at the same values
- **THEN** every stated pass criterion SHALL hold with exact cursor values, frame order, and state equality

### Requirement: permanent termination verification [TEST-RPCWS-004]

- **Traces**: `REQ-RPCWS-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `ACTIVE`, `PENDING`, permanent close
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `ACTIVE` and `PENDING` subscriptions become `CLOSED` at permanent termination, iterators finish with zero further items, and zero subscribe frames follow a later reopen.

#### Scenario: Traced requirement 004 holds

- **WHEN** an `ACTIVE` and a `PENDING` subscription exist on a fake port and the connection terminates permanently, then reopens
- **THEN** every stated pass criterion SHALL hold with exact state, item-count, and frame-count equality

### Requirement: bounded replay buffer verification [TEST-RPCWS-005]

- **Traces**: `REQ-RPCWS-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; replay bound, reuse, connection teardown
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `replay_size` equal to `2` with cursors `1`, `2`, `3` emitted makes rejoin at `0` answer `resync_required`; a finished shared stream restarts on re-subscribe (generator count `2`); a connection-scope generator is cancelled exactly once per teardown path.

#### Scenario: Traced requirement 005 holds

- **WHEN** an in-process ASGI server uses `replay_size` `2`, finishes a shared stream, and tears down a connection-scope stream
- **THEN** every stated pass criterion SHALL hold with exact cursor, resync, and generator-count equality

### Requirement: heartbeat dead-connection verification [TEST-RPCWS-006]

- **Traces**: `REQ-RPCWS-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; ping, timeout, disabled, reserved names
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a tick sends `_webcompy.ping` with empty `params`; recorded last-frame time at the configured timeout with no frame records one force-close with code `4000`; disabled heartbeat sends zero pings; `_webcompy.` registration raises and registers nothing.

#### Scenario: Traced requirement 006 holds

- **WHEN** a fake-port client runs heartbeat ticks with controlled recorded frame times, once with heartbeat disabled
- **THEN** every stated pass criterion SHALL hold with exact frame, code, and count equality

### Requirement: reserved close notification verification [TEST-RPCWS-007]

- **Traces**: `REQ-RPCWS-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; close `1011`, reserved registration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `_webcompy.close` receives close code `1011` with no result frame; `_webcompy.`-prefixed registration raises and leaves the registry unchanged.

#### Scenario: Traced requirement 007 holds

- **WHEN** an in-process ASGI client sends `_webcompy.close` on an open connection and a reserved name is registered
- **THEN** every stated pass criterion SHALL hold with exact close-code and registry equality

### Requirement: SSR no-socket verification [TEST-RPCWS-008]

- **Traces**: `REQ-RPCWS-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; SSR call/stream/subscribe, SSG payload
- **Pass-Criteria**: The traced behavior SHALL hold exactly: outside a live client, one `UserWarning` and zero socket opens; a call raises `RpcError`; a stream yields zero items; subscription state equals `CLOSED`; the SSG payload equals the no-client payload.

#### Scenario: Traced requirement 008 holds

- **WHEN** `RpcWsClient` is constructed and used outside a live client, and a page using it is statically generated
- **THEN** every stated pass criterion SHALL hold with exact warning, exception, state, and payload equality

### Requirement: flagged stream wire verification [TEST-RPCWS-009]

- **Traces**: `REQ-RPCWS-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; ack, events, done, error, cancel
- **Pass-Criteria**: The traced behavior SHALL hold exactly: ack id `7` with a `stream_id` string result; items are `_webcompy.event` with `stream_id` and `data`, no `cursor`; exhaustion sends one `_webcompy.stream_done`; error sends one `_webcompy.stream_error` with exact code/message/data and no done after; cancel records one cancellation.

#### Scenario: Traced requirement 009 holds

- **WHEN** flagged streams run to exhaustion, raise mid-stream, and are cancelled against an in-process ASGI server
- **THEN** every stated pass criterion SHALL hold with exact frame, field, and code equality
- **AND** the ack SHALL equal `{"jsonrpc": "2.0", "result": {"stream_id": <str>}, "id": 7}`

### Requirement: per-call stream isolation verification [TEST-RPCWS-010]

- **Traces**: `REQ-RPCWS-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; isolation, socket close, fail-fast
- **Pass-Criteria**: The traced behavior SHALL hold exactly: identical params start `2` generators with distinct `stream_id` values; socket close cancels that connection's generators exactly once each; disconnected iteration raises `RpcError`; zero resubscribe frames follow reopen.

#### Scenario: Traced requirement 010 holds

- **WHEN** two in-process ASGI clients stream identical params, one socket closes, and the fake-port client disconnects mid-stream
- **THEN** every stated pass criterion SHALL hold with exact instance-count, cancellation-count, and exception equality

### Requirement: typed stream call verification [TEST-RPCWS-011]

- **Traces**: `REQ-RPCWS-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; open stream, closed raise, cancel frame
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an open stream yields decoded items in order; a closed client raises `RpcError` with zero frames sent; `close()` sends one `_webcompy.stream_cancel` with the acked `stream_id`.

#### Scenario: Traced requirement 011 holds

- **WHEN** a streaming contract runs over a fake port, then is invoked on a closed client, then an active stream is closed
- **THEN** every stated pass criterion SHALL hold with exact item, exception, and frame equality

### Requirement: DI scope execution verification [TEST-RPCWS-012]

- **Traces**: `REQ-RPCWS-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; cookie, transport, stack cleanup paths
- **Pass-Criteria**: The traced behavior SHALL hold exactly: handlers record `session` equal to `"ws-tok"` and transport `"ws"`; each `AsyncExitStack` callback runs once per path, before disposal on cancel and disconnect; the parent retains zero disposed children.

#### Scenario: Traced requirement 012 holds

- **WHEN** an in-process ASGI client connects with `Cookie: session=ws-tok`, completes, errors, cancels, and disconnects
- **THEN** every stated pass criterion SHALL hold with exact recorded values, counts, and ordering

### Requirement: subscription partition isolation verification [TEST-RPCWS-013]

- **Traces**: `REQ-RPCWS-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; isolation, sharing, missing key, middleware
- **Pass-Criteria**: The traced behavior SHALL hold exactly: Tenants A and B start `2` generators and receive only their own events; a second A keeps the count at `2`; a missing key answers `-32000` with count unchanged; a middleware `RpcError` answers its exact code with no generator.

#### Scenario: Traced requirement 013 holds

- **WHEN** three in-process ASGI connections subscribe across two partitions, then an unpartitioned and a middleware-rejected subscribe arrive
- **THEN** every stated pass criterion SHALL hold with exact generator counts, event values, and error codes

### Requirement: adaptive framing and backpressure verification [TEST-RPCWS-014]

- **Traces**: `REQ-RPCWS-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; text/`WCPB`, malformed, bound, control frames
- **Pass-Criteria**: The traced behavior SHALL hold exactly: zero-binary is text JSON equal to the envelope; binary starts with `WCPB` and decodes to the exact `bytes`; malformed binary answers `-32700`; pending never exceeds bound `2` while ping answers pong and cancel records one cancellation.

#### Scenario: Traced requirement 014 holds

- **WHEN** scalar, binary, batch, and backpressured stream frames run against a blocking in-process ASGI socket, followed by malformed binary bytes
- **THEN** every stated pass criterion SHALL hold with exact frame-type, byte, code, bound-count, and control-frame equality
