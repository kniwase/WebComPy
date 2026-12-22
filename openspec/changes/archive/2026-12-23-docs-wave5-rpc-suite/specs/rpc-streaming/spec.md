# Spec Delta

## ADDED Requirements

### Requirement: Streaming procedures shall register from generator functions with an iterable return annotation [REQ-RPCSTR-001]

- **Boundary**: `api`

A `StreamingProcedure` SHALL register only a generator function with a subscripted iterable return annotation matching its kind (async: `AsyncIterator[T]`/`AsyncIterable[T]`; sync: `Iterator[T]`/`Iterable[T]`). The result schema SHALL be element type `T`; bare, mismatched-kind, non-generator, non-iterable, element-mismatched, and duplicate-name bindings SHALL be rejected.

#### Scenario: [API] Async generator registers with element schema

- **WHEN** an async generator annotated `-> AsyncIterator[Item]` is bound to a `StreamingProcedure` declaring `Item`
- **THEN** the procedure SHALL be registered as streaming with result schema `Item`

#### Scenario: [API] Sync generator registers

- **WHEN** a generator annotated `-> Iterator[int]` is bound to a `StreamingProcedure` declaring `int`
- **THEN** the procedure SHALL be registered as streaming with element schema `int`

#### Scenario: [API] Unsubscripted iterable return annotation is rejected

- **WHEN** a generator annotated `-> AsyncIterator` with no type argument is bound to a `StreamingProcedure`
- **THEN** binding SHALL raise an error identifying the missing element type

#### Scenario: [API] Non-generator function with iterable annotation is rejected

- **WHEN** a plain function annotated `-> Iterator[int]` is bound to a `StreamingProcedure`
- **THEN** binding SHALL raise an error stating that streaming procedures require generator functions

#### Scenario: [API] Element type mismatch with the contract is rejected

- **WHEN** a generator annotated `-> AsyncIterator[Other]` is bound to a `StreamingProcedure` declaring a different element type
- **THEN** binding SHALL raise an error naming the element type

### Requirement: RpcStream shall expose typed async iteration with state and close semantics [REQ-RPCSTR-002]

- **Boundary**: `api`

`RpcStream` SHALL be an async iterator yielding items decoded with the caller-provided `result_type` and transfer `meta`. Its `state` signal SHALL be `OPEN` while active, `CLOSED` after normal exhaustion or explicit close, and `FAILED` after a mid-stream error. `close()` SHALL be idempotent, SHALL cancel the transport, and SHALL run on `async with` exit.

#### Scenario: [API] Typed items are decoded per item

- **WHEN** a stream of `{"n": 1}`-shaped items is consumed with `result_type=Item`
- **THEN** each yielded item SHALL be an `Item` instance

#### Scenario: [API] Mid-stream error raises RpcError

- **WHEN** the server reports a mid-stream error with code `-32603`
- **THEN** the next `__anext__` SHALL raise `RpcError` with that code
- **AND** the `state` value SHALL be `RpcStreamState.FAILED`

#### Scenario: [API] Exhaustion finishes the iterator

- **WHEN** the server finishes the stream normally
- **THEN** iteration SHALL end with `StopAsyncIteration`
- **AND** the `state` value SHALL be `RpcStreamState.CLOSED`

#### Scenario: [API] close is idempotent and stops the stream

- **WHEN** `close()` is called twice on an active stream
- **THEN** no exception SHALL be raised
- **AND** no further items SHALL be delivered

#### Scenario: [API] async with closes on exit

- **WHEN** `async with` over a stream exits normally or via `break`
- **THEN** the stream SHALL be closed as if `close()` had been called

### Requirement: Client close shall cancel the server-side generator [REQ-RPCSTR-003]

- **Boundary**: `contract`

When the client closes an active stream, the transport SHALL signal cancellation (HTTP fetch abort or WebSocket stream-cancel notification). The server SHALL stop the generator (async generators via `aclose()`, sync generators at their next yield) and SHALL NOT produce further items after cancellation.

#### Scenario: [Contract] Closing an HTTP stream aborts the fetch

- **WHEN** `close()` is called on an active HTTP stream
- **THEN** the underlying fetch SHALL be aborted
- **AND** the server SHALL stop the generator

#### Scenario: [Contract] Closing a WebSocket stream sends cancel

- **WHEN** `close()` is called on an active WebSocket stream
- **THEN** the client SHALL send the stream-cancel notification for that stream
- **AND** the server SHALL stop the generator

### Requirement: Component-scoped streams shall be closed on destroy [REQ-RPCSTR-004]

- **Boundary**: `api`

A stream created during component setup SHALL be closed automatically when that component is destroyed, cancelling its transport and stopping the server-side generator, as if `close()` had been called.

#### Scenario: [API] Component destroy closes the stream

- **WHEN** a component that started a stream is destroyed while the stream is active
- **THEN** the stream SHALL be closed and the server-side generator SHALL stop

### Requirement: SSR shall return an empty finished stream with a warning and no transfer [REQ-RPCSTR-005]

- **Boundary**: `api`

Outside a live browser client (SSR/SSG), stream client APIs SHALL NOT dispatch in-process or over the network, SHALL NOT use the fetch transfer cache, and SHALL NOT add stream items or state to the hydration transfer payload. They SHALL emit a `UserWarning` and return an empty stream with `state == CLOSED`.

#### Scenario: [API] SSG produces an empty stream

- **WHEN** a page using `rpc.stream(...)` is statically generated
- **THEN** no HTTP request SHALL be issued
- **AND** the returned stream SHALL be immediately empty with `state == CLOSED`
- **AND** the hydration payload SHALL contain no entry for the stream

### Requirement: WcpbStreamDecoder SHALL reassemble length-prefixed binary stream frames across arbitrary chunk boundaries [REQ-RPCSTR-006]

- **Boundary**: `contract`

`RpcHttpClient.stream` SHALL decode `application/vnd.webcompy.rpc-stream+bin` responses as reassembled `[4B uint32 BE frame_len][WCPB v1 frame]` chunks across arbitrary split or coalesced boundaries. A zero or over-limit `frame_len`, a truncated or unterminated stream, and trailing bytes after `done` SHALL fail the stream; `error` frames SHALL raise `RpcError`.

#### Scenario: [Contract] Binary stream items split across chunks decode in order

- **WHEN** a server emits two WCPB `item` chunks and a `done` chunk and delivery splits the bytes mid-header and mid-buffer across multiple reads
- **THEN** iteration SHALL yield both reconstructed items in exact order
- **AND** the `state` value SHALL transition to `RpcStreamState.CLOSED`

#### Scenario: [Contract] Truncated binary stream or oversized length prefix fails RpcStream

- **WHEN** a binary stream response closes mid-frame or declares a `frame_len` exceeding the limit
- **THEN** iteration SHALL raise `RpcError`
- **AND** the `state` value SHALL transition to `RpcStreamState.FAILED`
- **AND** the underlying byte stream SHALL be closed

## REMOVED Requirements

### Requirement: Streaming procedures shall register from generator functions with an iterable return annotation
**Reason**: Refreshed with a `REQ-RPCSTR` identifier and a single `api` Boundary; annotation-kind matching (async vs sync iterable origin) stated explicitly and the result schema pinned to the extracted element type.
**Migration**: Replaced by REQ-RPCSTR-001 in the ADDED Requirements of this delta.

### Requirement: RpcStream shall expose typed async iteration with state and close semantics
**Reason**: Refreshed with a `REQ-RPCSTR` identifier and a single `api` Boundary; internal decode helper names replaced with the observable `result_type`/`meta` decoding contract and state transitions.
**Migration**: Replaced by REQ-RPCSTR-002 in the ADDED Requirements of this delta.

### Requirement: Client close shall cancel the server-side generator
**Reason**: Refreshed with a `REQ-RPCSTR` identifier and a single `contract` Boundary; transport cancellation signals and server generator stop outcomes kept, with the sync-generator next-yield stopping point stated.
**Migration**: Replaced by REQ-RPCSTR-003 in the ADDED Requirements of this delta.

### Requirement: Component-scoped streams shall be closed on destroy
**Reason**: Refreshed with a `REQ-RPCSTR` identifier and a single `api` Boundary; the internal chained-hook mechanism replaced with the observable setup-created/destroy-closed outcome.
**Migration**: Replaced by REQ-RPCSTR-004 in the ADDED Requirements of this delta.

### Requirement: SSR shall return an empty finished stream with a warning and no transfer
**Reason**: Refreshed with a `REQ-RPCSTR` identifier and a single `api` Boundary; the live-browser-client condition and the no-dispatch, no-cache, no-transfer outcomes stated as one atomic contract.
**Migration**: Replaced by REQ-RPCSTR-005 in the ADDED Requirements of this delta.

### Requirement: WcpbStreamDecoder SHALL reassemble length-prefixed binary stream frames across arbitrary chunk boundaries
**Reason**: Refreshed with a `REQ-RPCSTR` identifier and a single `contract` Boundary; zero-length prefixes and trailing bytes after `done` added as verified failure cases alongside over-limit prefixes and truncated streams.
**Migration**: Replaced by REQ-RPCSTR-006 in the ADDED Requirements of this delta.
