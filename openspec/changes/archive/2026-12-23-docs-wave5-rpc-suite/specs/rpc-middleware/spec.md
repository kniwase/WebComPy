# Spec Delta

## ADDED Requirements

### Requirement: RpcMiddleware shall wrap HTTP JSON-RPC operations with a next function [REQ-RPCMW-001]

- **Boundary**: `api`

`RpcMiddleware` SHALL be an async callable receiving a context exposing `method: str`, typed `params` before encoding, mutable `headers: dict[str, str]`, and `result_type`, plus a `next` function. It SHALL apply to `call`, `notify`, `batch`, and streaming calls over HTTP. WebSocket transports SHALL NOT be intercepted.

#### Scenario: [API] Typed params visible before encoding

- **WHEN** `add` is called with `AddParams(a=1, b=2)` while a middleware is registered
- **THEN** the middleware's `ctx.params` SHALL be the `AddParams` instance, not a JSON string

### Requirement: Middleware may mutate args and headers before next [REQ-RPCMW-002]

- **Boundary**: `contract`

Client middleware MAY replace `ctx.params` before binary extraction or mutate `ctx.headers` before calling `next(ctx)`. Merged headers SHALL force back the transport-selected `Content-Type` (`application/json` with no binary buffers, else `application/vnd.webcompy.rpc-frame+bin`), dropping any middleware `Content-Type` variant.

#### Scenario: [Contract] Header injection reaches the wire

- **WHEN** middleware sets `ctx.headers["Authorization"] = "Bearer t"` and any `Content-Type` variant on a non-binary or binary RPC call
- **THEN** the fetch boundary SHALL receive `Authorization: Bearer t` with exactly the transport-selected `Content-Type`

#### Scenario: [Contract] Params substitution

- **WHEN** middleware replaces `ctx.params` with a new dataclass instance, with or without `bytes` fields, matching the procedure contract
- **THEN** binary extraction and envelope encoding SHALL reflect the substituted `ctx.params`

### Requirement: Scoping shall be expressed via context metadata inside middleware [REQ-RPCMW-003]

- **Boundary**: `api`

There SHALL be no per-procedure registration API; middleware SHALL inspect `ctx.method` and other context fields to decide whether to act. Batch contexts SHALL set `is_batch=True`, leave top-level `method` empty, and expose ordered `batch_entries` with `method`, `params`, and `result_type`.

#### Scenario: [API] Selective application

- **WHEN** a middleware acts only when `ctx.method == "add"` and another method is called
- **THEN** the other call SHALL pass through unchanged

### Requirement: Synthesized results shall keep validation guarantees [REQ-RPCMW-004]

- **Boundary**: `api`

For `call` and `batch`, a middleware MAY short-circuit via `next(ctx, response=...)` (a fragment or list of fragments). Each fragment SHALL be resolved through the same observable path as a network response: transfer-meta decoding, then schema decoding against `ctx.result_type`. Returning without `next` SHALL raise `RuntimeError`.

#### Scenario: [API] Mocked procedure result validated

- **WHEN** middleware short-circuits `add` via `next(ctx, response={"result": 3})`
- **THEN** the caller SHALL receive the value decoded through the same validation path as a server response

#### Scenario: [API] Malformed synthesis surfaces as RPC error

- **WHEN** middleware synthesizes a result failing schema validation for `ctx.result_type`
- **THEN** the caller SHALL receive an `RpcError` consistent with invalid-schema responses

### Requirement: Registries, plugin hooks, and utilities shall mirror the fetch system [REQ-RPCMW-005]

- **Boundary**: `api`

`RPC_MIDDLEWARE_KEY` SHALL resolve on the active DI scope to a per-render-context registry with additive `use(middleware)`; snapshot index 0 SHALL be outermost. `WebComPyPlugin.get_rpc_middlewares()` SHALL aggregate in declaration order, and `add_rpc_middleware(mw)` SHALL delegate to that registry or raise `RuntimeError` with no active registry.

#### Scenario: [API] Declaration-order aggregation

- **WHEN** plugins `[first, second]` each declare RPC middlewares
- **THEN** `first`'s middleware SHALL sit outermost relative to `second`'s

### Requirement: Streaming RPC shall support interception at stream start [REQ-RPCMW-006]

- **Boundary**: `contract`

On streaming calls, `next` SHALL resolve after the stream opens (status and headers committed, items unconsumed), and middleware MAY substitute the stream when calling `next`. Per-item decoding SHALL continue to apply to substituted streams.

#### Scenario: [Contract] Stream interception preserves item decoding

- **WHEN** middleware substitutes a synthetic item stream
- **THEN** each consumed item SHALL flow through the standard stream-item decoding path

### Requirement: webcompy_server SHALL provide stackable ServerRpcMiddleware around server RPC operations [REQ-RPCMW-007]

- **Boundary**: `api`

`webcompy_server` SHALL export `ServerRpcCall` (`method`, `params`, `kind` as `unary|notify|stream|subscribe`, `request_context`, `response_meta`), `NextServerRpcCall`, and `ServerRpcMiddleware`, excluded from browser wheels. They SHALL run outermost-first inside the per-operation `DIScope` across HTTP, SSE, and WebSocket RPC.

#### Scenario: [API] Auth ServerRpcMiddleware authenticates request and provides user principal to handler and partition_key

- **WHEN** a middleware reads `call.request_context.header("Authorization")`, calls `provide(CurrentUserKey, User("u-42"))`, and awaits `next_call(call)`
- **THEN** a bound handler and a subscription `partition_key` SHALL resolve `inject(CurrentUserKey) == User("u-42")` in that operation's child `DIScope`
- **AND** when it raises `RpcError(-32001, "Invalid token")` for a missing or invalid header, the handler SHALL NOT execute and the client SHALL receive JSON-RPC error `-32001`

#### Scenario: [API] Middleware registration order and stream lifetime wrapping

- **WHEN** two server plugins register `[mw_outer, mw_inner]` and an SSE or WebSocket streaming procedure yields three items
- **THEN** `mw_outer` SHALL enter before `mw_inner`, and both `finally` blocks SHALL run in reverse order only after the stream completes or is cancelled

## REMOVED Requirements

### Requirement: RpcMiddleware shall wrap HTTP JSON-RPC operations with a next function
**Reason**: Replaced by refreshed `REQ-RPCMW-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCMW-001` in ADDED Requirements above.

### Requirement: Middleware may mutate args and headers before next
**Reason**: Replaced by refreshed `REQ-RPCMW-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCMW-002` in ADDED Requirements above.

### Requirement: Scoping shall be expressed via context metadata inside middleware
**Reason**: Replaced by refreshed `REQ-RPCMW-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCMW-003` in ADDED Requirements above.

### Requirement: Synthesized results shall keep validation guarantees
**Reason**: Replaced by refreshed `REQ-RPCMW-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCMW-004` in ADDED Requirements above.

### Requirement: Registries, plugin hooks, and utilities shall mirror the fetch system
**Reason**: Replaced by refreshed `REQ-RPCMW-005` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCMW-005` in ADDED Requirements above.

### Requirement: Streaming RPC shall support interception at stream start
**Reason**: Replaced by refreshed `REQ-RPCMW-006` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCMW-006` in ADDED Requirements above.

### Requirement: webcompy_server SHALL provide stackable ServerRpcMiddleware around server RPC operations
**Reason**: Replaced by refreshed `REQ-RPCMW-007` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCMW-007` in ADDED Requirements above.
