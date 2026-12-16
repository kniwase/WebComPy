# RPC Middleware

## Purpose

Stackable processors around the HTTP JSON-RPC transports that let applications and plugins observe and transform typed procedure arguments, inject transport headers (auth tokens, tracing), short-circuit calls with validated synthetic results (browser-side mocks), and intercept streaming operations — without exposing the JSON-RPC wire format to middleware authors.

## Requirements

### Requirement: RpcMiddleware shall wrap HTTP JSON-RPC operations with a next function

`RpcMiddleware` SHALL be an async callable receiving a context exposing `method: str`, `params: Any` (the typed dataclass before encoding), mutable `headers: dict[str, str]`, and `result_type`, plus a `next` function. The middleware SHALL apply to `call`, `notify`, `batch`, and streaming calls over the HTTP transport. WebSocket transports SHALL NOT be intercepted.

#### Scenario: Typed params visible before encoding

- **WHEN** `await add(transport, AddParams(a=1, b=2))` is invoked with a registered middleware
- **THEN** the middleware's `ctx.params` is the `AddParams` instance (not a JSON string)

### Requirement: Middleware may mutate args and headers before next

Client `RpcMiddleware` MAY replace `ctx.params` (before WCPB extraction) or mutate `ctx.headers` before calling `next(ctx)`. Merged headers SHALL combine onto the transport headers while preserving the transport-selected `Content-Type` (`application/json` when post-middleware params extract zero binary buffers, or `application/vnd.webcompy.rpc-frame+bin` when binary buffers exist) regardless of middleware header mutations.

#### Scenario: Header injection reaches the wire

- **WHEN** middleware sets `ctx.headers["Authorization"] = "Bearer t"` on a non-binary or binary RPC call
- **THEN** the underlying `FetchPort` receives `Authorization: Bearer t` alongside the transport-selected `Content-Type` (`application/json` or `application/vnd.webcompy.rpc-frame+bin`)

#### Scenario: Params substitution

- **WHEN** middleware replaces `ctx.params` with a new dataclass instance (with or without `bytes` fields) matching the procedure contract
- **THEN** WCPB extraction and envelope encoding SHALL reflect the substituted `ctx.params` instance

### Requirement: Scoping shall be expressed via context metadata inside middleware

There SHALL be no per-procedure registration API; middlewares SHALL inspect `ctx.method` (and other context fields) to decide whether to act. Batch dispatches SHALL expose batch-level metadata on the context so middleware can distinguish them from single calls.

#### Scenario: Selective application

- **WHEN** a middleware only acts when `ctx.method == "add"` and another method is called
- **THEN** the other call passes through unchanged

### Requirement: Synthesized results shall keep validation guarantees

A middleware MAY short-circuit by calling `next(ctx, response={"result": ..., "meta": ...})`. The chain runner SHALL feed the synthesized fragment through the same result-resolution path as network responses (`apply_transfer_meta` then schema decoding against `ctx.result_type`) so meta decoding and type validation are never bypassed. Returning a bare value without calling `next` SHALL not be supported.

#### Scenario: Mocked procedure result validated

- **WHEN** middleware short-circuits `add` via `next(ctx, response={"result": 3})`
- **THEN** the caller receives the value decoded through the same validation path as a server response

#### Scenario: Malformed synthesis surfaces as RPC error

- **WHEN** middleware synthesizes a result that fails schema validation for `ctx.result_type`
- **THEN** the caller receives an `RpcError` consistent with invalid-schema responses

### Requirement: Registries, plugin hooks, and utilities shall mirror the fetch system

`RPC_MIDDLEWARE_KEY` SHALL resolve to a per-render-context registry with additive `use(middleware)`. `WebComPyPlugin.get_rpc_middlewares()` SHALL aggregate in declaration order onto that registry. `add_rpc_middleware(mw)` SHALL delegate to it. Ordering SHALL match the fetch system: registered order applies with `middlewares[0]` outermost.

#### Scenario: Declaration-order aggregation

- **WHEN** plugins `[first, second]` each declare RPC middlewares
- **THEN** `first`'s middleware sits outermost relative to `second`'s

### Requirement: Streaming RPC shall support interception at stream start

On SSE streaming calls, middleware `next` SHALL resolve once the stream is opened — status/headers committed, items not yet consumed — and interceptors MAY substitute the stream. Per-item decoding of streamed results SHALL continue to apply after interception.

#### Scenario: Stream interception preserves item decoding

- **WHEN** middleware substitutes a synthetic item stream
- **THEN** each consumed item still flows through the standard stream-item decoding path

### Requirement: webcompy_server SHALL provide stackable ServerRpcMiddleware around server RPC operations

`webcompy_server` SHALL export `ServerRpcCall` (`method`, `params`, `kind` in `"unary"|"notify"|"stream"|"subscribe"`, `request_context`, `response_meta`), `NextServerRpcCall`, and `ServerRpcMiddleware` (excluded from browser wheels). Middlewares SHALL run outermost-first (`middlewares[0]`) inside the per-operation `DIScope` across HTTP, SSE, and WebSocket RPC, spanning stream iteration for `"stream"`, running before `partition_key()` for `"subscribe"`, and propagating raised `RpcError`s.

#### Scenario: Auth ServerRpcMiddleware authenticates request and provides user principal to handler and partition_key

- **WHEN** a `ServerRpcMiddleware` inspects `call.request_context.header("Authorization")`, calls `provide(CurrentUserKey, User("u-42"))`, and awaits `next_call(call)`
- **THEN** both a bound `Procedure` handler and a `Subscription` `partition_key` function SHALL resolve `inject(CurrentUserKey) == User("u-42")` in that operation's child `DIScope`
- **AND** when the middleware raises `RpcError(-32001, "Invalid token")` for a missing or invalid header, the procedure or subscription generator SHALL NOT execute and the client SHALL receive JSON-RPC error `-32001`

#### Scenario: Middleware registration order and stream lifetime wrapping

- **WHEN** two server plugins register `[mw_outer, mw_inner]` and an SSE or WebSocket `StreamingProcedure` yields three items
- **THEN** `mw_outer` SHALL enter before `mw_inner`, and `mw_inner`'s and `mw_outer`'s `finally` blocks SHALL execute in reverse order only after the stream completes or is cancelled
