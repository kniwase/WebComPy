# rpc-contracts-testing Specification

## Purpose

Verification specification for `rpc-contracts`: each requirement traces exactly one `REQ-RPCCON-*` requirement to deterministic, environment-independent pass criteria exercisable on CPython with fake transports, without a browser, network access, or wall-clock thresholds.

## Requirements

### Requirement: Procedure contract verification [TEST-RPCCON-001]

- **Traces**: `REQ-RPCCON-001`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; typed call resolves, awaitable without I/O, reserved name, non-type argument, non-dataclass params
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the fake transport records one `call` with the declared name, params, and result type and resolves `5`; construction performs no I/O; reserved-name, non-type, and non-dataclass inputs each raise at construction.

#### Scenario: Traced requirement 001 holds

- **WHEN** a `Procedure` is called with a recording fake transport and invalid constructions are attempted
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: StreamingProcedure contract verification [TEST-RPCCON-002]

- **Traces**: `REQ-RPCCON-002`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; stream handle returned without awaiting, element type forwarded
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the fake transport records one `stream` call with name, params, and element result type, and the returned handle is that stream object without an await.

#### Scenario: Traced requirement 002 holds

- **WHEN** a `StreamingProcedure` is called against a recording fake transport
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Subscription contract verification [TEST-RPCCON-003]

- **Traces**: `REQ-RPCCON-003`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; replay defaults, invalid replay, invalid scope, connection with partition key, subscribe delegation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: defaults and declared values are stored verbatim; invalid replay, scope, and `connection` with `partition_key` raise; calling records one `subscribe` with the event type.

#### Scenario: Traced requirement 003 holds

- **WHEN** `Subscription` contracts with default, custom, and invalid arguments are constructed and called against a fake transport
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: notify verification [TEST-RPCCON-004]

- **Traces**: `REQ-RPCCON-004`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; single `[envelope]` array, multiple in one array, hook delegation, unsupported custom transport, empty no-op, mixed transports, streaming and subscription rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: one and two calls each produce one id-less array payload and no result; hook transports receive one delegation; empty input records zero I/O; custom transports without hooks and mixed/streaming/subscription inputs each raise `RpcError`.

#### Scenario: Traced requirement 004 holds

- **WHEN** single, multiple, empty, unsupported-transport, mixed, streaming, and subscription inputs are passed to `notify`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: RpcTransport surface verification [TEST-RPCCON-005]

- **Traces**: `REQ-RPCCON-005`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; call, notify, stream, subscribe conformance, object-form params
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the WebSocket client records all four operations against their transports, and a dataclass params instance appears in the envelope `params` member with no wrapper key.

#### Scenario: Traced requirement 005 holds

- **WHEN** call, notify, stream, and subscribe run through the WebSocket client with a recording channel
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: RpcHttpClient verification [TEST-RPCCON-006]

- **Traces**: `REQ-RPCCON-006`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; no-argument construction, server-render call recording, subscribe rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: construction takes no arguments; a server-render call resolves with zero network requests and one hydration transfer entry; `subscribe` raises `RpcError`.

#### Scenario: Traced requirement 006 holds

- **WHEN** an `RpcHttpClient` is constructed with no arguments, used during server rendering, and asked to subscribe
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: RpcCall verification [TEST-RPCCON-007]

- **Traces**: `REQ-RPCCON-007`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; single await, double await, no truth value, no length
- **Pass-Criteria**: The traced behavior SHALL hold exactly: one await performs one transport call and resolves `5`; a second await raises `RuntimeError`; `bool` and `len` each raise `TypeError`.

#### Scenario: Traced requirement 007 holds

- **WHEN** an `RpcCall` from a fake transport is awaited twice and its truth value and length are evaluated
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: batch verification [TEST-RPCCON-008]

- **Traces**: `REQ-RPCCON-008`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; heterogeneous order, hook delegation, unsupported custom transport, return_exceptions, empty, mixed transports, streaming and subscription rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: results return in input order from one payload; `return_exceptions=True` returns `(value, RpcError)`; empty returns `()` with zero I/O; unsupported custom transports and invalid inputs each raise `RpcError`.

#### Scenario: Traced requirement 008 holds

- **WHEN** heterogeneous, hook-based, unsupported-transport, failing, empty, mixed, streaming, and subscription inputs are passed to `batch`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: bind validation verification [TEST-RPCCON-009]

- **Traces**: `REQ-RPCCON-009`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; matching bind, parameter and result mismatch, generator mismatches, subscription element mismatch, decorator form, bind-time partition key
- **Pass-Criteria**: The traced behavior SHALL hold exactly: matching implementations register in both forms; every mismatch raises naming the offending annotation; bind-time `partition_key` is stored only for shared subscriptions.

#### Scenario: Traced requirement 009 holds

- **WHEN** matching and mismatching implementations binding each contract kind are registered directly and as decorators
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: schema module import verification [TEST-RPCCON-010]

- **Traces**: `REQ-RPCCON-010`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; client-safe imports only, no server-only imports in schema module
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a schema module importing only client-safe core, dataclasses, and typing imports successfully with server-only modules absent from its import list.

#### Scenario: Traced requirement 010 holds

- **WHEN** a client-safe-only schema module is imported in an environment without server-only modules
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: no DI scope verification [TEST-RPCCON-011]

- **Traces**: `REQ-RPCCON-011`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; construction at import time with no app or DI scope active
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `Procedure`, `StreamingProcedure`, and `Subscription` objects construct with no active DI scope and no app instance, raising no error.

#### Scenario: Traced requirement 011 holds

- **WHEN** all three contract kinds are constructed before any app or DI scope exists
- **THEN** every stated pass criterion SHALL hold with exact value equality
