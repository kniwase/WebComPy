# RPC WebSocket

## Purpose

RPC over WebSocket: `RpcWsClient` runs the typed JSON-RPC machinery from `json-rpc` over the shared, reference-counted, auto-reconnecting connection from `websocket-composable`. On top of plain call/response it adds server→client subscription streams with a Phoenix-style rejoin-and-catch-up protocol: server-assigned cursors, bounded replay buffers with honest `resync_required` overflow signaling, application-level heartbeat liveness detection, and server-driven reconnection via a reserved close notification. The client is browser-runtime-only: SSR/SSG performs no socket work and transfers no RPC-WS state.

## Requirements

### Requirement: RpcWsClient shall perform JSON-RPC calls over a shared WebSocket

The framework SHALL provide an `RpcWsClient` (importable from `webcompy` and `webcompy.rpc`) that runs JSON-RPC 2.0 over the typed realtime WebSocket layer. `RpcWsClient` SHALL be a transport implementing the `RpcTransport` protocol defined in the `rpc-contracts` capability: RPC calls SHALL be issued through `Procedure` contracts (`await add(client, params)`) via `RpcCall`, which delegates to the `RpcWsClient.call` transport method, multiple `Procedure` calls SHALL be issuable in one round-trip via `batch(*calls: RpcCall, return_exceptions=False)` as a single JSON array frame (sent as a UTF-8 text frame when zero binary buffers are extracted, or a `WCPB` v1 binary frame when buffers exist; empty `batch()` is a no-op returning `()` with no I/O), and fire-and-forget notifications SHALL be issuable via `notify(*calls: RpcCall)` as a single array frame of id-less envelopes using the same adaptive text/WCPB framing (empty `notify()` is a no-op returning `None`). Calls (and batch entries) SHALL send standard request envelopes as text frames when zero binary buffers exist and `WCPB` v1 binary frames when binary buffers exist, correlating responses by `id` via an in-flight map; notifications via `notify` SHALL be id-less envelopes sent as a single array frame with no `Future`s and no response; error responses SHALL raise the existing `RpcError` with `code`, `message`, and `data`. The underlying socket SHALL be the shared, reference-counted, auto-reconnecting connection from `websocket-composable`. Calls that are in flight when the connection drops SHALL fail with `RpcError` (they are NOT silently retried); subscriptions SHALL heal via the rejoin protocol instead.

#### Scenario: Call round trip
- **WHEN** `await add(client, AddParams(2, 3))` is issued through an `add = Procedure("add", AddParams, int)` contract over an open connection
- **THEN** the server SHALL receive a standard JSON-RPC request frame
- **AND** the caller SHALL receive `5` as an `int` (typed via `from_json` with `meta`)

#### Scenario: In-flight call fails on disconnect
- **WHEN** a contract call is awaiting its response and the connection drops abnormally
- **THEN** the pending call SHALL raise `RpcError`
- **AND** subsequent calls after reconnection SHALL work normally
#### Scenario: Unknown method maps to RpcError

- **WHEN** a contract targets an unbound method name
- **THEN** the client SHALL raise `RpcError` with code `-32601`

#### Scenario: Batch over WebSocket

- **WHEN** `c1 = add(client, AddParams(1, 0))` and `c2 = add(client, AddParams(2, 0))` and `await batch(c1, c2)` is issued over an open `RpcWsClient`
- **THEN** a single array frame SHALL be sent (text frame when zero binary buffers exist, `WCPB` v1 binary frame when binary buffers exist) and the result SHALL be `tuple[int, int]` in input order via `RpcCall` batch

#### Scenario: Empty batch over WebSocket is a no-op

- **WHEN** `await batch()` with no calls is evaluated over an `RpcWsClient`
- **THEN** no frame SHALL be sent and `()` SHALL be returned

#### Scenario: Notify over WebSocket

- **WHEN** `c1 = add(client, AddParams(1, 0))` and `c2 = add(client, AddParams(2, 0))` and `await notify(c1, c2)` is issued over an open `RpcWsClient`
- **THEN** a single array frame of id-less envelopes SHALL be sent (text frame when zero binary buffers exist, `WCPB` v1 binary frame when binary buffers exist) and `None` SHALL be returned with no response expected

#### Scenario: Empty notify over WebSocket is a no-op

- **WHEN** `await notify()` with no calls is evaluated over an `RpcWsClient`
- **THEN** no frame SHALL be sent and `None` SHALL be returned

### Requirement: Subscriptions shall deliver server events with cursors as an async iterator

Server procedures bound to `Subscription` contracts SHALL produce event streams; each event SHALL be delivered to subscribers as a server→client notification frame carrying `subscription_id`, a server-assigned monotonically increasing `cursor`, and `data`. Client-side subscriptions SHALL be established through `Subscription` contracts (`sub = ticker(client, params)`), which delegate to the `RpcWsClient.subscribe` transport method and SHALL return an `AsyncIterator[E]` typed via the contract's declared event type (the `typed-realtime` codec) plus the subscription-state surface. Events SHALL be delivered in cursor order per subscription.

#### Scenario: Subscribe and iterate events
- **WHEN** `sub = ticker(client, TickerParams("a"))` for a `ticker = Subscription("ticker", TickerParams, Tick)` contract and the server emits two events
- **THEN** `async for ev in sub:` SHALL yield both `Tick` instances in cursor order

#### Scenario: Unsubscribe stops delivery
- **WHEN** the subscriber detaches (explicit close or component destroy)
- **THEN** the server SHALL be notified to end the stream
- **AND** the iterator SHALL finish
- **AND** a late server response for the subscription SHALL NOT re-activate or re-subscribe it

### Requirement: Reconnection shall rejoin subscriptions with the last received cursor

After a reconnect, the client SHALL automatically re-subscribe every live subscription, including the last received `cursor` for each. A live subscription that has received no event yet SHALL rejoin with `last_cursor: 0`. The server SHALL replay buffered events with `cursor > last_cursor` before resuming live delivery, so no event within the replay buffer is lost and no event is delivered twice. When the client's last cursor is older than the buffer's replayable range (older than the oldest buffered cursor minus one, i.e. at least one missed event has been evicted), the server SHALL respond with a `resync_required` signal and end the stream; the client SHALL surface this on the subscription state (and SHALL NOT fabricate missed events).

#### Scenario: Catch-up after short outage
- **WHEN** a subscription has received events up to cursor `41`, the connection drops, the server emits cursors `42`–`44` during the outage, and the client reconnects
- **THEN** the client SHALL rejoin with `last_cursor=41`
- **AND** the server SHALL replay `42`–`44` before live events resume

#### Scenario: Rejoin with no received events replays the whole buffer
- **WHEN** a subscription was confirmed but received no event before the connection dropped, and the client reconnects
- **THEN** the client SHALL rejoin with `last_cursor=0`
- **AND** the server SHALL replay the whole buffer when it still covers cursor `0` (no event silently skipped)
- **AND** when the buffer no longer covers cursor `0` (events were evicted), the server SHALL answer `resync_required` instead

#### Scenario: Long overflow requires resync
- **WHEN** the client's last cursor is older than the replay buffer floor at rejoin
- **THEN** the server SHALL answer `resync_required`
- **AND** the client's subscription state SHALL reflect that a full refetch is required

#### Scenario: Resync ends the subscription permanently
- **WHEN** the server answers `resync_required` for a rejoin
- **THEN** the client SHALL end the subscription with its state set to `RESYNC_REQUIRED`
- **AND** the client SHALL NOT re-subscribe that subscription on subsequent reconnects

### Requirement: Subscriptions shall end when the connection terminates permanently

When the underlying connection terminates permanently (reconnection disabled, `reconnect_max_attempts` exhausted, or a clean close), the client SHALL end every live and pending subscription: their state SHALL transition to `CLOSED`, their iterators SHALL finish, and they SHALL NOT be re-subscribed on any later connection.

#### Scenario: Permanent termination finishes all subscriptions
- **WHEN** the connection is closed permanently while a subscription is `ACTIVE` or `PENDING`
- **THEN** the subscription state SHALL become `CLOSED`
- **AND** the subscription iterator SHALL finish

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

### Requirement: Application-level heartbeat shall detect dead connections

When enabled (default: `heartbeat_interval=30.0`, `heartbeat_timeout=10.0`), the client SHALL send a heartbeat notification every interval and SHALL expect any server frame within the timeout; on timeout it SHALL force an abnormal close of the underlying socket so the reconnect loop engages. Passing `heartbeat_interval=None` SHALL disable the heartbeat. The heartbeat SHALL use reserved JSON-RPC notification method names that cannot collide with registered procedures.

#### Scenario: Dead connection is detected and reconnected
- **WHEN** no frame arrives within `heartbeat_timeout` after a heartbeat
- **THEN** the client SHALL force-close the socket abnormally
- **AND** `.state` SHALL transition through `RECONNECTING` back to `OPEN` on recovery

### Requirement: The WS endpoint shall support server-initiated reconnection via a reserved close notification

The WS endpoint SHALL handle a `_webcompy.close` notification by closing the socket abnormally (code `1011`), so the client reconnect loop engages. Reserved `_webcompy.*` method names SHALL NOT be registrable as user procedures.

#### Scenario: Server-driven reconnection
- **WHEN** the client sends a `_webcompy.close` notification on an open connection
- **THEN** the server SHALL close the socket with code `1011`
- **AND** the client SHALL transition through `RECONNECTING` back to `OPEN` on recovery

### Requirement: RpcWsClient shall be browser-runtime-only with SSR no-op

During SSR/SSG, constructing or using `RpcWsClient` SHALL emit a warning and perform no socket work; SSR-time RPC SHALL continue to use the existing HTTP client and transfer cache. No subscription state, cursors, or in-flight calls SHALL be collected into the hydration transfer payload.

#### Scenario: SSG performs no WS work
- **WHEN** a page that constructs `RpcWsClient` is statically generated
- **THEN** no WebSocket SHALL be opened
- **AND** the hydration payload SHALL contain no RPC-WS state

### Requirement: The WebSocket transport shall stream flagged calls per stream_id

A single request frame with `"stream": true` targeting a streaming procedure SHALL be answered with `{"jsonrpc": "2.0", "result": {"stream_id": <str>}, "id": <id>}`. Each element SHALL be delivered as an existing `_webcompy.event` notification frame whose `params` SHALL contain `stream_id` (instead of `subscription_id`), the encoded `data`, and transfer `meta` — with NO cursor. Generator exhaustion SHALL emit a `_webcompy.stream_done` notification with `stream_id`; a mid-stream generator exception SHALL emit a `_webcompy.stream_error` notification whose params SHALL contain `stream_id`, `code`, `message`, and optional `data`. The client SHALL send a `_webcompy.stream_cancel` notification with `stream_id` to cancel an active stream. The stream-member mismatch and batch/notification rules from the `json-rpc` capability SHALL apply identically on the WebSocket transport.

#### Scenario: Flagged call acks with a stream id
- **WHEN** a client sends a flagged streaming call with `id: 7`
- **THEN** the endpoint SHALL answer `{"jsonrpc": "2.0", "result": {"stream_id": <str>}, "id": 7}`

#### Scenario: Items flow as event frames without cursors
- **WHEN** a streaming procedure yields two elements
- **THEN** the endpoint SHALL send two `_webcompy.event` frames carrying the `stream_id`, their encoded `data` and `meta`, and no `cursor` field

#### Scenario: Exhaustion emits stream_done
- **WHEN** the generator finishes normally
- **THEN** the endpoint SHALL send `_webcompy.stream_done` with the `stream_id`

#### Scenario: Mid-stream exception emits stream_error
- **WHEN** the generator raises mid-stream
- **THEN** the endpoint SHALL send `_webcompy.stream_error` with the `stream_id`, `code`, `message`, and `data`
- **AND** no `stream_done` SHALL follow

#### Scenario: Stream cancel stops the generator
- **WHEN** the client sends `_webcompy.stream_cancel` for an active stream
- **THEN** the server SHALL stop that stream's generator

### Requirement: Stream calls shall be per-call with fail-fast on disconnect

Each streaming call SHALL create its own generator instance and stream task (no sharing between callers, no replay buffer, no idle grace period, no rejoin). When the socket closes or terminates, the endpoint SHALL cancel all of that connection's active stream tasks, and the client SHALL fail each affected stream by raising `RpcError` from iteration (never silently retried or resubscribed), matching `call()` in-flight behavior.

#### Scenario: Streams are not shared across callers
- **WHEN** two clients call the same streaming procedure with identical params
- **THEN** two independent generator instances SHALL run

#### Scenario: Socket close cancels server-side streams
- **WHEN** a socket with active streams closes
- **THEN** the server SHALL cancel all stream tasks belonging to that connection

#### Scenario: Disconnect fails the client stream
- **WHEN** the underlying socket drops while a stream is active
- **THEN** the client's next `__anext__` SHALL raise `RpcError`
- **AND** the stream SHALL NOT be resubscribed

### Requirement: RpcWsClient shall provide a typed stream call

Streaming RPC calls over the WebSocket SHALL be issued through `StreamingProcedure` contracts (`it = produce(client, ProduceParams(2))`), which delegate to the `RpcWsClient.stream` transport method. `RpcWsClient.stream` SHALL return an `RpcStream` per the `rpc-streaming` capability. It SHALL dispatch `_webcompy.event` frames by `stream_id` (separately from `subscription_id` subscription dispatch), map `stream_done` to exhaustion and `stream_error` to `RpcError`, and send `_webcompy.stream_cancel` on close. Calling a streaming contract when the client is closed, unavailable outside the browser, or the socket is not `OPEN` SHALL raise `RpcError` immediately (fail-fast, like contract calls). Frame encoding and params handling SHALL reuse the existing call machinery.

#### Scenario: stream over an open socket returns an RpcStream
- **WHEN** `it = produce(client, ProduceParams(2))` is evaluated with an open connection
- **THEN** an `RpcStream` SHALL be returned whose iteration yields the decoded items

#### Scenario: stream while closed fails fast
- **WHEN** a streaming contract is invoked while the client is closed or the socket is not open
- **THEN** `RpcError` SHALL be raised immediately

#### Scenario: close sends stream_cancel
- **WHEN** `.close()` is called on an active WebSocket `RpcStream`
- **THEN** the client SHALL send `_webcompy.stream_cancel` for that stream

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

### Requirement: WebSocket RPC SHALL adaptively send WCPB binary frames for binary payloads with bounded stream backpressure

`RpcWsClient` and `create_rpc_ws_endpoint` (`StreamCallHub`, `SubscriptionHub`) SHALL send UTF-8 JSON text frames when outbound payloads extract zero binary buffers and `WCPB` v1 binary WebSocket frames when one or more binary buffers exist across unary, batch, notify, stream, and subscription frames. Malformed inbound WCPB frames SHALL answer `-32700`, and `StreamCallHub` SHALL bound in-flight outbound stream frames without blocking control frames.

#### Scenario: Adaptive text and WCPB binary framing across WebSocket unary, batch, stream, and subscription operations

- **WHEN** `RpcWsClient` issues a scalar `Procedure` call followed by a binary `Procedure` call, a mixed `batch(...)`, or a `StreamingProcedure` yielding `bytes`-bearing items
- **THEN** zero-binary frames SHALL be transmitted as text WebSocket frames while binary-bearing requests, responses, and `_webcompy.event` frames SHALL be transmitted as WCPB v1 binary WebSocket frames and decoded without Base64

#### Scenario: Fast binary WebSocket stream applies backpressure and cancels cleanly without starving ping or stream_cancel

- **WHEN** a WebSocket `StreamingProcedure` yields large binary chunks faster than the socket drains and the client sends `_webcompy.ping` or `_webcompy.stream_cancel`
- **THEN** server-side stream item buffering SHALL remain bounded by the pending-frame limit while `_webcompy.pong` and `_webcompy.stream_cancel` still process and close the generator promptly
