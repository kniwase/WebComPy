## MODIFIED Requirements

### Requirement: Procedure registration by annotated signature

Procedures (`Procedure`), streaming procedures (`StreamingProcedure`), and subscriptions (`Subscription`) SHALL be bound via `ProcedureRegistry.bind(contract, impl)` (or `@app.rpc.bind(contract)`), rejecting untyped parameters, `**kwargs`, contract mismatches, collisions, and `_webcompy.*` names. Raising `RpcError(code, message, data)` SHALL return those structured error fields; any other unhandled exception SHALL map to `-32603` (`"Internal error"`), logged server-side only.

#### Scenario: Contract binding registers a procedure

- **WHEN** a fully annotated async function is bound to a matching `Procedure` contract
- **THEN** it SHALL be callable via its registered name through the dispatcher

#### Scenario: Decorator registration

- **WHEN** a fully annotated function is decorated with `@app.rpc.bind(contract)` for a matching contract
- **THEN** it SHALL be registered exactly as with the two-argument `bind(contract, impl)` form

#### Scenario: Untyped procedure rejected

- **WHEN** a function with unannotated parameters is bound to a contract
- **THEN** binding SHALL raise an error identifying the offending parameters

#### Scenario: Contract mismatch rejected

- **WHEN** a function whose annotations disagree with the contract's declared types is bound
- **THEN** binding SHALL raise an error naming the mismatch

#### Scenario: Reserved name rejected

- **WHEN** a contract or binding targets a `_webcompy.*` method name
- **THEN** an error SHALL be raised

#### Scenario: Explicit RpcError raised by procedure preserves structured error fields

- **WHEN** a bound `Procedure` raises `RpcError(-32001, "Unauthorized", {"realm": "api"})`
- **THEN** the dispatcher SHALL respond with `{"jsonrpc": "2.0", "error": {"code": -32001, "message": "Unauthorized", "data": {"realm": "api"}}, "id": <id>}`
- **WHEN** a bound `Procedure` raises an unexpected `RuntimeError("db password leaked")`
- **THEN** the dispatcher SHALL respond with `{"jsonrpc": "2.0", "error": {"code": -32603, "message": "Internal error"}, "id": <id>}` without exposing internal exception details on the wire

### Requirement: Subscription procedures shall be registrable with a bounded replay buffer

Subscriptions SHALL register via `ProcedureRegistry.bind` with a `Subscription` contract. Per stream key (method, params, and partition/connection token per `rpc-websocket`), the dispatcher SHALL assign monotonic `cursor`s, forward notification frames, keep a bounded replay buffer (`replay_size`, default 256), replay cursors greater than `last_cursor` on rejoin, and answer `resync_required` when `last_cursor` is older than the oldest buffered cursor minus one.

#### Scenario: Rejoin within the buffer replays missed events

- **WHEN** a subscriber rejoins with `last_cursor=10` and the buffer holds cursors `8`–`30`
- **THEN** the server SHALL deliver cursors `11`–`30` before resuming live events

#### Scenario: Rejoin beyond the buffer requires resync

- **WHEN** a subscriber rejoins with a cursor older than the buffer's replayable range (at least one missed event has been evicted)
- **THEN** the server SHALL answer `resync_required` and SHALL NOT fabricate or silently skip events

## ADDED Requirements

### Requirement: Server RPC handlers SHALL resolve transport-normalized RpcRequestContext and RpcResponseMeta via DI

`webcompy.rpc` SHALL export `RpcRequestContext`, `RpcResponseMeta`, and `RpcResponseMetaError` with zero Starlette dependency. `RpcRequestContext` SHALL expose immutable `transport` (`"http"`, `"ws"`, `"sse"`, `"in_process"`), `path`, lowercase `headers` (`header()`), `cookies`, `query_params`, `client`, and `asgi_state`. `RpcResponseMeta` SHALL mutate HTTP headers/cookies, reject `Content-Type`/`Content-Length`, and raise `RpcResponseMetaError` on `"ws"` or `"sse"`.

#### Scenario: Inspecting request headers, cookies, query params, and ASGI state inside an HTTP procedure

- **WHEN** an HTTP client POSTs to `/_webcompy-rpc?tenant=acme&tag=a&tag=b` with `Authorization: Bearer tok`, `Cookie: sid=xyz`, and upstream ASGI `scope["state"]["user_id"] = "u-1"`
- **THEN** a single-`params` bound procedure calling `ctx = inject(RpcRequestContext)` SHALL observe `ctx.transport == "http"`, `ctx.header("Authorization") == "Bearer tok"`, `ctx.headers["authorization"] == "Bearer tok"`, `ctx.cookies["sid"] == "xyz"`, `ctx.query_params["tag"] == ("a", "b")`, and `ctx.asgi_state["user_id"] == "u-1"`
- **AND** attempting in-place mutation such as `ctx.headers["x"] = "y"` SHALL raise `TypeError`

#### Scenario: Emitting custom headers and Set-Cookie headers from an HTTP procedure

- **WHEN** a bound HTTP `Procedure` calls `meta = inject(RpcResponseMeta)`, `meta.set_header("Cache-Control", "private, no-store")`, and `meta.set_cookie("sid", "rotated", httponly=True, secure=True, samesite="strict")` (or `meta.append_header` / `meta.delete_cookie`)
- **THEN** the HTTP JSON-RPC response SHALL include `Cache-Control: private, no-store` and the formatted `Set-Cookie` header alongside `Content-Type: application/json`
- **WHEN** a procedure calls `meta.set_header("content-type", "text/plain")` or `meta.set_header("Content-Length", "0")`
- **THEN** `ValueError` SHALL be raised so JSON-RPC framing headers cannot be corrupted

#### Scenario: Response header and cookie mutation fails fast on SSE and WebSocket transports

- **WHEN** a bound `StreamingProcedure` over HTTP SSE (`transport == "sse"`) or any procedure over WebSocket (`transport == "ws"`) calls `inject(RpcResponseMeta).set_cookie("sid", "x")` or `set_header("X-Test", "1")`
- **THEN** `RpcResponseMetaError` SHALL be raised immediately rather than silently discarding the header or cookie

### Requirement: HTTP unary, batch, and SSE RPC dispatch SHALL execute inside per-request DI scopes with AsyncExitStack cleanup

`_DispatcherASGIApp` SHALL run HTTP unary calls in a child `DIScope` of `server_scope` with `RpcRequestContext("http")`, `RpcResponseMeta`, and `contextlib.AsyncExitStack`. Batches SHALL share request `RpcRequestContext`/`RpcResponseMeta` with per-entry child `DIScope` + `AsyncExitStack`. SSE streams SHALL keep a child `DIScope` (`"sse"`) + `AsyncExitStack` open across yields, awaiting `stack.aclose()` before `scope.dispose()` on end, error, or disconnect.

#### Scenario: Batch entries isolate per-entry DI providers and AsyncExitStack callbacks while sharing HTTP response meta

- **WHEN** an HTTP batch contains two procedure calls where entry 1 registers an `AsyncExitStack` callback, calls `provide(EntryLocalKey, "e1")`, and sets header `X-Batch-1: ok`, and entry 2 inspects `inject(EntryLocalKey, default=None)` and sets a cookie via `RpcResponseMeta`
- **THEN** entry 2 SHALL observe `inject(EntryLocalKey, default=None) is None`
- **AND** entry 1's `AsyncExitStack` callback SHALL complete cleanly upon entry 1 completion
- **AND** the combined HTTP batch response SHALL carry both `X-Batch-1: ok` and entry 2's `Set-Cookie` header

#### Scenario: SSE streaming call keeps AsyncExitStack open across yields and cleans up on client disconnect

- **WHEN** a bound `StreamingProcedure` enters an async database session on `inject(contextlib.AsyncExitStack)` before its first `yield` and the HTTP SSE client disconnects mid-stream
- **THEN** the generator SHALL be closed and `await stack.aclose()` SHALL execute while the stream `DIScope` is still active before `stream_scope.dispose()` runs
