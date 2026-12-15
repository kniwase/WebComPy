## ADDED Requirements

### Requirement: Server RPC execution SHALL provide hierarchical server, connection, and per-call DI scopes

`webcompy_server` SHALL own an ASGI-app `server_scope: DIScope` without mutating module globals, creating child scopes for HTTP unary/SSE requests, request + per-entry scopes for HTTP batches, and connection + per-operation scopes for WebSocket calls, streams, and subscriptions. Each per-operation `DIScope` SHALL provide `contextlib.AsyncExitStack`, await `stack.aclose()` while active upon completion, error, or cancellation, and call `scope.dispose()` leaving zero retained child scopes.

#### Scenario: Concurrent server RPC requests isolate per-call DI state and release child scopes

- **WHEN** two concurrent server RPC calls execute against the same ASGI application providing a shared service on `server_scope` and each call provides a distinct value under `RequestUserKey` and pushes an async cleanup callback onto `inject(contextlib.AsyncExitStack)`
- **THEN** each call SHALL resolve the shared service from `server_scope` and its own isolated `RequestUserKey` value
- **AND** after both calls complete, both async cleanup callbacks SHALL have awaited and `server_scope` SHALL retain zero disposed child scopes
