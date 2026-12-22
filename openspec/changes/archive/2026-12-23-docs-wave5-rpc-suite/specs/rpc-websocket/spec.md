# Spec Delta

## ADDED Requirements

### Requirement: RpcWsClient shall perform JSON-RPC calls over a shared WebSocket [REQ-RPCWS-001]

- **Boundary**: `api`

`RpcWsClient` SHALL run `Procedure` calls over the shared auto-reconnecting WebSocket. `batch` SHALL send one array frame; `notify` SHALL send one id-less array frame; empty `batch()` SHALL return `()` and empty `notify()` SHALL return `None`, each with no frame. In-flight calls SHALL raise `RpcError` on disconnect.

#### Scenario: [API] Call round trip

- **WHEN** `await add(client, AddParams(2, 3))` is issued over an open connection
- **THEN** the server SHALL receive one standard JSON-RPC request frame
- **AND** the caller SHALL receive `5` as an `int`

#### Scenario: [API] In-flight call fails on disconnect

- **WHEN** a contract call awaits its response and the connection drops abnormally
- **THEN** the pending call SHALL raise `RpcError`
- **AND** a call issued after reconnection SHALL return its result

#### Scenario: [API] Unknown method maps to RpcError

- **WHEN** a contract targets an unbound method name
- **THEN** the client SHALL raise `RpcError` with code `-32601`

#### Scenario: [API] Batch over WebSocket

- **WHEN** two calls are issued via `await batch(c1, c2)` over an open `RpcWsClient`
- **THEN** one array frame SHALL be sent
- **AND** the result SHALL be a tuple in input order

#### Scenario: [API] Empty batch over WebSocket is a no-op

- **WHEN** `await batch()` is evaluated with no calls
- **THEN** no frame SHALL be sent and `()` SHALL be returned

#### Scenario: [API] Notify over WebSocket

- **WHEN** two calls are issued via `await notify(c1, c2)` over an open `RpcWsClient`
- **THEN** one array frame of id-less envelopes SHALL be sent
- **AND** `None` SHALL be returned with no response expected

#### Scenario: [API] Empty notify over WebSocket is a no-op

- **WHEN** `await notify()` is evaluated with no calls
- **THEN** no frame SHALL be sent and `None` SHALL be returned

### Requirement: Subscriptions shall deliver server events with cursors as an async iterator [REQ-RPCWS-002]

- **Boundary**: `api`

Server events SHALL be delivered as `_webcompy.event` notifications carrying `subscription_id`, a monotonically increasing per-subscription `cursor`, and `data`. Client subscriptions SHALL return a typed async iterator yielding events in cursor order. Detaching SHALL notify the server and finish the iterator.

#### Scenario: [API] Subscribe and iterate events

- **WHEN** a `Subscription` contract subscribes and the server emits two events
- **THEN** `async for` iteration SHALL yield both typed events in cursor order

#### Scenario: [API] Unsubscribe stops delivery

- **WHEN** the subscriber detaches by explicit close or component destroy
- **THEN** the server SHALL be notified to end the stream
- **AND** the iterator SHALL finish
- **AND** a late server response SHALL NOT re-activate the subscription

### Requirement: Reconnection shall rejoin subscriptions with the last received cursor [REQ-RPCWS-003]

- **Boundary**: `api`

After reconnect, every live subscription SHALL re-subscribe with its last received `cursor`, or `last_cursor: 0` when none was received. The server SHALL replay buffered events with `cursor > last_cursor` before live events resume. When `last_cursor` predates the buffered range, the server SHALL answer `resync_required`.

#### Scenario: [API] Catch-up after short outage

- **WHEN** a subscription received events up to cursor `41`, the server emitted `42`–`44` during the outage, and the client reconnects
- **THEN** the client SHALL rejoin with `last_cursor=41`
- **AND** the server SHALL replay cursors `42`, `43`, and `44` before live events

#### Scenario: [API] Rejoin with no events replays whole buffer

- **WHEN** a confirmed subscription received no event before the drop and the client reconnects
- **THEN** the client SHALL rejoin with `last_cursor=0`
- **AND** the server SHALL replay the whole buffer when it still covers cursor `0`
- **AND** the server SHALL answer `resync_required` when cursor `0` was evicted

#### Scenario: [API] Long overflow requires resync

- **WHEN** the client's last cursor is older than the replay buffer floor at rejoin
- **THEN** the server SHALL answer `resync_required`
- **AND** subscription state SHALL indicate a full refetch is required

#### Scenario: [API] Resync ends the subscription permanently

- **WHEN** the server answers `resync_required` for a rejoin
- **THEN** the subscription state SHALL become `RESYNC_REQUIRED`
- **AND** the client SHALL NOT re-subscribe it on later reconnects

### Requirement: Subscriptions shall end when the connection terminates permanently [REQ-RPCWS-004]

- **Boundary**: `api`

When the connection terminates permanently — reconnect disabled, reconnect attempts exhausted, or clean close — every live and pending subscription SHALL transition to `CLOSED`, its iterator SHALL finish, and it SHALL NOT be re-subscribed on any later connection.

#### Scenario: [API] Permanent termination finishes all subscriptions

- **WHEN** the connection closes permanently while a subscription is `ACTIVE` or `PENDING`
- **THEN** the subscription state SHALL become `CLOSED`
- **AND** the subscription iterator SHALL finish

### Requirement: The server replay buffer shall be bounded per subscription stream [REQ-RPCWS-005]

- **Boundary**: `contract`

The server SHALL retain only the newest `replay_size` events (default 256) per `(method, params_key, partition_token)` stream, signaling overflow only via `resync_required`. `scope="shared"` streams SHALL release per partition after the idle grace period and SHALL NOT reuse finished sources; `scope="connection"` streams SHALL cancel at once on unsubscribe or disconnect.

#### Scenario: [Contract] Buffer overflow signals resync

- **WHEN** more than `replay_size` events are emitted during a subscriber's outage
- **THEN** rejoin SHALL produce `resync_required`, not a partial replay

#### Scenario: [Contract] Finished streams are not reused

- **WHEN** a stream source has ended and the stream was released, and a later subscribe uses the same method and params
- **THEN** a fresh stream SHALL be created
- **AND** the finished stream SHALL NOT be attached

#### Scenario: [Contract] Connection-scoped teardown on unsubscribe or disconnect

- **WHEN** a `scope="connection"` subscription is unsubscribed or its socket disconnects
- **THEN** the server SHALL cancel its generator and discard its replay buffer at once, without the shared idle grace period

### Requirement: Application-level heartbeat shall detect dead connections [REQ-RPCWS-006]

- **Boundary**: `api`

With heartbeat enabled (default interval `30.0`, timeout `10.0`), the client SHALL send `_webcompy.ping` each interval and SHALL expect any server frame after it; on timeout it SHALL force-close the socket. `heartbeat_interval=None` SHALL disable heartbeat. Reserved `_webcompy.*` names SHALL NOT be registrable procedures.

#### Scenario: [API] Dead connection is detected and reconnected

- **WHEN** no frame arrives before the heartbeat timeout expires for a sent ping
- **THEN** the client SHALL force-close the socket abnormally
- **AND** client state SHALL transition through `RECONNECTING` back to `OPEN` on recovery

### Requirement: The WS endpoint shall support server-initiated reconnection via a reserved close notification [REQ-RPCWS-007]

- **Boundary**: `contract`

On receiving a `_webcompy.close` notification, the endpoint SHALL close the socket with code `1011`, engaging client reconnection. Reserved `_webcompy.*` method names SHALL NOT be registrable as user procedures.

#### Scenario: [Contract] Server-driven reconnection

- **WHEN** a `_webcompy.close` notification arrives on an open connection
- **THEN** the server SHALL close the socket with code `1011`
- **AND** the client SHALL transition through `RECONNECTING` back to `OPEN` on recovery

### Requirement: RpcWsClient shall be browser-runtime-only with SSR no-op [REQ-RPCWS-008]

- **Boundary**: `api`

Outside a live client, constructing or using `RpcWsClient` SHALL emit a warning and perform no socket work. Calls SHALL raise `RpcError`; stream and subscribe SHALL return already-closed iterators. No subscription state, cursors, or in-flight calls SHALL enter the hydration transfer payload.

#### Scenario: [API] SSG performs no WS work

- **WHEN** a page constructing `RpcWsClient` is statically generated
- **THEN** no WebSocket SHALL be opened
- **AND** the hydration payload SHALL contain no RPC-WS state

### Requirement: The WebSocket transport shall stream flagged calls per stream_id [REQ-RPCWS-009]

- **Boundary**: `contract`

A `"stream": true` request SHALL be answered with a result holding `stream_id`. Each item SHALL arrive as an `_webcompy.event` frame with `stream_id`, encoded `data`, and `meta`, without `cursor`. Exhaustion SHALL emit `_webcompy.stream_done`; a mid-stream error SHALL emit `_webcompy.stream_error`; `_webcompy.stream_cancel` SHALL stop that stream.

#### Scenario: [Contract] Flagged call acks with a stream id

- **WHEN** a client sends a flagged streaming call with `id: 7`
- **THEN** the endpoint SHALL answer `{"jsonrpc": "2.0", "result": {"stream_id": <str>}, "id": 7}`

#### Scenario: [Contract] Items flow as event frames without cursors

- **WHEN** a streaming procedure yields two elements
- **THEN** the endpoint SHALL send two `_webcompy.event` frames with `stream_id`, encoded `data` and `meta`, and no `cursor` field

#### Scenario: [Contract] Exhaustion emits stream_done

- **WHEN** the generator exhausts without raising
- **THEN** the endpoint SHALL send `_webcompy.stream_done` with the `stream_id`

#### Scenario: [Contract] Mid-stream exception emits stream_error

- **WHEN** the generator raises mid-stream
- **THEN** the endpoint SHALL send `_webcompy.stream_error` with `stream_id`, `code`, `message`, and `data`
- **AND** no `_webcompy.stream_done` SHALL follow

#### Scenario: [Contract] Stream cancel stops the generator

- **WHEN** the client sends `_webcompy.stream_cancel` for an active stream
- **THEN** the server SHALL stop that stream's generator

### Requirement: Stream calls shall be per-call with fail-fast on disconnect [REQ-RPCWS-010]

- **Boundary**: `contract`

Each streaming call SHALL own one generator instance and stream task, with no sharing between callers, no replay buffer, no idle grace period, and no rejoin. Socket close SHALL cancel that connection's active stream tasks. Client iteration SHALL raise `RpcError` after disconnect and SHALL NOT resubscribe.

#### Scenario: [Contract] Streams are not shared across callers

- **WHEN** two clients call the same streaming procedure with identical params
- **THEN** two independent generator instances SHALL run

#### Scenario: [Contract] Socket close cancels server-side streams

- **WHEN** a socket with active streams closes
- **THEN** the server SHALL cancel all stream tasks belonging to that connection

#### Scenario: [Contract] Disconnect fails the client stream

- **WHEN** the underlying socket drops while a stream is active
- **THEN** the client's next iteration step SHALL raise `RpcError`
- **AND** the stream SHALL NOT be resubscribed

### Requirement: RpcWsClient shall provide a typed stream call [REQ-RPCWS-011]

- **Boundary**: `api`

`StreamingProcedure` contracts SHALL delegate to `RpcWsClient.stream`, returning an `RpcStream`. `_webcompy.event` SHALL dispatch by `stream_id`; `stream_done` SHALL end iteration; `stream_error` SHALL raise `RpcError`; close SHALL send `_webcompy.stream_cancel`. A closed client or non-`OPEN` socket SHALL raise `RpcError` at once.

#### Scenario: [API] Stream over an open socket returns an RpcStream

- **WHEN** a streaming contract is invoked with an open connection
- **THEN** an `RpcStream` SHALL be returned whose iteration yields the decoded items

#### Scenario: [API] Stream while closed raises immediately

- **WHEN** a streaming contract is invoked while the client is closed or the socket is not `OPEN`
- **THEN** `RpcError` SHALL be raised immediately

#### Scenario: [API] Close sends stream_cancel

- **WHEN** `close()` is called on an active WebSocket `RpcStream`
- **THEN** the client SHALL send `_webcompy.stream_cancel` for that stream

### Requirement: WebSocket RPC dispatch and streaming SHALL execute inside connection and per-operation DI scopes with AsyncExitStack cleanup [REQ-RPCWS-012]

- **Boundary**: `contract`

The WS endpoint SHALL create a connection child scope providing handshake request context (`transport="ws"`) and response metadata. Each unary call, batch entry, notification, stream, and subscription handshake SHALL run in its own child scope providing an `AsyncExitStack`, whose close SHALL await before scope disposal on success, error, cancel, or disconnect.

#### Scenario: [Contract] Handshake cookies read and AsyncExitStack cleanup on cancel

- **WHEN** a WebSocket connects with `Cookie: session=ws-tok` and unary and streaming handlers read the handshake cookie and register an `AsyncExitStack` callback
- **THEN** both handlers SHALL read `"ws-tok"` with transport `"ws"`
- **AND** on stream cancel or disconnect, the callback SHALL complete before the child scope is disposed

### Requirement: SubscriptionHub SHALL isolate subscription streams by scope and fail-closed partition_key [REQ-RPCWS-013]

- **Boundary**: `contract`

`SubscriptionHub` SHALL key streams by `(method, params_key, partition_token)`: a per-socket token for `scope="connection"`, `"__shared__"` for unpartitioned shared streams, and `"part:<key>"` for partitioned shared streams. Each subscribe handshake SHALL run subscribe middleware, then evaluate `partition_key()` in the same scope; a missing, empty, or non-`str` key SHALL reject with `-32000`.

#### Scenario: [Contract] Multi-tenant subscribers isolated by partition_key

- **WHEN** Tenant A and Tenant B subscribe to the same partitioned `Subscription` with identical params
- **THEN** two generator streams SHALL run, keyed `"part:tenant-a"` and `"part:tenant-b"`
- **AND** events and `last_cursor` replays for Tenant A SHALL NOT be delivered to Tenant B

#### Scenario: [Contract] Same partition shares one source stream

- **WHEN** two connections resolve `partition_key()` to `"tenant-a"` for the same method and params
- **THEN** one shared source generator SHALL run for that partition key
- **AND** missed events SHALL replay from that partition's bounded buffer on reconnect

#### Scenario: [Contract] Missing partition_key rejects fail-closed

- **WHEN** `partition_key()` returns `None` or `""`, or raises `RpcError`, for a partitioned subscribe
- **THEN** the hub SHALL return a JSON-RPC error (`-32000` for a missing key, else the raised code) for that request id
- **AND** no source generator SHALL start and no shared stream SHALL be joined

### Requirement: WebSocket RPC SHALL adaptively send WCPB binary frames for binary payloads with bounded stream backpressure [REQ-RPCWS-014]

- **Boundary**: `contract`

`RpcWsClient` and the WS endpoint SHALL send UTF-8 JSON text frames when a payload extracts zero binary buffers and `WCPB` v1 binary frames (media type `application/vnd.webcompy.rpc-frame+bin`) when one or more exist. Malformed inbound binary frames SHALL answer `-32700`. Stream sending SHALL bound pending outbound frames without blocking control frames.

#### Scenario: [Contract] Adaptive text and WCPB binary framing across operations

- **WHEN** a scalar call, a binary-bearing call, a mixed `batch`, and a `bytes`-bearing stream item are sent
- **THEN** zero-binary frames SHALL be text frames and binary-bearing frames SHALL be `WCPB` v1 binary frames decoded without Base64

#### Scenario: [Contract] Bounded stream backpressure preserves control frames

- **WHEN** a stream yields binary chunks faster than the socket drains and the client sends `_webcompy.ping` or `_webcompy.stream_cancel`
- **THEN** pending stream frames SHALL remain at the configured bound
- **AND** `_webcompy.pong` and the cancel SHALL still process and close the generator

## REMOVED Requirements

### Requirement: RpcWsClient shall perform JSON-RPC calls over a shared WebSocket
**Reason**: Replaced by refreshed `REQ-RPCWS-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-001` in ADDED Requirements above.

### Requirement: Subscriptions shall deliver server events with cursors as an async iterator
**Reason**: Replaced by refreshed `REQ-RPCWS-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-002` in ADDED Requirements above.

### Requirement: Reconnection shall rejoin subscriptions with the last received cursor
**Reason**: Replaced by refreshed `REQ-RPCWS-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-003` in ADDED Requirements above.

### Requirement: Subscriptions shall end when the connection terminates permanently
**Reason**: Replaced by refreshed `REQ-RPCWS-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-004` in ADDED Requirements above.

### Requirement: The server replay buffer shall be bounded per subscription stream
**Reason**: Replaced by refreshed `REQ-RPCWS-005` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-005` in ADDED Requirements above.

### Requirement: Application-level heartbeat shall detect dead connections
**Reason**: Replaced by refreshed `REQ-RPCWS-006` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-006` in ADDED Requirements above.

### Requirement: The WS endpoint shall support server-initiated reconnection via a reserved close notification
**Reason**: Replaced by refreshed `REQ-RPCWS-007` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-007` in ADDED Requirements above.

### Requirement: RpcWsClient shall be browser-runtime-only with SSR no-op
**Reason**: Replaced by refreshed `REQ-RPCWS-008` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-008` in ADDED Requirements above.

### Requirement: The WebSocket transport shall stream flagged calls per stream_id
**Reason**: Replaced by refreshed `REQ-RPCWS-009` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-009` in ADDED Requirements above.

### Requirement: Stream calls shall be per-call with fail-fast on disconnect
**Reason**: Replaced by refreshed `REQ-RPCWS-010` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-010` in ADDED Requirements above.

### Requirement: RpcWsClient shall provide a typed stream call
**Reason**: Replaced by refreshed `REQ-RPCWS-011` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-011` in ADDED Requirements above.

### Requirement: WebSocket RPC dispatch and streaming SHALL execute inside connection and per-operation DI scopes with AsyncExitStack cleanup
**Reason**: Replaced by refreshed `REQ-RPCWS-012` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-012` in ADDED Requirements above.

### Requirement: SubscriptionHub SHALL isolate subscription streams by scope and fail-closed partition_key
**Reason**: Replaced by refreshed `REQ-RPCWS-013` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-013` in ADDED Requirements above.

### Requirement: WebSocket RPC SHALL adaptively send WCPB binary frames for binary payloads with bounded stream backpressure
**Reason**: Replaced by refreshed `REQ-RPCWS-014` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-RPCWS-014` in ADDED Requirements above.
