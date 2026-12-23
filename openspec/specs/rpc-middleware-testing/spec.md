# rpc-middleware-testing Specification

## Purpose

Verification specification for `rpc-middleware`: each requirement traces exactly one `REQ-RPCMW-*` requirement to deterministic, environment-independent pass criteria exercisable on CPython with fake fetch/stream boundaries, without a browser, network access, or wall-clock thresholds.

## Requirements

### Requirement: HTTP wrapping and typed context verification [TEST-RPCMW-001]

- **Traces**: `REQ-RPCMW-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; typed `ctx.params` before encoding, `call`/`notify`/`batch`/streaming coverage, WebSocket non-interception
- **Pass-Criteria**: The traced behavior SHALL hold exactly: recorded contexts carry the typed params instance and result type for each HTTP operation kind, and a WebSocket operation records zero middleware entries.

#### Scenario: Traced requirement 001 holds

- **WHEN** a recording middleware runs over fake HTTP call, notify, batch, and streaming operations plus a fake WebSocket operation
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: params and header mutation verification [TEST-RPCMW-002]

- **Traces**: `REQ-RPCMW-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; params substitution with and without `bytes`, Authorization injection, `Content-Type` force-back for JSON and WCPB, case-variant drop
- **Pass-Criteria**: The traced behavior SHALL hold exactly: encoded payloads reflect substituted params, and recorded wire headers carry the injected Authorization with exactly one transport-selected `Content-Type`.

#### Scenario: Traced requirement 002 holds

- **WHEN** mutating middlewares substitute params and set Authorization plus `Content-Type` variants over recording fake fetches for JSON and WCPB calls
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: context-metadata scoping verification [TEST-RPCMW-003]

- **Traces**: `REQ-RPCMW-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; method-selective pass-through, batch `is_batch` flag, empty top-level method, ordered batch entries
- **Pass-Criteria**: The traced behavior SHALL hold exactly: non-matching methods pass through unchanged, and batch contexts record `is_batch=True`, empty `method`, and entries in call order with method, params, and result type.

#### Scenario: Traced requirement 003 holds

- **WHEN** a method-selective recording middleware observes a single call, a non-matching call, and a two-entry batch
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: synthesized result validation verification [TEST-RPCMW-004]

- **Traces**: `REQ-RPCMW-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid synthesized call result, transfer-meta decoding, invalid-schema `RpcError`, batch fragment list, bare return without `next`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: valid fragments decode to typed values with zero terminal dispatches, invalid fragments raise `RpcError`, and returning without `next` raises `RuntimeError`.

#### Scenario: Traced requirement 004 holds

- **WHEN** synthesizing middlewares return valid, meta-carrying, invalid, and batch-list fragments, and one middleware returns without calling `next`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: registry and plugin aggregation verification [TEST-RPCMW-005]

- **Traces**: `REQ-RPCMW-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; DI registry `use` appends, snapshot order, plugin declaration order, utility delegation, inactive scope
- **Pass-Criteria**: The traced behavior SHALL hold exactly: snapshots list plugin middlewares in declaration order with index 0 outermost, utility registration appends last, and registration with no active registry raises `RuntimeError`.

#### Scenario: Traced requirement 005 holds

- **WHEN** two plugins declare middlewares in order, utility registration appends another, and registration is attempted with no active registry
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: streaming interception verification [TEST-RPCMW-006]

- **Traces**: `REQ-RPCMW-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; stream-open resolution before item consumption, stream substitution, per-item decoding of substituted items
- **Pass-Criteria**: The traced behavior SHALL hold exactly: status and headers are recorded before any item is consumed, and substituted items decode item-by-item in order to exact typed values.

#### Scenario: Traced requirement 006 holds

- **WHEN** a recording middleware substitutes a synthetic stream over a fake streaming boundary and the caller consumes all items
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: server middleware verification [TEST-RPCMW-007]

- **Traces**: `REQ-RPCMW-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; DI provide to handler/`partition_key`, `RpcError` skip, entry/stream-`finally` order
- **Pass-Criteria**: The traced behavior SHALL hold exactly: provides resolve in handler and `partition_key`, `RpcError(-32001)` skips the handler, `finally` runs inner-then-outer after completion/cancellation.

#### Scenario: Traced requirement 007 holds

- **WHEN** recording server middlewares wrap unary, subscription, and three-item streaming operations, including one raising `RpcError(-32001)`
- **THEN** every stated pass criterion SHALL hold with exact value equality
