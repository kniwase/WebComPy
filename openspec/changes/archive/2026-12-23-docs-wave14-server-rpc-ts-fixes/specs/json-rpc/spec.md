# Delta for json-rpc

## MODIFIED Requirements

### Requirement: The HTTP dispatcher shall answer flagged streaming requests with an SSE stream [REQ-JRPC-009]

- **Boundary**: `contract`

A flagged streaming request SHALL stream `item`/`done`/`error` events: `application/vnd.webcompy.rpc-stream+bin` length-prefixed WCPB chunks when `Accept` allows and either the element schema carries binary types or the request used WCPB, else `text/event-stream`, both `200` with `Cache-Control: no-store`. Pre-stream errors answer JSON; disconnect closes the generator.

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

### Requirement: The typed browser client shall support RPC middleware on HTTP transports [REQ-JRPC-011]

- **Boundary**: `api`

All HTTP client paths (`call`, `notify`, `batch`, and both SSE and WCPB binary streaming) SHALL invoke registered `RpcMiddleware` around dispatch. Middleware SHALL observe procedure name, typed params before encoding, mutable per-call headers, and result type; mutated values SHALL affect envelope encoding and request headers respectively.

#### Scenario: [API] Auth header middleware

- **WHEN** a middleware adds an `Authorization` header and a call is dispatched
- **THEN** the outgoing POST SHALL carry both the added header and `Content-Type: application/json`

### Requirement: Core RPC package shall provide transport-neutral envelope and dispatch helpers [REQ-JRPC-013]

- **Boundary**: `api`

Core `webcompy.rpc` internal dispatch and envelope modules (not re-exported in `webcompy.rpc.__all__`) SHALL provide transport-neutral envelope codecs and dispatch/stream helpers independent of `webcompy_server`. HTTP, WebSocket, and in-process callers share validation, allowlist decoding, sanitization, and cleanup; `webcompy_server.rpc` retains public `create_dispatcher_app` and `dispatch_payload`.

#### Scenario: [API] Dispatching JSON-RPC payloads without importing webcompy_server

- **WHEN** an internal or in-process runtime uses core `webcompy.rpc` dispatch helpers against a `ProcedureRegistry`
- **THEN** execution SHALL succeed without importing `webcompy_server` or Starlette
- **AND** envelope validation, strict parameter reconstruction, allowlist `meta` decoding, and `-32600`/`-32601`/`-32602`/`-32603` error mapping SHALL match server HTTP/WebSocket dispatch behavior

#### Scenario: [API] Shared stream execution preserves error and generator cleanup semantics

- **WHEN** a sync or async generator `StreamingProcedure` executes through the shared stream runner
- **THEN** items SHALL invoke the caller's item callback with encoded output, `RpcError` and unexpected exceptions SHALL be sanitized consistently before invoking the error callback, exhaustion SHALL invoke the completion callback, and cancellation or failure SHALL close the generator

#### Scenario: [API] Existing webcompy_server.rpc and client exports remain compatible

- **WHEN** existing code imports `create_dispatcher_app` or `dispatch_payload` from `webcompy_server.rpc`
- **THEN** all existing HTTP/SSE and WebSocket endpoints and existing import paths SHALL remain functional without breaking caller contracts
