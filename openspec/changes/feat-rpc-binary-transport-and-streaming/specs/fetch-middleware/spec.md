## MODIFIED Requirements

### Requirement: FetchMiddleware shall wrap fetch and stream with a next function

`FetchMiddleware` SHALL wrap `fetch`, `stream`, and `stream_bytes` on `FetchPort`, receiving a mutable `FetchRequest` (`url`, `method`, `headers`, `body`) and `next`. Calling `await next(request)` SHALL invoke the next middleware or concrete `FetchPort` and resolve to `Response` (for `fetch`), `FetchStream` (for `stream`), or `ByteFetchStream` (for `stream_bytes`, resolved at header-commit time before body bytes are consumed).

#### Scenario: Pass-through middleware

- **WHEN** a middleware calls `await next(request)` unchanged across `fetch`, `stream`, or `stream_bytes` and returns its result
- **THEN** the request reaches the inner layers and the `Response`, `FetchStream`, or `ByteFetchStream` is returned unmodified

#### Scenario: Request mutation before next

- **WHEN** a middleware mutates `request.headers` (e.g. adds `Authorization`) before calling `next(request)` on `fetch`, `stream`, or `stream_bytes`
- **THEN** the inner layers receive the mutated headers
