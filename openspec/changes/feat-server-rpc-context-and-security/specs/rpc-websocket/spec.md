## MODIFIED Requirements

### Requirement: The server replay buffer shall be bounded per subscription stream

The server SHALL retain only the newest N events per active stream key `(method, params_key, partition_token)` (default 256, configurable via `replay_size`), signaling overflow exclusively via `resync_required` and never sharing buffers across partitions or `scope="connection"` sockets. `scope="shared"` streams SHALL release per partition after the idle grace period and never reuse finished sources; `scope="connection"` streams SHALL cancel and reap immediately on unsubscribe or disconnect.

#### Scenario: Buffer overflow signals resync

- **WHEN** more than N events are emitted during a subscriber's outage
- **THEN** rejoin SHALL produce `resync_required` rather than a partial silent replay

#### Scenario: Finished streams are not reused

- **WHEN** a subscription stream's source has ended and the stream has been released
- **THEN** a later subscribe to the same method and params SHALL create a fresh stream
- **AND** SHALL NOT attach to the finished stream (which would silently deliver nothing)

#### Scenario: Connection-scoped subscription tears down immediately on unsubscribe or disconnect

- **WHEN** a client subscribes to a `Subscription(..., scope="connection")` contract and subsequently unsubscribes or closes the WebSocket connection
- **THEN** the server SHALL cancel that connection's subscription generator and discard its private replay buffer immediately without waiting for the shared stream idle timeout

## ADDED Requirements

### Requirement: WebSocket RPC dispatch and streaming SHALL execute inside connection and per-operation DI scopes with AsyncExitStack cleanup

`create_rpc_ws_endpoint` SHALL create a connection child `DIScope` of `server_scope` providing handshake `RpcRequestContext(transport="ws", ...)` and a locked `RpcResponseMeta`. Every unary call, batch entry, notification, `StreamCallHub` stream, and `SubscriptionHub` subscribe handshake SHALL execute in its own isolated child `DIScope` providing `contextlib.AsyncExitStack`, awaiting `stack.aclose()` while active before calling `scope.dispose()` on completion, error, cancel, or disconnect.

#### Scenario: WebSocket procedure and stream access handshake cookies and clean up AsyncExitStack on cancel

- **WHEN** a WebSocket connects with `Cookie: session=ws-tok` and invokes both a unary `Procedure` and a `StreamingProcedure` that each read `inject(RpcRequestContext).cookies["session"]` and register an async cleanup callback on `inject(contextlib.AsyncExitStack)`
- **THEN** both handlers SHALL read `"ws-tok"` with `transport == "ws"`
- **AND** when the client sends `_webcompy.stream_cancel` (or disconnects), the streaming task's `AsyncExitStack` callback SHALL await cleanly before the stream's child `DIScope` is disposed

### Requirement: SubscriptionHub SHALL isolate subscription streams by scope and fail-closed partition_key

`SubscriptionHub` SHALL key streams by `(method, params_key, partition_token)`, using a per-socket token for `scope="connection"` and `"__shared__"` when `scope="shared"` and `partition_key` is `None`. On every `_webcompy.subscribe` handshake (across `scope="connection"`, unpartitioned `scope="shared"`, and partitioned `scope="shared"`), the hub SHALL run `ServerRpcMiddleware` (`kind="subscribe"`) inside the subscribe `DIScope`, propagating any raised `RpcError`; when `partition_key` is configured, it SHALL then evaluate `partition_key()` inside that same `DIScope`, rejecting `None`/empty/non-`str` fail-closed with `-32000` and isolating `"part:<key>"` streams and replay buffers.

#### Scenario: Multi-tenant subscribers with identical params are isolated by partition_key

- **WHEN** Tenant A (`Authorization: Bearer tenant-a`) and Tenant B (`Authorization: Bearer tenant-b`) subscribe to the same `Subscription("metrics", MetricsParams, MetricEvent, partition_key=current_tenant)` with identical `MetricsParams(region="ap-northeast-1")`
- **THEN** `SubscriptionHub` SHALL run two separate generator streams keyed to `"part:tenant-a"` and `"part:tenant-b"`
- **AND** events and `last_cursor` rejoin replays for Tenant A SHALL NEVER be delivered to Tenant B

#### Scenario: Two connections in the same partition share a single source stream and replay buffer

- **WHEN** two WebSocket connections both resolve `partition_key()` to `"tenant-a"` for the same `method` and `params`
- **THEN** `SubscriptionHub` SHALL run a single shared source generator for `("metrics", params_key, "part:tenant-a")` and replay missed events within `"tenant-a"`'s bounded buffer on reconnect

#### Scenario: Missing or None partition_key rejects subscription fail-closed

- **WHEN** an unauthenticated WebSocket client subscribes to a partitioned `Subscription` and `partition_key()` returns `None` (or `""`), or raises `RpcError`
- **THEN** `SubscriptionHub` SHALL return a JSON-RPC error response (`-32000` for missing key, or the raised `RpcError` code) for that request id
- **AND** no source generator SHALL be started and no shared stream SHALL be joined
