# Spec Delta

## ADDED Requirements

### Requirement: JSON-RPC 2.0 dispatcher [REQ-JRPC-001]

- **Boundary**: `contract`

The framework SHALL expose a JSON-RPC 2.0 ASGI endpoint at `/_webcompy-rpc` (custom path allowed), absent from routes when no contracts are bound and bypassing user-mount collision validation. It SHALL implement `jsonrpc`/`method`/`params`/`id`, single and batch requests, notifications, and error codes `-32700`, `-32600`, `-32601`, `-32602`, `-32603`.

#### Scenario: [Contract] Single call

- **WHEN** a client POSTs `{"jsonrpc": "2.0", "method": "get_user", "params": {"id": 1}, "id": 1}` with a bound `get_user` procedure
- **THEN** the dispatcher SHALL respond with `{"jsonrpc": "2.0", "result": <value>, "id": 1}`

#### Scenario: [Contract] Positional params relying on defaults

- **WHEN** a client POSTs `{"jsonrpc": "2.0", "method": "add", "params": [5], "id": 1}` for a bound contract procedure
- **THEN** the dispatcher SHALL answer `-32602` (contract procedures take a single object parameter)

#### Scenario: [Contract] Object params relying on dataclass defaults

- **WHEN** a client POSTs `{"jsonrpc": "2.0", "method": "add", "params": {"a": 5}, "id": 1}` for a bound procedure whose parameter dataclass declares `b: int = 0`
- **THEN** the procedure SHALL receive the reconstructed instance with `b=0` and the response SHALL be `{"jsonrpc": "2.0", "result": 5, "id": 1}`

#### Scenario: [Contract] Batch call

- **WHEN** a client POSTs an array of valid request objects
- **THEN** the dispatcher SHALL process each entry independently and return an array of per-entry responses excluding notifications

#### Scenario: [Contract] Notification

- **WHEN** a client sends a request object without an `id`
- **THEN** the procedure SHALL execute and no response body SHALL be returned for that entry

#### Scenario: [Contract] Unknown method

- **WHEN** a client calls an unbound method name
- **THEN** the response SHALL be a JSON-RPC error with code `-32601`

#### Scenario: [Contract] Malformed request

- **WHEN** a client POSTs invalid JSON or an object failing envelope validation
- **THEN** the response SHALL use error code `-32700` or `-32600` respectively

#### Scenario: [Contract] Batch containing only notifications

- **WHEN** a client POSTs a batch array whose entries are all notifications
- **THEN** the procedures SHALL execute and the server SHALL return no response body (not even an empty array)

#### Scenario: [Contract] Empty batch array

- **WHEN** a client POSTs an empty JSON array as the batch
- **THEN** the response SHALL be a JSON-RPC error with code `-32600`

### Requirement: Procedure registration by annotated signature [REQ-JRPC-002]

- **Boundary**: `api`

`ProcedureRegistry.bind(contract, impl)` and `@app.rpc.bind(contract)` SHALL register `Procedure`, `StreamingProcedure`, and `Subscription` implementations, rejecting untyped or variadic parameters, contract mismatches, collisions, and framework-reserved names. `RpcError` from a procedure SHALL surface its `code`/`message`/`data`; other exceptions SHALL map to `-32603`.

#### Scenario: [API] Contract binding registers a procedure

- **WHEN** a fully annotated async function is bound to a matching `Procedure` contract
- **THEN** it SHALL be callable via its registered name through the dispatcher

#### Scenario: [API] Decorator registration

- **WHEN** a fully annotated function is decorated with `@app.rpc.bind(contract)` for a matching contract
- **THEN** it SHALL be registered exactly as with the two-argument `bind(contract, impl)` form

#### Scenario: [API] Untyped procedure rejected

- **WHEN** a function with unannotated parameters is bound to a contract
- **THEN** binding SHALL raise an error identifying the offending parameters

#### Scenario: [API] Contract mismatch rejected

- **WHEN** a function whose annotations disagree with the contract's declared types is bound
- **THEN** binding SHALL raise an error naming the mismatch

#### Scenario: [API] Reserved name rejected

- **WHEN** a contract or binding targets a framework-reserved method name
- **THEN** an error SHALL be raised

#### Scenario: [API] Explicit RpcError raised by procedure preserves structured error fields

- **WHEN** a bound `Procedure` raises `RpcError(-32001, "Unauthorized", {"realm": "api"})`
- **THEN** the dispatcher SHALL respond with `{"jsonrpc": "2.0", "error": {"code": -32001, "message": "Unauthorized", "data": {"realm": "api"}}, "id": <id>}`
- **WHEN** a bound `Procedure` raises an unexpected `RuntimeError`
- **THEN** the dispatcher SHALL respond with `{"jsonrpc": "2.0", "error": {"code": -32603, "message": "Internal error"}, "id": <id>}` without exposing internal exception details on the wire

### Requirement: Server-side typed decoding with mandatory allowlist [REQ-JRPC-003]

- **Boundary**: `contract`

Contract-bound procedures and subscriptions SHALL take one object-form `params` value decoded strictly against `params_type` from implementation annotations, never from request content; array-form params SHALL answer `-32602`. `meta` type restoration SHALL be limited to built-in tags plus explicitly allowlisted types; client-named classes SHALL NEVER be resolved.

#### Scenario: [Contract] Typed params reconstruction

- **WHEN** a procedure is called with object-form `params` matching its parameter dataclass
- **THEN** the procedure SHALL receive a reconstructed instance
- **AND** extra keys in the payload SHALL be rejected with error `-32602` (strict decoding)

#### Scenario: [Contract] Array-form params are rejected for contract procedures

- **WHEN** a contract-bound procedure is called with array-form `params`
- **THEN** the dispatcher SHALL respond with error `-32602`

#### Scenario: [Contract] Unregistered type tag rejected

- **WHEN** request metadata references a type tag outside the built-in set and not in the allowlist registry
- **THEN** the dispatcher SHALL respond with error `-32602` and SHALL NOT attempt class resolution

### Requirement: Metadata extension member [REQ-JRPC-004]

- **Boundary**: `contract`

Requests and responses MAY carry a `meta` member (path-to-type-tag map) without altering standard JSON-RPC members. Peers ignoring `meta` SHALL interoperate normally. Results SHALL encode non-JSON-native values with `meta` so the framework client restores original Python types.

#### Scenario: [Contract] Typed result with metadata

- **WHEN** a procedure returns a dataclass containing `bytes` and `Decimal` fields
- **THEN** the response `result` SHALL contain pristine JSON and `meta` SHALL record those types
- **AND** the framework client SHALL restore the original Python types

#### Scenario: [Contract] Generic client interoperability

- **WHEN** a non-WebComPy JSON-RPC client calls a procedure with plain JSON params and ignores `meta`
- **THEN** the call SHALL succeed per the JSON-RPC 2.0 specification

### Requirement: Typed browser client over FetchPort [REQ-JRPC-005]

- **Boundary**: `api`

Contract calls SHALL run through `Procedure` via `RpcCall`, streams via `StreamingProcedure`, batches via `batch(*RpcCall)`, and notifications via `notify(*RpcCall)`; empty `batch`/`notify` SHALL be no-ops and no module-level `call`/`stream` SHALL exist. During SSR/SSG, calls and batches SHALL bake into the hydration transfer cache; notifications SHALL NOT. Errors SHALL raise `RpcError`.

#### Scenario: [API] RPC during SSR is baked

- **WHEN** a component performs a contract-based RPC call during SSR against the same app's dispatcher
- **THEN** no network I/O SHALL occur
- **AND** the response SHALL be recorded in the hydration transfer cache so the browser replays it without re-calling

#### Scenario: [API] Batch during SSR is baked as an array

- **WHEN** a component performs `await batch(add(http_client, p1), add(http_client, p2))` during SSR
- **THEN** no network I/O SHALL occur
- **AND** the single array POST SHALL be recorded in the hydration transfer cache so the browser replays it without re-calling

#### Scenario: [API] Notify during SSR is not baked

- **WHEN** a component performs `await notify(add(http_client, p1))` during SSR
- **THEN** no network I/O SHALL occur
- **AND** no transfer entry SHALL be recorded (HTTP `204` / no-frame)

#### Scenario: [API] Empty batch is a no-op

- **WHEN** `await batch()` with no calls is evaluated during SSR or in the browser
- **THEN** no I/O SHALL occur and `()` SHALL be returned with no transfer entry

#### Scenario: [API] Empty notify is a no-op

- **WHEN** `await notify()` with no calls is evaluated during SSR or in the browser
- **THEN** no I/O SHALL occur and `None` SHALL be returned with no transfer entry

#### Scenario: [API] Error mapping

- **WHEN** the dispatcher returns a JSON-RPC error
- **THEN** the client SHALL raise `RpcError` with the error's code, message, and data

#### Scenario: [API] No module-level call/stream functions

- **WHEN** a module attempts to import `call`, `notify`, or `stream` from `webcompy.rpc`
- **THEN** importing `call` or `stream` SHALL fail (the names are not exported)
- **AND** `batch` SHALL be importable as `batch(*calls: RpcCall, return_exceptions=False)` and `notify` SHALL be importable as `notify(*calls: RpcCall)`

### Requirement: The dispatcher shall support a WebSocket transport [REQ-JRPC-006]

- **Boundary**: `contract`

HTTP and WebSocket dispatch SHALL share envelope validation, batch handling, invocation, error mapping, and `meta` handling, answering `-32602` for array-form params on both transports. The WebSocket endpoint SHALL accept text and WCPB binary frames, respond with text frames when no binary buffers exist and WCPB frames otherwise, and clean up subscription state on close.

#### Scenario: [Contract] WebSocket single call

- **WHEN** a client sends `{"jsonrpc": "2.0", "method": "add", "params": {"a": 1, "b": 2}, "id": 1}` as a text frame for a bound contract procedure
- **THEN** the endpoint SHALL respond with `{"jsonrpc": "2.0", "result": 3, "id": 1}` as a text frame (and with a WCPB v1 binary frame when binary buffers are present)

#### Scenario: [Contract] WebSocket array params are rejected

- **WHEN** a client sends `{"jsonrpc": "2.0", "method": "add", "params": [1, 2], "id": 1}` for a contract-bound procedure over WebSocket
- **THEN** the endpoint SHALL respond with error `-32602`

#### Scenario: [Contract] Shared semantics with HTTP

- **WHEN** the same contract-bound procedure is invoked over HTTP POST and over WebSocket with object-form params
- **THEN** envelope validation, decoding, and error mapping SHALL behave identically

#### Scenario: [Contract] Connection close cleans up subscriptions

- **WHEN** a socket with active subscription streams closes
- **THEN** the server SHALL terminate those streams and release their per-connection state

### Requirement: Subscription procedures shall be registrable with a bounded replay buffer [REQ-JRPC-007]

- **Boundary**: `contract`

Subscriptions SHALL register via `bind` with a `Subscription` contract. Per stream key, the dispatcher SHALL assign monotonic `cursor`s, forward notification frames, and keep a bounded replay buffer (`replay_size`, default `256`). Rejoining SHALL replay cursors after `last_cursor` when buffered and SHALL answer `resync_required` when any missed cursor was evicted.

#### Scenario: [Contract] Rejoin within the buffer replays missed events

- **WHEN** a subscriber rejoins with `last_cursor=10` and the buffer holds cursors `8`–`30`
- **THEN** the server SHALL deliver cursors `11`–`30` before resuming live events

#### Scenario: [Contract] Rejoin beyond the buffer requires resync

- **WHEN** a subscriber rejoins with a cursor older than the buffer's replayable range (at least one missed event has been evicted)
- **THEN** the server SHALL answer `resync_required` and SHALL NOT fabricate or silently skip events

### Requirement: The stream extension member shall select streamed responses [REQ-JRPC-008]

- **Boundary**: `contract`

A `"stream": true` member SHALL select streamed responses for `StreamingProcedure` targets only. A missing member on a streaming target, the member present on an ordinary target, streaming entries in batches, and notifications to streaming targets SHALL each answer `-32600` per entry or not execute, without affecting ordinary procedures.

#### Scenario: [Contract] Streaming procedure called without the member errors

- **WHEN** a client calls a streaming procedure without `"stream": true`
- **THEN** the response SHALL be a JSON-RPC error with code `-32600`

#### Scenario: [Contract] Ordinary procedure called with the member errors

- **WHEN** a client calls an ordinary procedure with `"stream": true`
- **THEN** the response SHALL be a JSON-RPC error with code `-32600`

#### Scenario: [Contract] Streaming entry in a batch errors per entry

- **WHEN** a batch contains a streaming procedure call (with or without the member)
- **THEN** that entry's response SHALL be a JSON-RPC error with code `-32600`
- **AND** other entries SHALL be processed normally

#### Scenario: [Contract] Notification to a streaming procedure does not execute

- **WHEN** a notification (no `id`) targets a streaming procedure
- **THEN** the procedure SHALL NOT execute and no response SHALL be produced

### Requirement: The HTTP dispatcher shall answer flagged streaming requests with an SSE stream [REQ-JRPC-009]

- **Boundary**: `contract`

A flagged streaming request SHALL stream `item`/`done`/`error` events: `application/vnd.webcompy.rpc-stream+bin` length-prefixed WCPB chunks when `Accept` allows and binary buffers are present, else `text/event-stream`, both `200` with `Cache-Control: no-store`. Pre-stream errors SHALL answer JSON; disconnect SHALL close the generator.

#### Scenario: [Contract] Successful stream emits items then done

- **WHEN** a flagged request targets a non-binary streaming procedure yielding two elements
- **THEN** the response SHALL be `text/event-stream` and SHALL emit two `item` events followed by one `done` event

#### Scenario: [Contract] Binary streaming procedure emits length-prefixed WCPB frames when negotiated

- **WHEN** a flagged request carrying `Accept: application/vnd.webcompy.rpc-stream+bin, application/json` targets a `StreamingProcedure` whose element type contains `bytes` or `bytearray` and yields two chunks
- **THEN** the response SHALL have `Content-Type: application/vnd.webcompy.rpc-stream+bin` and emit two length-prefixed WCPB `"item"` frames carrying raw binary sidecars (without Base64) followed by one `"done"` WCPB frame

#### Scenario: [Contract] Mid-stream exception emits error event

- **WHEN** the generator raises after yielding one element (on either `text/event-stream` or `application/vnd.webcompy.rpc-stream+bin`)
- **THEN** the stream SHALL emit the already-produced item frame followed by an error frame carrying the failure details
- **AND** no completion frame SHALL follow

#### Scenario: [Contract] Invalid params still answer JSON

- **WHEN** a flagged request targets a streaming procedure with invalid params
- **THEN** the response SHALL be `application/json` with a JSON-RPC error body (no SSE or WCPB stream)

#### Scenario: [Contract] Client disconnect stops the generator

- **WHEN** the client disconnects while the stream is active
- **THEN** the dispatcher SHALL stop iterating the generator and SHALL close it

### Requirement: The HTTP client shall provide a typed stream call [REQ-JRPC-010]

- **Boundary**: `api`

`RpcHttpClient.stream` SHALL post a `"stream": true` envelope via `FetchPort.stream_bytes` (WCPB accept) when the element schema or request `params` carries binary buffers, else via `FetchPort.stream` (SSE). JSON error responses SHALL fail the returned stream with `RpcError` before any item is yielded. No module-level stream function SHALL exist.

#### Scenario: [API] JSON-RPC error answered as JSON raises before iteration

- **WHEN** a streaming contract targets an unknown method and the dispatcher responds with a JSON-RPC error body
- **THEN** iterating the returned stream SHALL raise `RpcError` (the stream SHALL be failed before any item is delivered)

#### Scenario: [API] SSE stream yields typed items

- **WHEN** `produce(http_client, ProduceParams(2))` for a bound non-binary streaming procedure is consumed
- **THEN** `RpcHttpClient.stream` SHALL use `FetchPort.stream` and iteration SHALL yield the decoded `Item` instances and then finish

#### Scenario: [API] Binary WCPB stream yields typed binary chunks via stream_bytes

- **WHEN** `export_chunks(http_client, ExportParams("orders"))` for a `StreamingProcedure` whose element dataclass contains `bytes` is consumed
- **THEN** `RpcHttpClient.stream` SHALL use `FetchPort.stream_bytes`, decode length-prefixed WCPB frames without Base64, yield reconstructed element instances, and finish

### Requirement: The typed browser client shall support RPC middleware on HTTP transports [REQ-JRPC-011]

- **Boundary**: `api`

The HTTP client paths (`call`, `notify`, `batch`, SSE streaming) SHALL invoke registered `RpcMiddleware` around dispatch. Middleware SHALL observe procedure name, typed params before encoding, mutable per-call headers, and result type; mutated values SHALL affect envelope encoding and request headers respectively.

#### Scenario: [API] Auth header middleware

- **WHEN** a middleware adds an `Authorization` header and a call is dispatched
- **THEN** the outgoing POST SHALL carry both the added header and `Content-Type: application/json`

### Requirement: Transport headers shall be a merge point preserving Content-Type [REQ-JRPC-012]

- **Boundary**: `contract`

Per-call middleware headers SHALL merge onto transport headers at the HTTP boundary, with `Content-Type` forced back to the transport-selected wire type: `application/json` when zero binary buffers are sent, `application/vnd.webcompy.rpc-frame+bin` when WCPB binary buffers are sent.

#### Scenario: [Contract] Content-Type cannot be clobbered

- **WHEN** middleware sets `ctx.headers["Content-Type"] = "text/plain"` on a non-binary or binary RPC call
- **THEN** the outgoing request SHALL still send `Content-Type: application/json` (zero-buffer payloads) or `Content-Type: application/vnd.webcompy.rpc-frame+bin` (WCPB payloads)

### Requirement: Core RPC package shall provide transport-neutral envelope and dispatch helpers [REQ-JRPC-013]

- **Boundary**: `api`

The core `webcompy.rpc` package SHALL provide transport-neutral envelope codecs and dispatch/stream-execution helpers importable without the server package or server framework. HTTP, WebSocket, and in-process callers SHALL share validation, `meta` allowlist decoding, error sanitization, and generator-close cleanup; existing server RPC entry points SHALL remain compatible.

#### Scenario: [API] Dispatching JSON-RPC payloads without importing webcompy_server

- **WHEN** a browser or in-process runtime imports core RPC dispatch helpers from `webcompy.rpc` and dispatches single, batch, or notification payloads against a `ProcedureRegistry`
- **THEN** execution SHALL succeed without importing `webcompy_server` or the server framework
- **AND** envelope validation, strict parameter reconstruction, allowlist `meta` decoding, and `-32600`/`-32601`/`-32602`/`-32603` error mapping SHALL match server HTTP/WebSocket dispatch behavior

#### Scenario: [API] Shared stream execution preserves error and generator cleanup semantics

- **WHEN** a sync or async generator `StreamingProcedure` executes through the shared stream runner
- **THEN** items SHALL invoke the caller's item callback with encoded output, `RpcError` and unexpected exceptions SHALL be sanitized consistently before invoking the error callback, exhaustion SHALL invoke the completion callback, and cancellation or failure SHALL close the generator

#### Scenario: [API] Existing webcompy_server.rpc and client exports remain compatible

- **WHEN** existing code imports `create_dispatcher_app` or `dispatch_payload` from `webcompy_server.rpc`
- **THEN** all existing HTTP/SSE and WebSocket endpoints and existing import paths SHALL remain functional without breaking caller contracts

### Requirement: Server RPC handlers SHALL resolve transport-normalized RpcRequestContext and RpcResponseMeta via DI [REQ-JRPC-014]

- **Boundary**: `api`

`webcompy.rpc` SHALL export `RpcRequestContext`, `RpcResponseMeta`, and `RpcResponseMetaError`. Context SHALL expose immutable `transport` (`http`/`ws`/`sse`/`in_process`), `path`, lowercase `headers` with `header()` lookup, `cookies`, `query_params`, `client`, and `asgi_state`. Response meta SHALL mutate HTTP headers/cookies, reject `Content-Type`/`Content-Length`, and fail fast on `ws`/`sse`.

#### Scenario: [API] Inspecting request headers, cookies, query params, and ASGI state inside an HTTP procedure

- **WHEN** an HTTP client POSTs to `/_webcompy-rpc?tenant=acme&tag=a&tag=b` with `Authorization: Bearer tok`, `Cookie: sid=xyz`, and upstream ASGI `scope["state"]["user_id"] = "u-1"`
- **THEN** a single-`params` bound procedure injecting `RpcRequestContext` SHALL observe `ctx.transport == "http"`, `ctx.header("Authorization") == "Bearer tok"`, `ctx.headers["authorization"] == "Bearer tok"`, `ctx.cookies["sid"] == "xyz"`, `ctx.query_params["tag"] == ("a", "b")`, and `ctx.asgi_state["user_id"] == "u-1"`
- **AND** attempting in-place mutation such as `ctx.headers["x"] = "y"` SHALL raise `TypeError`

#### Scenario: [API] Emitting custom headers and Set-Cookie headers from an HTTP procedure

- **WHEN** a bound HTTP `Procedure` injects `RpcResponseMeta`, sets `Cache-Control: private, no-store`, and sets cookie `sid=rotated` with `httponly`, `secure`, and `samesite="strict"`
- **THEN** the HTTP JSON-RPC response SHALL include `Cache-Control: private, no-store` and the formatted `Set-Cookie` header alongside `Content-Type: application/json`
- **WHEN** a procedure sets header `content-type` or `Content-Length` via response meta
- **THEN** `ValueError` SHALL be raised so JSON-RPC framing headers cannot be corrupted

#### Scenario: [API] Response header and cookie mutation fails fast on SSE and WebSocket transports

- **WHEN** a bound `StreamingProcedure` over HTTP SSE (`transport == "sse"`) or any procedure over WebSocket (`transport == "ws"`) mutates `RpcResponseMeta` headers or cookies
- **THEN** `RpcResponseMetaError` SHALL be raised immediately rather than silently discarding the header or cookie

### Requirement: HTTP unary, batch, and SSE RPC dispatch SHALL execute inside per-request DI scopes with AsyncExitStack cleanup [REQ-JRPC-015]

- **Boundary**: `contract`

HTTP unary, batch, and SSE dispatch SHALL run inside per-request DI child scopes with an `AsyncExitStack` per entry; batches SHALL share request context and response meta across entries. SSE scopes SHALL stay open across yields and SHALL close the stack before scope disposal on end, error, or disconnect.

#### Scenario: [Contract] Batch entries isolate per-entry DI providers and AsyncExitStack callbacks while sharing HTTP response meta

- **WHEN** an HTTP batch contains two procedure calls where entry 1 registers an `AsyncExitStack` callback, provides an entry-local value, and sets header `X-Batch-1: ok`, and entry 2 injects that entry-local value with default `None` and sets a cookie via `RpcResponseMeta`
- **THEN** entry 2 SHALL observe the entry-local value as `None`
- **AND** entry 1's `AsyncExitStack` callback SHALL complete upon entry 1 completion
- **AND** the combined HTTP batch response SHALL carry both `X-Batch-1: ok` and entry 2's `Set-Cookie` header

#### Scenario: [Contract] SSE streaming call keeps AsyncExitStack open across yields and cleans up on client disconnect

- **WHEN** a bound `StreamingProcedure` enters an async resource on the injected `AsyncExitStack` before its first `yield` and the HTTP SSE client disconnects mid-stream
- **THEN** the generator SHALL be closed and the stack SHALL close while the stream DI scope is still active before scope disposal runs

### Requirement: Core RPC package SHALL provide the WCPB v1 binary sidecar codec with strict bounds validation [REQ-JRPC-016]

- **Boundary**: `contract`

The codec SHALL encode/decode WCPB v1 frames (`WCPB` magic, version `1`, flags `0`, JSON envelope, trailing buffers), restoring `bytes`/`bytearray` at RFC 6901 pointers. Decoding SHALL fail closed on bad magic, version, flags, oversized or truncated fields, trailing bytes, or invalid pointers. `webcompy.rpc` SHALL export both media types, `WcpbDecodeError`, `encode_wcpb`, `decode_wcpb`.

#### Scenario: [Contract] Nested binary leaves round-trip zero-Base64 while preserving bytes and bytearray types

- **WHEN** a JSON-RPC payload containing nested `bytes`, `bytearray`, and `memoryview` fields inside dataclasses, lists, and dicts is encoded via `encode_wcpb` and decoded via `decode_wcpb`
- **THEN** binary buffers SHALL appear raw in the trailing WCPB buffer section (never Base64-encoded in JSON) and decoding SHALL restore exact `bytes` and `bytearray` values at their RFC 6901 paths

#### Scenario: [Contract] Malformed, truncated, non-zero-flag, or oversized WCPB frames fail closed

- **WHEN** `decode_wcpb` receives wrong magic bytes, `version != 1`, `flags != 0`, `json_len` or `buf_count` exceeding configured maxima, truncated buffer data, trailing bytes, or an out-of-range buffer index
- **THEN** `decode_wcpb` SHALL raise `WcpbDecodeError` before allocating unbounded buffers or resolving classes from frame content

### Requirement: HTTP unary and batch RPC SHALL negotiate WCPB binary frames while preserving JSON backward compatibility [REQ-JRPC-017]

- **Boundary**: `contract`

`RpcHttpClient` SHALL advertise `Accept: application/vnd.webcompy.rpc-frame+bin, application/json`, sending WCPB frames only when request `params` carry binary buffers. The dispatcher SHALL decode both media types (`WcpbDecodeError` maps to `-32700`) and emit WCPB only when response buffers exist and `Accept` allows it; JSON-only clients SHALL receive `application/json`.

#### Scenario: [Contract] Binary unary and mixed batch calls use WCPB without breaking non-binary JSON calls

- **WHEN** `RpcHttpClient` executes a unary call or `batch(binary_call, scalar_call)` where at least one parameter or result contains `bytes`
- **THEN** the binary payload SHALL travel as `application/vnd.webcompy.rpc-frame+bin` and decode back to typed results
- **WHEN** `RpcHttpClient` executes a unary or batch call with zero binary buffers, or a generic JSON-only client calls a binary procedure with `Accept: application/json`
- **THEN** the dispatcher SHALL respond with `Content-Type: application/json` (Base64 fallback via `meta` for JSON-only clients)

## REMOVED Requirements

### Requirement: JSON-RPC 2.0 dispatcher

### Requirement: Procedure registration by annotated signature

### Requirement: Server-side typed decoding with mandatory allowlist

### Requirement: Metadata extension member

### Requirement: Typed browser client over FetchPort

### Requirement: The dispatcher shall support a WebSocket transport

### Requirement: Subscription procedures shall be registrable with a bounded replay buffer

### Requirement: The stream extension member shall select streamed responses

### Requirement: The HTTP dispatcher shall answer flagged streaming requests with an SSE stream

### Requirement: The HTTP client shall provide a typed stream call

### Requirement: The typed browser client shall support RPC middleware on HTTP transports

### Requirement: Transport headers shall be a merge point preserving Content-Type

### Requirement: Core RPC package shall provide transport-neutral envelope and dispatch helpers

### Requirement: Server RPC handlers SHALL resolve transport-normalized RpcRequestContext and RpcResponseMeta via DI

### Requirement: HTTP unary, batch, and SSE RPC dispatch SHALL execute inside per-request DI scopes with AsyncExitStack cleanup

### Requirement: Core RPC package SHALL provide the WCPB v1 binary sidecar codec with strict bounds validation

### Requirement: HTTP unary and batch RPC SHALL negotiate WCPB binary frames while preserving JSON backward compatibility
