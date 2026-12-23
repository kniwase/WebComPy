# Delta for websocket-composable-testing

## MODIFIED Requirements

### Requirement: force close verification [TEST-WS-009]

- **Traces**: `REQ-WS-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `force_close(4000, "heartbeat timeout")` on `OPEN` sets the synthetic `last_close` and `RECONNECTING`, then `OPEN` on reopen; on closed live connections, silent no-op; on SSR handles, warns and no-op; stale `1000` leaves `RECONNECTING`; `reconnect=False` yields `CLOSED` with zero retries; typed handles forward identically.

#### Scenario: Traced requirement 009 holds

- **WHEN** `force_close` is called on open, closed, SSR, stale-closed, and non-reconnecting connections through raw and typed handles against a fake port
- **THEN** every stated pass criterion SHALL hold with exact value equality
