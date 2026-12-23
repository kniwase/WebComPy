# WebSocket Composable

## Purpose

WebSockets provide a bidirectional, full-duplex text channel between the browser and a server. WebComPy exposes them through `use_websocket`, the second network-occurrence composable: it returns a connection handle that is itself an `AsyncIterator[str]`, exposing `.state` (a `Signal[ConnectionState]` cell, extended additively with `RECONNECTING`), `.last_close` (a `Signal[CloseInfo | None]` cell), `.send()`, and `.close()`. The composable reuses the shared, app-DI-scope connection registry from `sse-composable` (multiplexing per `(transport, key)`, per-subscriber FIFO queues, reference-counted open/close) with a protocols-aware key component. Unlike native `EventSource`, native `WebSocket` has no automatic reconnection, so the framework owns a reconnect loop with exponential backoff and jitter.

## Requirements

### Requirement: use_websocket shall return a bidirectional connection handle that is an async iterator of text messages [REQ-WS-001]

- **Boundary**: `api`

`use_websocket` SHALL be importable from `webcompy` and `webcompy.realtime` and SHALL return a handle that is an `AsyncIterator[str]` yielding received text frames in arrival order, exposes `.state`, `.last_close`, `.send()`, and `.close()`, registers no hydration-transfer entry, and ignores binary frames.

#### Scenario: [API] Iterating received text messages
- **WHEN** a component calls `use_websocket("/ws")` and the server sends two identical text frames `"pong"`
- **THEN** iteration SHALL yield both frames in order, with no deduplication

#### Scenario: [API] Sending a text message while connected
- **WHEN** `.state` is `OPEN` and `send("hello")` is called
- **THEN** exactly one text frame `"hello"` SHALL be sent on the underlying socket

#### Scenario: [API] Binary frames are ignored with a warning on text-only connections
- **WHEN** the server sends a binary frame and only public text-only subscribers are attached
- **THEN** a `UserWarning` SHALL be emitted and no item SHALL be delivered

#### Scenario: [API] Binary frames route exclusively to internal binary-capable subscribers
- **WHEN** an internal binary-capable subscriber such as `RpcWsClient` shares the connection with a public subscriber and a binary frame arrives
- **THEN** the frame SHALL be delivered only to the binary-capable subscriber, with no warning and no public item

### Requirement: use_websocket shall share connections through the realtime registry with protocols-aware keying [REQ-WS-002]

- **Boundary**: `contract`

Subscribers in one app DI scope SHALL share one connection through the shared realtime registry keyed by `(transport, URL, normalized protocols)`, with sorted protocols and empty for `None`. Last detach SHALL close the socket; each subscriber SHALL have a FIFO queue, unbounded unless `max_queue` drops oldest.

#### Scenario: [Contract] Same URL and protocols share one socket
- **WHEN** two components call `use_websocket("/ws")` in the same app DI scope
- **THEN** exactly one underlying socket SHALL open and both iterators SHALL receive every message independently

#### Scenario: [Contract] Different protocols do not share
- **WHEN** `use_websocket("/ws")` and `use_websocket("/ws", protocols=("graphql-ws",))` are used
- **THEN** two separate underlying sockets SHALL open

#### Scenario: [Contract] No DI scope falls back with a warning
- **WHEN** `use_websocket("/ws")` is called with no app DI scope available
- **THEN** a `UserWarning` SHALL be emitted and a dedicated non-shared connection SHALL be created

#### Scenario: [Contract] Differing reconnection parameters warn on a shared connection
- **WHEN** a later subscriber requests the same URL and protocols with different reconnection parameters
- **THEN** a `UserWarning` SHALL be emitted and the existing connection parameters SHALL remain in effect

### Requirement: use_websocket shall reconnect with exponential backoff and jitter after abnormal closure [REQ-WS-003]

- **Boundary**: `contract`

After a non-user-initiated close with code other than `1000` when `reconnect=True`, the connection SHALL retry with delay `min(reconnect_max_delay, reconnect_base_delay * 2**(n-1))` times jitter in `[0.5, 1.0]`, unlimited unless `reconnect_max_attempts`, with `.state` `RECONNECTING` until `OPEN` or terminal `CLOSED`.

#### Scenario: [Contract] Reconnect after abnormal closure
- **WHEN** an open connection closes with code `1006` and `reconnect=True`
- **THEN** `.state` SHALL become `RECONNECTING`
- **AND** the first retry delay SHALL be within `[0.5 * reconnect_base_delay, reconnect_base_delay]`
- **AND** on success `.state` SHALL become `OPEN` and iteration SHALL continue

#### Scenario: [Contract] Backoff doubles up to the cap
- **WHEN** attempts fail repeatedly with `reconnect_base_delay=1.0`, `reconnect_max_delay=30.0`, and jitter factor `1.0`
- **THEN** successive delays SHALL equal `1, 2, 4, 8, ...` and SHALL NOT exceed `30.0` before jitter

#### Scenario: [Contract] No reconnect on clean close
- **WHEN** the server closes with code `1000`
- **THEN** `.state` SHALL become `CLOSED` and no reconnection SHALL be attempted

#### Scenario: [Contract] Max attempts exhausts to CLOSED
- **WHEN** `reconnect_max_attempts=2` and both attempts fail
- **THEN** `.state` SHALL become `CLOSED` and no further attempt SHALL be scheduled

#### Scenario: [Contract] A retry open failure does not silently stop the loop
- **WHEN** a retry fails to open because socket construction raises
- **THEN** a `UserWarning` SHALL be emitted
- **AND** another attempt SHALL be scheduled unless attempts are exhausted, in which case `.state` SHALL become `CLOSED`

### Requirement: use_websocket shall expose the most recent close information [REQ-WS-004]

- **Boundary**: `api`

`.last_close` SHALL be a signal holding `CloseInfo(code, reason, was_clean)` for the most recent underlying close, or `None` before any close, SHALL update on every close, and SHALL NOT reset when the connection reopens.

#### Scenario: [API] Close info is recorded
- **WHEN** the connection closes with code `1006`, reason `"abnormal"`, unclean
- **THEN** `.last_close.value` SHALL equal `CloseInfo(1006, "abnormal", False)`

#### Scenario: [API] Last close persists across reconnection
- **WHEN** the connection closes with code `1006` and then reconnects successfully
- **THEN** `.last_close.value` SHALL still hold the `1006` value while `.state.value` is `OPEN`

### Requirement: Disconnected sends shall warn and discard by default, with opt-in buffering [REQ-WS-005]

- **Boundary**: `api`

When `.send(data)` is called while not `OPEN`, the default SHALL emit a `UserWarning` and discard `data`; with `buffer_while_disconnected=True`, sends SHALL queue FIFO unbounded and flush in order on next `OPEN`; the buffer SHALL be discarded at terminal `CLOSED`.

#### Scenario: [API] Default discards with a warning
- **WHEN** `send("x")` is called while `.state` is `RECONNECTING` and buffering is not enabled
- **THEN** a `UserWarning` SHALL be emitted and no frame SHALL be sent later for that call

#### Scenario: [API] Opt-in buffer flushes on open
- **WHEN** `buffer_while_disconnected=True`, `send("a")` and `send("b")` occur during `RECONNECTING`, and the connection opens
- **THEN** frames `"a"` then `"b"` SHALL be sent in that order

### Requirement: URLs shall be passed through to the native WebSocket constructor [REQ-WS-006]

- **Boundary**: `contract`

The given URL SHALL pass unchanged to the native `WebSocket` constructor on the main thread, without prepending `AppConfig.base_url` or other rewriting; the browser SHALL resolve relative URLs against the document base, and worker contexts SHALL resolve relative URLs before construction.

#### Scenario: [Contract] Relative URL passes through unchanged
- **WHEN** `use_websocket("/ws")` is called on a page served at `/app/`
- **THEN** the native `WebSocket` SHALL be constructed with `"/ws"` unchanged

### Requirement: SSR shall return an empty finished handle with a warning and no hydration transfer [REQ-WS-007]

- **Boundary**: `contract`

During SSR/SSG, with no resolved port or a server no-op port outside a live client, `use_websocket` SHALL return an empty finished handle with `.state` `CLOSED` and `.last_close` `None`, emit a `UserWarning`, warn and discard on `.send()`, open no socket, and add no hydration-transfer entry.

#### Scenario: [Contract] SSG produces no socket
- **WHEN** a page using `use_websocket` is statically generated with a server no-op port
- **THEN** no `WebSocket` SHALL be constructed, the iterator SHALL be empty, `.state.value` SHALL be `CLOSED`, and the hydration payload SHALL contain no entry for the handle

### Requirement: Component-scoped subscriptions shall be detached on component destroy [REQ-WS-008]

- **Boundary**: `api`

Inside component setup, the subscription SHALL detach on component destroy through the destroy hook chained with existing hooks; abandoned handles SHALL detach when garbage-collected, so the registry reference count SHALL NOT leak and last detach SHALL cancel pending reconnect.

#### Scenario: [API] Component destroy detaches
- **WHEN** a component using `use_websocket` is destroyed
- **THEN** its subscriber queue SHALL be removed and, if it was the last subscriber, the underlying socket SHALL close and any pending reconnect SHALL be cancelled

### Requirement: The WebSocket handle shall support force-closing with a non-normal close code [REQ-WS-009]

- **Boundary**: `api`

`force_close(code=4000, reason="")` SHALL record synthetic `CloseInfo(code, reason, False)` and close the socket while keeping reconnect active. On an explicitly closed live connection it SHALL be a silent no-op; on an SSR handle it SHALL warn and no-op; stale closes are ignored and typed handles forward it.

#### Scenario: [API] Force close engages the reconnect loop

- **WHEN** `force_close(4000, "heartbeat timeout")` is called on an open connection
- **THEN** `.last_close` SHALL report `CloseInfo(4000, "heartbeat timeout", False)`
- **AND** `.state` SHALL become `RECONNECTING` and return to `OPEN` on recovery

#### Scenario: [API] Force close is a no-op on a closed connection

- **WHEN** `force_close(...)` is called after the connection is explicitly closed or terminated (or on an SSR fallback handle)
- **THEN** no transition SHALL occur and no error SHALL be raised (emitting `UserWarning` only on the SSR fallback handle)

#### Scenario: [API] Stale close events after force close are ignored

- **WHEN** the old socket fires its own close event with code `1000` after `force_close`
- **THEN** the connection SHALL NOT terminate and the reconnect loop SHALL continue

#### Scenario: [API] Force close on a non-reconnecting connection terminates it

- **WHEN** `force_close(4000)` is called on an open connection configured with `reconnect=False`
- **THEN** `.state` SHALL become `CLOSED` with no reconnect scheduled
