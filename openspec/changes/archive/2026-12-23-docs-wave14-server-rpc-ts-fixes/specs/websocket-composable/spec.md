# Delta for websocket-composable

## MODIFIED Requirements

### Requirement: The WebSocket handle shall support force-closing with a non-normal close code [REQ-WS-009]

- **Boundary**: `api`

`force_close(code=4000, reason="")` SHALL record synthetic `CloseInfo(code, reason, False)` and close the socket while keeping reconnect active. On an explicitly closed live connection it SHALL be a silent no-op; on an SSR handle it SHALL warn and no-op; stale closes are ignored and typed handles forward it.

#### Scenario: [API] Force close engages the reconnect loop

- **WHEN** `force_close(4000, "heartbeat timeout")` is called on an open connection
- **THEN** `.last_close` SHALL report `CloseInfo(4000, "heartbeat timeout", False)`
- **AND** `.state` SHALL become `RECONNECTING` and return to `OPEN` on recovery

#### Scenario: [API] Force close is a no-op on a closed connection

- **WHEN** `force_close(...)` is called after the connection is explicitly closed or terminated (or on an SSR fallback handle)
- **THEN** no transition SHALL occur and no error SHALL be raised (emitting `UserWarning` only on the SSR fallback handle)

#### Scenario: [API] Stale close events after force close are ignored

- **WHEN** the old socket fires its own close event with code `1000` after `force_close`
- **THEN** the connection SHALL NOT terminate and the reconnect loop SHALL continue

#### Scenario: [API] Force close on a non-reconnecting connection terminates it

- **WHEN** `force_close(4000)` is called on an open connection configured with `reconnect=False`
- **THEN** `.state` SHALL become `CLOSED` with no reconnect scheduled
