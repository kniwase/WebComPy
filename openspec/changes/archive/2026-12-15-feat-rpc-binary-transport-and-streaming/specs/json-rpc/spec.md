## MODIFIED Requirements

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

### Requirement: Transport headers shall be a merge point preserving Content-Type

Per-call headers contributed by client `RpcMiddleware` SHALL be merged onto the transport headers at the HTTP boundary while forcing `Content-Type` back to the transport-selected wire media type (`application/json` when zero binary buffers are sent, or `application/vnd.webcompy.rpc-frame+bin` when WCPB binary buffers are sent).

#### Scenario: Content-Type cannot be clobbered

- **WHEN** middleware sets `ctx.headers["Content-Type"] = "text/plain"` on a non-binary or binary RPC call
- **THEN** the outgoing request SHALL still send `Content-Type: application/json` (for zero-buffer payloads) or `Content-Type: application/vnd.webcompy.rpc-frame+bin` (for WCPB binary payloads)

## ADDED Requirements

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
