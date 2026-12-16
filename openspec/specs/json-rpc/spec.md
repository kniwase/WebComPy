# JSON-RPC

## Purpose

Provide a JSON-RPC 2.0 procedure-call layer for WebComPy applications. Procedures are plain Python functions registered by name on the app; the browser client calls them with typed arguments and results over `FetchPort`, with in-process dispatch and hydration baking during SSR/SSG. A strict allowlist guards server-side decoding of client-controlled typed payloads.

## Requirements

### Requirement: JSON-RPC 2.0 dispatcher

The framework SHALL provide a JSON-RPC 2.0 dispatcher as an ASGI endpoint, mounted by default at `/_webcompy-rpc` through the same mount mechanism as user-provided ASGI apps (and registrable at a custom path). The dispatcher insertion is framework-internal and SHALL NOT be subject to the user-mount collision validation defined by the `cli` capability. The dispatcher SHALL implement the JSON-RPC 2.0 specification: the `jsonrpc: "2.0"` member, `method`, optional `params` (by-position array or by-name object), `id`, single and batch requests, notifications (requests without `id`, producing no response body), and the standard error codes `-32700`, `-32600`, `-32601`, `-32602`, `-32603`. When no RPC contracts are bound, the endpoint SHALL NOT be added to the route table.

#### Scenario: Single call
- **WHEN** a client POSTs `{"jsonrpc": "2.0", "method": "get_user", "params": {"id": 1}, "id": 1}` with a bound `get_user` procedure
- **THEN** the dispatcher SHALL invoke the procedure and respond with `{"jsonrpc": "2.0", "result": <value>, "id": 1}`

#### Scenario: Positional params relying on defaults
- **WHEN** a client POSTs `{"jsonrpc": "2.0", "method": "add", "params": [5], "id": 1}` for a bound contract procedure
- **THEN** the dispatcher SHALL answer `-32602` (contract procedures take a single object parameter; positional array params do not map to parameters or defaults)

#### Scenario: Object params relying on dataclass defaults
- **WHEN** a client POSTs `{"jsonrpc": "2.0", "method": "add", "params": {"a": 5}, "id": 1}` for a bound procedure with signature `def _add(p: AddParams)` where `AddParams` declares `b: int = 0`
- **THEN** the dispatcher SHALL reconstruct `AddParams(a=5, b=0)` and invoke the procedure with it
- **AND** the response SHALL be `{"jsonrpc": "2.0", "result": 5, "id": 1}`

#### Scenario: Batch call
- **WHEN** a client POSTs an array of valid request objects
- **THEN** the dispatcher SHALL process each entry independently and SHALL return an array of per-entry responses (excluding notifications)

#### Scenario: Notification
- **WHEN** a client sends a request object without an `id`
- **THEN** the procedure SHALL execute and no response body SHALL be returned for that entry

#### Scenario: Unknown method
- **WHEN** a client calls an unbound method name
- **THEN** the response SHALL be a JSON-RPC error with code `-32601`

#### Scenario: Malformed request
- **WHEN** a client POSTs invalid JSON or an object failing envelope validation
- **THEN** the response SHALL use error code `-32700` or `-32600` respectively

#### Scenario: Batch containing only notifications
- **WHEN** a client POSTs a batch array whose entries are all notifications
- **THEN** the procedures SHALL execute
- **AND** the server SHALL return no response body at all (NOT even an empty array), per JSON-RPC 2.0

#### Scenario: Empty batch array
- **WHEN** a client POSTs an empty JSON array as the batch
- **THEN** the response SHALL be a JSON-RPC error with code `-32600`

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

### Requirement: Server-side typed decoding with mandatory allowlist

Contract-bound procedures and subscriptions take exactly one parameter, whose schema is the contract's `params_type` (a dataclass). The dispatcher SHALL decode object-form `params` by treating the params object itself as the parameter value: `from_json(params_type, params, strict=True)`. Array-form `params` SHALL answer `-32602` for contract-bound procedures (there are no positional arguments to map). The dispatcher SHALL decode using schemas derived from the implementation's annotations — never from request content. Type restoration from request `meta` SHALL be limited to the closed set of built-in type tags plus types explicitly registered through an allowlist registration API. The dispatcher SHALL NOT import or resolve classes from client-controlled names under any circumstances.

#### Scenario: Typed params reconstruction
- **WHEN** a procedure bound to `def f(p: User) -> ...` is called with `params: {"name": "ann", ...}` (the `User` object form)
- **THEN** the procedure SHALL receive a reconstructed `User` instance
- **AND** extra keys in the payload SHALL be rejected with error `-32602` (strict decoding)

#### Scenario: Array-form params are rejected for contract procedures
- **WHEN** a contract-bound procedure is called with array-form `params`
- **THEN** the dispatcher SHALL respond with error `-32602`

#### Scenario: Unregistered type tag rejected
- **WHEN** request metadata references a type tag outside the closed set and not in the allowlist registry
- **THEN** the dispatcher SHALL respond with error `-32602` and SHALL NOT attempt class resolution

### Requirement: Metadata extension member
Requests and responses MAY carry a `meta` member alongside `params`/`result` containing transfer metadata in the `typed-response` wire format (path→type-tag map). The extension SHALL NOT alter standard JSON-RPC members, and peers ignoring `meta` SHALL interoperate normally. Result encoding SHALL use `encode_with_meta` semantics for non-JSON-native values.

#### Scenario: Typed result with metadata
- **WHEN** a procedure returns a dataclass containing `bytes` and `Decimal` fields
- **THEN** the response `result` SHALL contain pristine JSON and `meta` SHALL record those types
- **AND** the framework client SHALL restore the original Python types

#### Scenario: Generic client interoperability
- **WHEN** a non-WebComPy JSON-RPC client calls a procedure with plain JSON params and ignores `meta`
- **THEN** the call SHALL succeed per the JSON-RPC 2.0 specification

### Requirement: Typed browser client over FetchPort

The framework SHALL provide a typed HTTP client for JSON-RPC via the `RpcHttpClient` transport defined in the `rpc-contracts` capability; RPC calls SHALL be issued through `Procedure` contracts (`await add(http_client, params)`) via `RpcCall`, streaming calls through `StreamingProcedure` contracts, multiple `Procedure` calls in one round-trip via `batch(*calls: RpcCall, return_exceptions=False)` (importable from `webcompy.rpc`; HTTP array POST and WebSocket array frame per the `rpc-contracts` capability, reusing the existing batch wire; `batch()` with 0 calls is a no-op returning `()` with no I/O and no transfer entry), and fire-and-forget notifications via `notify(*calls: RpcCall)` (importable from `webcompy.rpc`; HTTP array POST and WebSocket array frame of id-less envelopes reusing the existing batch wire; `notify()` with 0 calls is a no-op returning `None` with no I/O and no transfer entry). The module-level `rpc.call`, `rpc.notify`, and `rpc.stream` functions SHALL NOT exist as public API (the `batch`/`notify` names exist only as the typed `batch(*RpcCall)`/`notify(*RpcCall)` helpers). During SSR/SSG, calls and batch arrays SHALL dispatch self-site in-process via ASGI transport and results SHALL be recorded in the hydration transfer cache (bake) as a single array entry, with the `transfer=False` opt-out applying as for other self-site fetches; `notify` SHALL dispatch in-process but SHALL NOT be baked (HTTP `204` / no-frame produces no transfer entry). JSON-RPC error responses SHALL raise a dedicated `RpcError` carrying `code`, `message`, and `data`. Result decoding SHALL apply `from_json` with response `meta`.

#### Scenario: RPC during SSR is baked

- **WHEN** a component performs a contract-based RPC call during SSR against the same app's dispatcher
- **THEN** no network I/O SHALL occur
- **AND** the response SHALL be recorded in the hydration transfer cache so the browser replays it without re-calling

#### Scenario: Batch during SSR is baked as an array

- **WHEN** a component performs `await batch(add(http_client, p1), add(http_client, p2))` during SSR
- **THEN** no network I/O SHALL occur
- **AND** the single array POST SHALL be recorded in the hydration transfer cache so the browser replays it without re-calling

#### Scenario: Notify during SSR is not baked

- **WHEN** a component performs `await notify(add(http_client, p1))` during SSR
- **THEN** no network I/O SHALL occur
- **AND** no transfer entry SHALL be recorded (HTTP `204` / no-frame)

#### Scenario: Empty batch is a no-op

- **WHEN** `await batch()` with no calls is evaluated during SSR or in the browser
- **THEN** no I/O SHALL occur and `()` SHALL be returned with no transfer entry

#### Scenario: Empty notify is a no-op

- **WHEN** `await notify()` with no calls is evaluated during SSR or in the browser
- **THEN** no I/O SHALL occur and `None` SHALL be returned with no transfer entry

#### Scenario: Error mapping

- **WHEN** the dispatcher returns a JSON-RPC error
- **THEN** the client SHALL raise `RpcError` with the error's code, message, and data

#### Scenario: No module-level call/stream functions

- **WHEN** a module attempts to import `call`, `notify`, or `stream` from `webcompy.rpc`
- **THEN** the import SHALL fail (the names are not exported)
- **AND** `batch` SHALL be importable as `batch(*calls: RpcCall, return_exceptions=False)` and `notify` SHALL be importable as `notify(*calls: RpcCall)`

### Requirement: The dispatcher shall support a WebSocket transport

The dispatcher's core logic (envelope validation, batch handling, procedure invocation, error mapping, `meta` handling) SHALL be transport-neutral, shared by the HTTP endpoint and a WebSocket endpoint, with the contract-bound single object param rule per the `rpc-contracts` capability (array-form `params` SHALL answer `-32602`). The framework SHALL provide a Starlette WebSocket endpoint mounted through the same mount mechanism as the HTTP dispatcher, which SHALL feed each incoming text frame or `WCPB` v1 binary frame through the shared dispatch logic and SHALL write each response back as a UTF-8 JSON text frame when zero binary buffers are extracted and as a `WCPB` v1 binary frame when one or more binary buffers exist. The HTTP POST behavior SHALL remain backwards-compatible for JSON clients alongside opt-in WCPB content negotiation. The WebSocket endpoint SHALL additionally support server→client notification frames for subscription streams and SHALL clean up all per-connection subscription state when the socket closes.

#### Scenario: WebSocket single call

- **WHEN** a client sends a scalar call `{"jsonrpc": "2.0", "method": "add", "params": {"a": 1, "b": 2}, "id": 1}` as a text frame for a bound contract procedure
- **THEN** the endpoint SHALL respond with `{"jsonrpc": "2.0", "result": 3, "id": 1}` as a text frame (and with a `WCPB` v1 binary frame when binary buffers are present)

#### Scenario: WebSocket array params are rejected

- **WHEN** a client sends `{"jsonrpc": "2.0", "method": "add", "params": [1, 2], "id": 1}` for a contract-bound procedure over WebSocket
- **THEN** the endpoint SHALL respond with error `-32602`

#### Scenario: Shared semantics with HTTP

- **WHEN** the same contract-bound procedure is invoked over HTTP POST and over WebSocket with object-form params
- **THEN** envelope validation, decoding, and error mapping SHALL behave identically

#### Scenario: Connection close cleans up subscriptions

- **WHEN** a socket with active subscription streams closes
- **THEN** the server SHALL terminate those streams and release their per-connection state

### Requirement: Subscription procedures shall be registrable with a bounded replay buffer

Subscriptions SHALL register via `ProcedureRegistry.bind` with a `Subscription` contract. Per stream key (method, params, and partition/connection token per `rpc-websocket`), the dispatcher SHALL assign monotonic `cursor`s, forward notification frames, keep a bounded replay buffer (`replay_size`, default 256), replay cursors greater than `last_cursor` on rejoin, and answer `resync_required` when `last_cursor` is older than the oldest buffered cursor minus one.

#### Scenario: Rejoin within the buffer replays missed events

- **WHEN** a subscriber rejoins with `last_cursor=10` and the buffer holds cursors `8`–`30`
- **THEN** the server SHALL deliver cursors `11`–`30` before resuming live events

#### Scenario: Rejoin beyond the buffer requires resync

- **WHEN** a subscriber rejoins with a cursor older than the buffer's replayable range (at least one missed event has been evicted)
- **THEN** the server SHALL answer `resync_required` and SHALL NOT fabricate or silently skip events

### Requirement: The stream extension member shall select streamed responses

Requests MAY carry a `"stream": true` member alongside the standard JSON-RPC members. A single request with `"stream": true` targeting a streaming procedure SHALL produce a streamed response; a single request WITHOUT the member targeting a streaming procedure SHALL answer error `-32600` with a message indicating a stream request is required; a request WITH the member targeting a non-streaming procedure SHALL answer error `-32600` with a message indicating the method is not a streaming procedure. In a batch request, any entry targeting a streaming procedure SHALL answer `-32600` for that entry (streaming in batches is unsupported). Notifications (no `id`) targeting streaming procedures SHALL NOT execute. The member SHALL NOT alter the handling of ordinary procedures.

#### Scenario: Streaming procedure called without the member errors
- **WHEN** a client calls a streaming procedure without `"stream": true`
- **THEN** the response SHALL be a JSON-RPC error with code `-32600`

#### Scenario: Ordinary procedure called with the member errors
- **WHEN** a client calls an ordinary procedure with `"stream": true`
- **THEN** the response SHALL be a JSON-RPC error with code `-32600`

#### Scenario: Streaming entry in a batch errors per entry
- **WHEN** a batch contains a streaming procedure call (with or without the member)
- **THEN** that entry's response SHALL be a JSON-RPC error with code `-32600`
- **AND** other entries SHALL be processed normally

#### Scenario: Notification to a streaming procedure does not execute
- **WHEN** a notification (no `id`) targets a streaming procedure
- **THEN** the procedure SHALL NOT execute and no response SHALL be produced

### Requirement: The HTTP dispatcher shall answer flagged streaming requests with an SSE stream

For a single `"stream": true` request targeting a `StreamingProcedure`, the HTTP dispatcher SHALL stream `200` `Cache-Control: no-store` responses as `application/vnd.webcompy.rpc-stream+bin` (`[4B frame_len][WCPB v1 frame]` chunks) when `Accept` includes `application/vnd.webcompy.rpc-stream+bin` and the request or element schema uses binary buffers, and as `text/event-stream` (`item`, `done`, `error`) otherwise. Pre-stream errors SHALL answer `application/json`, and disconnect SHALL close the generator.

#### Scenario: Successful stream emits items then done

- **WHEN** a flagged request targets a non-binary streaming procedure yielding two elements
- **THEN** the response SHALL be `text/event-stream` and SHALL emit two `item` events followed by one `done` event

#### Scenario: Binary streaming procedure emits length-prefixed WCPB frames when negotiated

- **WHEN** a flagged request carrying `Accept: application/vnd.webcompy.rpc-stream+bin, application/json` targets a `StreamingProcedure` whose element type contains `bytes` or `bytearray` and yields two chunks
- **THEN** the response SHALL have `Content-Type: application/vnd.webcompy.rpc-stream+bin` and emit two length-prefixed WCPB `"item"` frames carrying raw binary sidecars (without Base64) followed by one `"done"` WCPB frame

#### Scenario: Mid-stream exception emits error event

- **WHEN** the generator raises after yielding one element (on either `text/event-stream` or `application/vnd.webcompy.rpc-stream+bin`)
- **THEN** the stream SHALL emit the already-produced item frame followed by an error frame carrying the failure details
- **AND** no completion frame SHALL follow

#### Scenario: Invalid params still answer JSON

- **WHEN** a flagged request targets a streaming procedure with invalid params
- **THEN** the response SHALL be `application/json` with a JSON-RPC error body (no SSE or WCPB stream)

#### Scenario: Client disconnect stops the generator

- **WHEN** the client disconnects while the stream is active
- **THEN** the dispatcher SHALL stop iterating the generator and SHALL close it

### Requirement: The HTTP client shall provide a typed stream call

`RpcHttpClient.stream` (invoked via `StreamingProcedure` contracts; no module-level `rpc.stream`) SHALL post a `"stream": true` envelope using `FetchPort.stream_bytes` (`Accept: application/vnd.webcompy.rpc-stream+bin, application/json` and `WcpbStreamDecoder`) when the element schema or request `params` carries binary buffers, and `FetchPort.stream` (`text/event-stream`) otherwise. JSON error responses SHALL fail the returned `RpcStream` with `RpcError` before iteration yields any item.

#### Scenario: JSON-RPC error answered as JSON raises before iteration

- **WHEN** a streaming contract targets an unknown method and the dispatcher responds with a JSON-RPC error body
- **THEN** iterating the returned `RpcStream` SHALL raise `RpcError` (the stream SHALL be failed before any item is delivered)

#### Scenario: SSE stream yields typed items

- **WHEN** `it = produce(http_client, ProduceParams(2))` for a bound non-binary streaming procedure is consumed
- **THEN** `RpcHttpClient.stream` SHALL use `FetchPort.stream` and iteration SHALL yield the decoded `Item` instances and then finish

#### Scenario: Binary WCPB stream yields typed binary chunks via stream_bytes

- **WHEN** `it = export_chunks(http_client, ExportParams("orders"))` for a `StreamingProcedure` whose element dataclass contains `bytes` is consumed
- **THEN** `RpcHttpClient.stream` SHALL use `FetchPort.stream_bytes`, decode length-prefixed WCPB frames without Base64, yield reconstructed element instances, and finish cleanly

### Requirement: The typed browser client shall support RPC middleware on HTTP transports

The HTTP JSON-RPC client paths (`call`, `notify`, `batch`, SSE streaming) SHALL invoke registered `RpcMiddleware` around dispatch. Middleware SHALL observe procedure name, typed params before encoding, mutable per-call headers, and result type; mutated values SHALL affect envelope encoding and request headers respectively.

#### Scenario: Auth header middleware

- **WHEN** a middleware adds an `Authorization` header and a call is dispatched
- **THEN** the outgoing POST carries both the added header and `Content-Type: application/json`

### Requirement: Transport headers shall be a merge point preserving Content-Type

Per-call headers contributed by client `RpcMiddleware` SHALL be merged onto the transport headers at the HTTP boundary while forcing `Content-Type` back to the transport-selected wire media type (`application/json` when zero binary buffers are sent, or `application/vnd.webcompy.rpc-frame+bin` when WCPB binary buffers are sent).

#### Scenario: Content-Type cannot be clobbered

- **WHEN** middleware sets `ctx.headers["Content-Type"] = "text/plain"` on a non-binary or binary RPC call
- **THEN** the outgoing request SHALL still send `Content-Type: application/json` (for zero-buffer payloads) or `Content-Type: application/vnd.webcompy.rpc-frame+bin` (for WCPB binary payloads)

### Requirement: Core RPC package shall provide transport-neutral envelope and dispatch helpers

`webcompy.rpc` SHALL provide transport-neutral JSON-RPC envelope codecs and dispatch/stream-execution helpers with zero `webcompy-server` or Starlette dependencies. HTTP, WebSocket, and worker callers SHALL share identical JSON-RPC 2.0 validation, `meta` allowlist decoding, error sanitization, and generator `aclose()` cleanup semantics while `webcompy_server.rpc` retains full backward compatibility.

#### Scenario: Dispatching JSON-RPC payloads without importing webcompy_server
- **WHEN** a browser or in-process runtime imports core RPC dispatch helpers from `webcompy.rpc` and dispatches single, batch, or notification payloads against a `ProcedureRegistry`
- **THEN** execution SHALL succeed without importing `webcompy_server` or Starlette
- **AND** envelope validation, strict parameter reconstruction, allowlist `meta` decoding, and `-32600`/`-32601`/`-32602`/`-32603` error mapping SHALL match server HTTP/WebSocket dispatch behavior

#### Scenario: Shared stream execution preserves error and generator cleanup semantics
- **WHEN** a sync or async generator `StreamingProcedure` executes through the shared stream runner
- **THEN** items SHALL invoke the caller's item callback with encoded output, `RpcError` and unexpected exceptions SHALL be sanitized consistently before invoking the error callback, exhaustion SHALL invoke the completion callback, and cancellation or failure SHALL close the generator via `aclose()`

#### Scenario: Existing webcompy_server.rpc and client exports remain compatible
- **WHEN** existing code imports `create_dispatcher_app` or `dispatch_payload` from `webcompy_server.rpc` or helper utilities from `webcompy_server.rpc._dispatcher`
- **THEN** all existing HTTP/SSE and WebSocket endpoints and existing import paths SHALL remain functional without breaking caller contracts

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

### Requirement: Core RPC package SHALL provide the WCPB v1 binary sidecar codec with strict bounds validation

`webcompy.rpc._binary_codec` SHALL implement `encode_wcpb`, `decode_wcpb`, `encode_wcpb_stream_chunk`, `WcpbStreamDecoder`, and `WcpbDecodeError` over `[4B b"WCPB"][1B v=1][1B flags=0][4B json_len][JSON {"rpc","bin"}][4B buf_count][Repeated: 4B buf_len + bytes]`, failing closed with `WcpbDecodeError` on bad magic, version, non-zero flags, oversized fields, truncated/trailing bytes, or invalid pointers. `webcompy.rpc` SHALL publicly re-export `WCPB_FRAME_MEDIA_TYPE`, `WCPB_STREAM_MEDIA_TYPE`, `WcpbDecodeError`, `encode_wcpb`, and `decode_wcpb`.

#### Scenario: Nested binary leaves round-trip zero-Base64 while preserving bytes and bytearray types

- **WHEN** a JSON-RPC payload containing nested `bytes`, `bytearray`, and `memoryview` fields inside dataclasses, lists, and dicts is encoded via `encode_wcpb` and decoded via `decode_wcpb`
- **THEN** binary buffers SHALL appear raw in the trailing WCPB buffer section (never Base64-encoded in JSON) and `decode_wcpb` SHALL restore exact `bytes` and `bytearray` values at their RFC 6901 paths

#### Scenario: Malformed, truncated, non-zero-flag, or oversized WCPB frames fail closed

- **WHEN** `decode_wcpb` receives wrong magic bytes, `version != 1`, `flags != 0`, `json_len` or `buf_count` exceeding configured maxima, truncated buffer data, trailing bytes, or an out-of-range buffer index
- **THEN** `decode_wcpb` SHALL raise `WcpbDecodeError` before allocating unbounded buffers or executing class resolution

### Requirement: HTTP unary and batch RPC SHALL negotiate WCPB binary frames while preserving JSON backward compatibility

`RpcHttpClient` (`call`, `notify`, `batch`) SHALL advertise `Accept: application/vnd.webcompy.rpc-frame+bin, application/json`, sending `application/vnd.webcompy.rpc-frame+bin` only when request `params` extract binary buffers and `application/json` otherwise. `_DispatcherASGIApp` SHALL decode both media types (`WcpbDecodeError` → `-32700`) and emit `application/vnd.webcompy.rpc-frame+bin` only when response buffers exist and `Accept` allows WCPB.

#### Scenario: Binary unary and mixed batch calls use WCPB without breaking non-binary JSON calls

- **WHEN** `RpcHttpClient` executes a unary call or `batch(binary_call, scalar_call)` where at least one parameter or result contains `bytes`
- **THEN** the binary payload SHALL travel as `application/vnd.webcompy.rpc-frame+bin` and decode back to typed results
- **WHEN** `RpcHttpClient` executes a unary or batch call with zero binary buffers, or a generic JSON-only client calls a binary procedure with `Accept: application/json`
- **THEN** `_DispatcherASGIApp` SHALL respond with `Content-Type: application/json` (using `encode_with_meta` Base64 fallback for JSON-only clients)
