# websocket-composable-testing Specification

## Purpose

Verification specification for `websocket-composable`: each requirement traces exactly one `REQ-WS-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with CPython tests using a fake WebSocket port, without a browser or a real socket. No requirement requires a real socket.

## Requirements

### Requirement: connection handle verification [TEST-WS-001]
- **Traces**: `REQ-WS-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; duplicate text frame iteration, `OPEN` send recording, binary frame warning with public subscribers, binary frame exclusive binary-subscriber routing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: two identical text frames yield `["pong", "pong"]`; an `OPEN` send records exactly `["hello"]`; a binary frame with only public subscribers emits one `UserWarning` and yields no item; with a binary subscriber sharing the connection it is delivered only there, with no warning and no public item.

#### Scenario: Traced requirement 001 holds
- **WHEN** a fake port emits two identical text frames, an `OPEN` send is recorded, a binary frame is emitted with only public subscribers, and a binary frame is emitted with a binary subscriber sharing the connection
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: shared connection verification [TEST-WS-002]
- **Traces**: `REQ-WS-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; same URL and protocols single open, differing protocols separate opens, no-scope warning fallback, differing reconnect parameter warning
- **Pass-Criteria**: The traced behavior SHALL hold exactly: same URL and protocols record exactly one open call and each subscriber yields both messages; differing protocols record two open calls; each no-scope call emits a `UserWarning` and records its own open call; differing reconnect parameters on a shared connection emit a `UserWarning` and the first subscriber parameters govern.

#### Scenario: Traced requirement 002 holds
- **WHEN** subscribers attach with identical and differing URL, protocols, scope, and reconnect parameters against a fake port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: reconnect backoff verification [TEST-WS-003]
- **Traces**: `REQ-WS-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; abnormal close `RECONNECTING` transition, capped backoff delay sequence, clean close `CLOSED`, max-attempt exhaustion, retry open failure warning
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after `1006` state equals `RECONNECTING`; jitter stubbed to `1.0` delays equal `[1, 2, 4, 8, 16, 30, 30]`; `1000` yields `CLOSED` with zero new opens; `reconnect_max_attempts=2` yields `CLOSED` after both retries fail; a raising retry open emits a `UserWarning` and reschedules or closes.

#### Scenario: Traced requirement 003 holds
- **WHEN** a fake port emits closes `1006` and `1000`, retries fail, jitter is stubbed to `1.0`, and a retry open raises
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: last close verification [TEST-WS-004]
- **Traces**: `REQ-WS-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; initial `None`, `CloseInfo` after abnormal close, persistence across successful reopen
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `last_close` equals `None` before any close; after code `1006` it equals `CloseInfo(1006, "abnormal", False)`; after a successful reopen it still equals that value while state equals `OPEN`.

#### Scenario: Traced requirement 004 holds
- **WHEN** a fake port emits no close, then a `1006` close, then a successful reopen
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: disconnected send verification [TEST-WS-005]
- **Traces**: `REQ-WS-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default disconnected send warning, buffered FIFO flush on open, terminal close buffer discard
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a default disconnected send emits a `UserWarning` and records zero frames after open; buffered sends `"a"` and `"b"` flush as `["a", "b"]` on open; after terminal `CLOSED` the buffer is discarded, a further send emits a `UserWarning`, and recorded frames remain empty.

#### Scenario: Traced requirement 005 holds
- **WHEN** sends occur while disconnected under default and buffered settings, the connection opens, and a terminal close occurs
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: URL passthrough verification [TEST-WS-006]
- **Traces**: `REQ-WS-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; relative URL passthrough, absolute URL passthrough, absence of `AppConfig.base_url` prefix
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the fake port records the URL exactly as `"/ws"` for a relative call and exactly as the given absolute URL for an absolute call, with no `AppConfig.base_url` prefix in either recorded value.

#### Scenario: Traced requirement 006 holds
- **WHEN** `use_websocket` is called with relative and absolute URLs against a fake port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: SSR fallback verification [TEST-WS-007]
- **Traces**: `REQ-WS-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; server no-op handle warning, `CLOSED` state with `None` last close, empty iteration and zero opens, absent hydration entry
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with a server no-op port, calls emit one `UserWarning` each, state equals `CLOSED`, `last_close` equals `None`, iteration yields `[]`, sends warn with zero recorded frames, recorded open calls equal zero, and SSR output contains no hydration entry for the handle.

#### Scenario: Traced requirement 007 holds
- **WHEN** a page using `use_websocket` is rendered with a server no-op port and the handle send and iteration are exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: component destroy detachment verification [TEST-WS-008]
- **Traces**: `REQ-WS-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; destroy-hook subscriber removal, pre-existing hook preservation, last-detach socket close, garbage-collected handle detachment
- **Pass-Criteria**: The traced behavior SHALL hold exactly: invoking destroy hooks removes the subscriber, runs a pre-existing user hook exactly once, and closes the socket when it was the last subscriber with zero further open calls after last detach; a garbage-collected abandoned handle likewise leaves zero open connections.

#### Scenario: Traced requirement 008 holds
- **WHEN** a component using `use_websocket` is destroyed with a pre-existing hook, and an abandoned handle is garbage-collected against a fake port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: force close verification [TEST-WS-009]

- **Traces**: `REQ-WS-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; open `force_close` synthetic close info, closed and SSR no-op cases, stale close suppression, `reconnect=False` termination, typed-handle forwarding
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `force_close(4000, "heartbeat timeout")` on `OPEN` sets the synthetic `last_close` and `RECONNECTING`, then `OPEN` on reopen; on closed live connections, silent no-op; on SSR handles, warns and no-op; stale `1000` leaves `RECONNECTING`; `reconnect=False` yields `CLOSED` with zero retries; typed handles forward identically.

#### Scenario: Traced requirement 009 holds

- **WHEN** `force_close` is called on open, closed, SSR, stale-closed, and non-reconnecting connections through raw and typed handles against a fake port
- **THEN** every stated pass criterion SHALL hold with exact value equality
