# fetch-middleware-testing Specification

## Purpose

Verification specification for `fetch-middleware`: each requirement traces exactly one `REQ-FETCHMW-*` requirement to deterministic, environment-independent pass criteria exercisable on CPython with a fake `FetchPort`, without a browser, network access, or wall-clock thresholds.

## Requirements

### Requirement: fetch and stream wrapping verification [TEST-FETCHMW-001]

- **Traces**: `REQ-FETCHMW-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; pass-through, header mutation, replacement request
- **Pass-Criteria**: The traced behavior SHALL hold exactly: unchanged calls reach the inner port once with identical request fields and unmodified results; mutations and replacements are observed verbatim.

#### Scenario: Traced requirement 001 holds

- **WHEN** pass-through, header-mutating, and replacement-request middlewares run over a recording fake port on all three operations
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: interception short-circuit verification [TEST-FETCHMW-002]

- **Traces**: `REQ-FETCHMW-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; return-without-next, synthetic-response short-circuit
- **Pass-Criteria**: The traced behavior SHALL hold exactly: synthetic returns and `next(response=...)` bypass inner middlewares and port with zero inner calls, including synthetic streams.

#### Scenario: Traced requirement 002 holds

- **WHEN** intercepting middlewares return synthetic values and call `next(response=...)` over a recording fake port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: chain order verification [TEST-FETCHMW-003]

- **Traces**: `REQ-FETCHMW-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; three-middleware entry/exit order, registration after wrapper installation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: middlewares `[a, b, c]` record entry `a, b, c` and exit `c, b, a` around one inner-port call; a middleware registered after wrapper installation observes the next request with entry/exit log entries and no reinstall.

#### Scenario: Traced requirement 003 holds

- **WHEN** `[a, b, c]` run through a wrapped fake port, then a late middleware is registered and another request runs
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: registry DI registration verification [TEST-FETCHMW-004]

- **Traces**: `REQ-FETCHMW-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `use` appends, snapshot immutability, fresh registry per context, active/inactive scope utility
- **Pass-Criteria**: The traced behavior SHALL hold exactly: snapshots are immutable and ordered, registries are fresh per context, and registration without an active registry raises `RuntimeError`.

#### Scenario: Traced requirement 004 holds

- **WHEN** registries are populated in active and inactive scopes across two contexts
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: plugin hook aggregation verification [TEST-FETCHMW-005]

- **Traces**: `REQ-FETCHMW-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; two contributing plugins in declaration order, default empty contribution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: plugins declared `[first, second]` register `first`'s middlewares before `second`'s, with `first` recording outermost entry order; a plugin with the default empty contribution registers nothing.

#### Scenario: Traced requirement 005 holds

- **WHEN** a render context initializes with two contributing plugins in declaration order plus one default plugin
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: streaming header-commit verification [TEST-FETCHMW-006]

- **Traces**: `REQ-FETCHMW-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; metadata recorded before iteration, synthetic stream consumption
- **Pass-Criteria**: The traced behavior SHALL hold exactly: stream metadata equals committed values before iteration, chunks then yield in order, and synthetic streams bypass the inner port.

#### Scenario: Traced requirement 006 holds

- **WHEN** a middleware records stream metadata before iterating, and a synthetic stream is supplied via `next(response=...)`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: port delegation verification [TEST-FETCHMW-007]

- **Traces**: `REQ-FETCHMW-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; transfer, cache, close, classification, absent delegates
- **Pass-Criteria**: The traced behavior SHALL hold exactly: transfer forwards and seeds cache, delegates run with stated absent defaults, classification mirrors the inner port, and blocked routes still reject.

#### Scenario: Traced requirement 007 holds

- **WHEN** a recording fake inner port with delegates and a rejecting handler is wrapped
- **THEN** every stated pass criterion SHALL hold with exact value equality
