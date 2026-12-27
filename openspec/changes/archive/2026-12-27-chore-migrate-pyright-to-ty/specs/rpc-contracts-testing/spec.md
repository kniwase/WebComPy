## MODIFIED Requirements

### Requirement: batch verification [TEST-RPCCON-008]

- **Traces**: `REQ-RPCCON-008`
- **Tier**: `tier-3`
- **Boundary-Classes**: order, hooks, unsupported transport, `return_exceptions`, empty, mixed/stream/sub, `ty` overloads
- **Pass-Criteria**: SHALL hold: order from one payload; `return_exceptions=True` returns `(value, RpcError)`; empty returns `()`; invalid inputs raise `RpcError`; `ty` passes `assert_type` with zero ignores.

#### Scenario: Traced requirement 008 holds

- **WHEN** heterogeneous, hook-based, unsupported-transport, failing, empty, mixed, streaming, and subscription inputs are passed to `batch` and `ty` checks the static `assert_type` fixtures
- **THEN** every stated pass criterion SHALL hold with exact value equality
