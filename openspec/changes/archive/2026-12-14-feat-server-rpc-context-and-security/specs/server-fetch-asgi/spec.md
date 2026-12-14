## ADDED Requirements

### Requirement: ServerFetchPort SHALL forward SSR request Cookie and Authorization headers strictly to self-site URLs

When an SSR request creates a `ServerRenderContext` with incoming `Cookie` or `Authorization` headers, `ServerFetchPort._clone_for_context` SHALL bind them as per-context forwarded headers. `ServerFetchPort.fetch(url, headers=...)` SHALL attach forwarded headers only when `is_self_site_url(url)` is `True` (caller/middleware headers taking case-insensitive precedence), SHALL NEVER send them to external URLs, and SHALL isolate cached responses per `ServerRenderContext`.

#### Scenario: Authenticated self-site RPC call during SSR receives incoming Cookie and Authorization headers

- **WHEN** an SSR page request arrives with `Cookie: sid=user-1` and `Authorization: Bearer tok-1` and a component invokes a self-site `RpcHttpClient` procedure during SSR
- **THEN** the in-process ASGI RPC dispatcher SHALL receive `sid=user-1` and `Bearer tok-1` on `inject(RpcRequestContext)` without leaking either header to another concurrent SSR request

#### Scenario: Forwarded SSR credentials are never sent to external URLs

- **WHEN** a component rendered during the same authenticated SSR request calls `FetchPort.fetch("https://api.example.com/public")` without explicit auth headers
- **THEN** the outgoing external HTTP request SHALL NOT carry the SSR page request's `Cookie` or `Authorization` headers
