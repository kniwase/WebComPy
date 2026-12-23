# Delta for rpc-contracts-testing

## MODIFIED Requirements

### Requirement: notify verification [TEST-RPCCON-004]

- **Traces**: `REQ-RPCCON-004`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; single `[envelope]` array, multiple in one array, hook delegation, unsupported custom transport, empty no-op, mixed transports, streaming and subscription rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: one and two calls each produce one id-less array payload and no result; hook transports receive one delegation; empty input records zero I/O; custom transports without hooks and mixed/streaming/subscription inputs each raise `RpcError`.

#### Scenario: Traced requirement 004 holds

- **WHEN** single, multiple, empty, unsupported-transport, mixed, streaming, and subscription inputs are passed to `notify`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: batch verification [TEST-RPCCON-008]

- **Traces**: `REQ-RPCCON-008`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; heterogeneous order, hook delegation, unsupported custom transport, return_exceptions, empty, mixed transports, streaming and subscription rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: results return in input order from one payload; `return_exceptions=True` returns `(value, RpcError)`; empty returns `()` with zero I/O; unsupported custom transports and invalid inputs each raise `RpcError`.

#### Scenario: Traced requirement 008 holds

- **WHEN** heterogeneous, hook-based, unsupported-transport, failing, empty, mixed, streaming, and subscription inputs are passed to `batch`
- **THEN** every stated pass criterion SHALL hold with exact value equality
