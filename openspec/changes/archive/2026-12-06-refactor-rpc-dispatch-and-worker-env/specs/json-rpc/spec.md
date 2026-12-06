# Spec Delta

## ADDED Requirements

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
