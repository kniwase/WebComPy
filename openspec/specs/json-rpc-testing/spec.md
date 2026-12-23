# json-rpc-testing Specification

## Purpose

Verification specification for JSON-RPC requirements: each requirement traces exactly one `REQ-JRPC-*` requirement to deterministic, environment-independent pass criteria with exact wire bytes and error codes, without wall-clock thresholds.

## Requirements

### Requirement: JSON-RPC 2.0 dispatcher verification [TEST-JRPC-001]

- **Traces**: `REQ-JRPC-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; single call result envelope, unknown method -32601, invalid JSON -32700, envelope and batch errors -32600, notification empty response body
- **Pass-Criteria**: The traced behavior SHALL hold exactly: single calls SHALL return `{"jsonrpc": "2.0", "result": <value>, "id": <id>}`; unknown methods SHALL return error code `-32601`; invalid JSON SHALL return `-32700`; envelope failures and empty or all-notification batches SHALL return `-32600` or no body respectively; notifications SHALL execute with an empty response body.

#### Scenario: Traced requirement 001 holds

- **WHEN** the contract behavior for the JSON-RPC 2.0 dispatcher is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Procedure registration by annotated signature verification [TEST-JRPC-002]

- **Traces**: `REQ-JRPC-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; invalid binding rejection, structured RpcError passthrough, unexpected error sanitized to -32603
- **Pass-Criteria**: The traced behavior SHALL hold exactly: invalid bindings raise; unauthorized errors echo code, message, and data; other unhandled errors return `-32603` without detail.

#### Scenario: Traced requirement 002 holds

- **WHEN** the api behavior for procedure registration by annotated signature is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Server-side typed decoding with mandatory allowlist verification [TEST-JRPC-003]

- **Traces**: `REQ-JRPC-003`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; object-form typed params reconstruction, extra key rejection -32602, array-form params rejection -32602, unregistered type tag rejection without class resolution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: object-form `params` SHALL reconstruct the declared `params_type` instance; extra keys SHALL return error code `-32602`; array-form `params` SHALL return `-32602`; an unregistered type tag SHALL return `-32602` with no class import or resolution attempted.

#### Scenario: Traced requirement 003 holds

- **WHEN** the contract behavior for server-side typed decoding with mandatory allowlist is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Metadata extension member verification [TEST-JRPC-004]

- **Traces**: `REQ-JRPC-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bytes and Decimal metadata encoding and restore, meta-ignoring client standard JSON-RPC response
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a result containing `bytes` and `Decimal` SHALL serialize to pristine JSON with a `meta` path-to-type-tag map recording both types and SHALL restore to equal Python values on the framework client; a client ignoring `meta` SHALL receive a standard JSON-RPC result with members `jsonrpc`, `result`, and `id` only.

#### Scenario: Traced requirement 004 holds

- **WHEN** the contract behavior for metadata extension member is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Typed browser client over FetchPort verification [TEST-JRPC-005]

- **Traces**: `REQ-JRPC-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; batch and notify no-op outside SSR, SSR batch and notify transfer recording, removed module function ImportError, RPC error mapping to RpcError
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `batch`/`notify` are local no-ops outside SSR and record exactly one/none entries during SSR; removed module functions raise `ImportError`; errors raise matching `RpcError`.

#### Scenario: Traced requirement 005 holds

- **WHEN** the api behavior for typed browser client over FetchPort is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: The dispatcher shall support a WebSocket transport verification [TEST-JRPC-006]

- **Traces**: `REQ-JRPC-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; WebSocket text request response frames, array params -32602 on HTTP and WebSocket, binary response WCPB frame, connection close terminates subscriptions
- **Pass-Criteria**: The traced behavior SHALL hold exactly: text calls return exact frames, array params return `-32602` on both transports, binary responses are WCPB frames, and close terminates subscriptions.

#### Scenario: Traced requirement 006 holds

- **WHEN** the contract behavior for the dispatcher shall support a WebSocket transport is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Subscription procedures shall be registrable with a bounded replay buffer verification [TEST-JRPC-007]

- **Traces**: `REQ-JRPC-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default replay_size 256, bounded replay after last_cursor, evicted cursor resync_required without fabricated events
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a subscription SHALL default to `replay_size` `256`; rejoining with `last_cursor=10` against buffered cursors `8`–`30` SHALL deliver cursors `11`–`30` in order before live events; rejoining after eviction SHALL return `resync_required` with value `true` and SHALL deliver no fabricated events.

#### Scenario: Traced requirement 007 holds

- **WHEN** the contract behavior for subscription procedures shall be registrable with a bounded replay buffer is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: The stream extension member shall select streamed responses verification [TEST-JRPC-008]

- **Traces**: `REQ-JRPC-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; streaming target missing flag -32600, ordinary target with flag -32600, streaming batch entry isolation, streaming notification no execution or response
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a streaming target without `"stream": true` SHALL return error code `-32600`; an ordinary target with `"stream": true` SHALL return `-32600`; a streaming batch entry SHALL return `-32600` for that entry with sibling entries unaffected; a notification to a streaming target SHALL produce no execution and no response body.

#### Scenario: Traced requirement 008 holds

- **WHEN** the contract behavior for the stream extension member shall select streamed responses is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: The HTTP dispatcher shall answer flagged streaming requests with an SSE stream verification [TEST-JRPC-009]

- **Traces**: `REQ-JRPC-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; flagged SSE status headers and ordered events, binary stream negotiation with Accept and schema, mid-stream error frame without done
- **Pass-Criteria**: The traced behavior SHALL hold exactly: flagged streams return the stated status, headers, and ordered events; pre-iteration binary negotiation uses `application/vnd.webcompy.rpc-stream+bin` when `Accept` allows and element schema has binary types or request used WCPB; mid-stream raises emit one error frame and no done.

#### Scenario: Traced requirement 009 holds

- **WHEN** the contract behavior for the HTTP dispatcher shall answer flagged streaming requests with an SSE stream is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: The HTTP client shall provide a typed stream call verification [TEST-JRPC-010]

- **Traces**: `REQ-JRPC-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; unknown method fails before first item, SSE stream decoded item order, binary stream decoded item order via stream_bytes
- **Pass-Criteria**: The traced behavior SHALL hold exactly: unknown methods raise on first iteration with zero items; text and binary streams yield decoded instances in order via the stated port methods.

#### Scenario: Traced requirement 010 holds

- **WHEN** the api behavior for the HTTP client shall provide a typed stream call is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: The typed browser client shall support RPC middleware on HTTP transports verification [TEST-JRPC-011]

- **Traces**: `REQ-JRPC-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; middleware observation across call notify batch, middleware observation on SSE and WCPB streams, middleware Authorization header merge with JSON content type
- **Pass-Criteria**: The traced behavior SHALL hold exactly: middleware SHALL observe the procedure name, pre-encoding typed params, mutable headers, and result type on `call`, `notify`, `batch`, and both SSE and WCPB streaming paths; an added `Authorization` header SHALL appear verbatim on the outgoing POST alongside `Content-Type: application/json`.

#### Scenario: Traced requirement 011 holds

- **WHEN** the api behavior for the typed browser client shall support RPC middleware on HTTP transports is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Transport headers shall be a merge point preserving Content-Type verification [TEST-JRPC-012]

- **Traces**: `REQ-JRPC-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; JSON content-type forced for zero-buffer requests, WCPB content-type forced for binary requests, other middleware headers preserved
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `ctx.headers["Content-Type"] = "text/plain"` set by middleware, a zero-buffer request SHALL send `Content-Type: application/json` byte-for-byte and a WCPB request SHALL send `Content-Type: application/vnd.webcompy.rpc-frame+bin` byte-for-byte, with all other middleware headers preserved.

#### Scenario: Traced requirement 012 holds

- **WHEN** the contract behavior for transport headers shall be a merge point preserving Content-Type is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Core RPC package shall provide transport-neutral envelope and dispatch helpers verification [TEST-JRPC-013]

- **Traces**: `REQ-JRPC-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; transport-neutral dispatch without webcompy_server, envelope error code parity, cancellation closes generators, webcompy_server.rpc public imports remain functional
- **Pass-Criteria**: The traced behavior SHALL hold exactly: core internal dispatch/envelope helpers run single/batch/notify with `webcompy_server` absent and matching error codes; cancellation closes generators; `create_dispatcher_app` and `dispatch_payload` import from `webcompy_server.rpc` and serve.

#### Scenario: Traced requirement 013 holds

- **WHEN** the api behavior for core RPC package shall provide transport-neutral envelope and dispatch helpers is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Server RPC handlers SHALL resolve transport-normalized RpcRequestContext and RpcResponseMeta via DI verification [TEST-JRPC-014]

- **Traces**: `REQ-JRPC-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; normalized request context fields, immutable header mapping mutation raises, reserved response header mutation raises
- **Pass-Criteria**: The traced behavior SHALL hold exactly: normalized context fields equal the stated transport, headers, query, and state values; reserved header mutations raise the stated errors.

#### Scenario: Traced requirement 014 holds

- **WHEN** the api behavior for server RPC handlers SHALL resolve transport-normalized RpcRequestContext and RpcResponseMeta via DI is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: HTTP unary, batch, and SSE RPC dispatch SHALL execute inside per-request DI scopes with AsyncExitStack cleanup verification [TEST-JRPC-015]

- **Traces**: `REQ-JRPC-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; batch per-entry DI isolation with shared response meta, batch combined response headers, SSE disconnect cleanup order stack before scope
- **Pass-Criteria**: The traced behavior SHALL hold exactly: batch entry 2 SHALL observe entry 1's provided value as `None` while the combined response carries both `X-Batch-1: ok` and entry 2's `Set-Cookie`; on SSE disconnect the generator SHALL close and the `AsyncExitStack` SHALL close before scope disposal, with cleanup order stack-then-scope always.

#### Scenario: Traced requirement 015 holds

- **WHEN** the contract behavior for HTTP unary, batch, and SSE RPC dispatch SHALL execute inside per-request DI scopes with AsyncExitStack cleanup is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Core RPC package SHALL provide the WCPB v1 binary sidecar codec with strict bounds validation verification [TEST-JRPC-016]

- **Traces**: `REQ-JRPC-016`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; WCPB v1 frame header magic version flags, nested bytes round-trip, malformed bounds violations raise decode errors
- **Pass-Criteria**: The traced behavior SHALL hold exactly: encoded frames begin `57 43 50 42 01 00` within stated bounds, decode restores nested bytes exactly, and violations raise the stated decode errors.

#### Scenario: Traced requirement 016 holds

- **WHEN** the contract behavior for core RPC package SHALL provide the WCPB v1 binary sidecar codec with strict bounds validation is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: HTTP unary and batch RPC SHALL negotiate WCPB binary frames while preserving JSON backward compatibility verification [TEST-JRPC-017]

- **Traces**: `REQ-JRPC-017`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; binary accept negotiation with equal typed results, zero-buffer JSON path preserved, malformed WCPB frame -32700
- **Pass-Criteria**: The traced behavior SHALL hold exactly: binary negotiation sends the stated accept header and media type with equal typed results, JSON-only paths stay JSON, and malformed frames return `-32700`.

#### Scenario: Traced requirement 017 holds

- **WHEN** the contract behavior for HTTP unary and batch RPC SHALL negotiate WCPB binary frames while preserving JSON backward compatibility is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality
