# Spec Delta

## Purpose

Verification specification for `fetch-middleware`: each requirement traces exactly one `REQ-FETCHMW-*` requirement to deterministic, environment-independent pass criteria exercisable on CPython with a fake `FetchPort`, without a browser, network access, or wall-clock thresholds.

## ADDED Requirements

### Requirement: fetch and stream wrapping verification [TEST-FETCHMW-001]

- **Traces**: `REQ-FETCHMW-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; pass-through on `fetch`/`stream`/`stream_bytes`, header mutation, replacement request, `bytes` body
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an unchanged `next(request)` on each operation reaches the fake inner port once with identical `url`/`method`/`headers`/`body` (including a `bytes` body) and returns its result unmodified; a mutated `request.headers` value and a replacement `FetchRequest` are each observed verbatim by the inner port.

#### Scenario: Traced requirement 001 holds

- **WHEN** pass-through, header-mutating, and replacement-request middlewares run over a recording fake port on all three operations
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: interception short-circuit verification [TEST-FETCHMW-002]

- **Traces**: `REQ-FETCHMW-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; return-without-`next`, `next(response=...)` on `fetch`, synthetic stream on `stream`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a middleware returning a constructed `Response` without calling `next` yields that response with zero inner-port calls; `next(request, response=synthetic)` invokes neither inner middlewares nor the inner port and returns the synthetic object through outer middlewares; the streaming form yields the synthetic stream's chunks with zero inner `stream` calls.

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
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `use(a)` then `use(b)` yields snapshot `(a, b)` and an earlier snapshot is unchanged by a later `use`; two context registries are distinct objects each starting empty; `add_fetch_middleware` appends to the active-scope registry and raises `RuntimeError` with no active registry.

#### Scenario: Traced requirement 004 holds

- **WHEN** registries are populated via `use` and `add_fetch_middleware` in active and inactive scopes across two contexts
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
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after `await next(request)` on `stream`, recorded `(status_code, ok)` equals `(200, True)` and `headers` equal the fake port's committed headers before any chunk is collected; consuming the stream then yields the fake chunks; a synthetic stream supplied via `next(response=...)` yields its chunks with zero inner `stream` calls.

#### Scenario: Traced requirement 006 holds

- **WHEN** a middleware records stream metadata before iterating, and a synthetic stream is supplied via `next(response=...)`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: port delegation verification [TEST-FETCHMW-007]

- **Traces**: `REQ-FETCHMW-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; transfer seeding/collection, cache clear, close, self-site classification, `noop`, absent delegates, blocked route
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `populate_from_transfer(data)` forwards the identical `data` mapping to the inner port and later matching fetches hit the seeded cache; `get_transfer_data()` returns inner entries (`{}` when unsupported); `clear_cache()` and `close()` invoke inner delegates (absent `close` returns `None`); `is_self_site_url` and `noop` equal inner values (`False` when absent); a rejecting blocked-route inner handler still rejects the route when reached through `next`.

#### Scenario: Traced requirement 007 holds

- **WHEN** a recording fake inner port with transfer, cache, close, classification, and `noop` delegates plus a rejecting blocked-route handler is wrapped
- **THEN** every stated pass criterion SHALL hold with exact value equality
