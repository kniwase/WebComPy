## ADDED Requirements

### Requirement: webcompy_server SHALL provide stackable ServerRpcMiddleware around server RPC operations

`webcompy_server` SHALL export `ServerRpcCall` (`method`, `params`, `kind` in `"unary"|"notify"|"stream"|"subscribe"`, `request_context`, `response_meta`), `NextServerRpcCall`, and `ServerRpcMiddleware` (excluded from browser wheels). Middlewares SHALL run outermost-first (`middlewares[0]`) inside the per-operation `DIScope` across HTTP, SSE, and WebSocket RPC, spanning stream iteration for `"stream"`, running before `partition_key()` for `"subscribe"`, and propagating raised `RpcError`s.

#### Scenario: Auth ServerRpcMiddleware authenticates request and provides user principal to handler and partition_key

- **WHEN** a `ServerRpcMiddleware` inspects `call.request_context.header("Authorization")`, calls `provide(CurrentUserKey, User("u-42"))`, and awaits `next_call(call)`
- **THEN** both a bound `Procedure` handler and a `Subscription` `partition_key` function SHALL resolve `inject(CurrentUserKey) == User("u-42")` in that operation's child `DIScope`
- **AND** when the middleware raises `RpcError(-32001, "Invalid token")` for a missing or invalid header, the procedure or subscription generator SHALL NOT execute and the client SHALL receive JSON-RPC error `-32001`

#### Scenario: Middleware registration order and stream lifetime wrapping

- **WHEN** two server plugins register `[mw_outer, mw_inner]` and an SSE or WebSocket `StreamingProcedure` yields three items
- **THEN** `mw_outer` SHALL enter before `mw_inner`, and `mw_inner`'s and `mw_outer`'s `finally` blocks SHALL execute in reverse order only after the stream completes or is cancelled
