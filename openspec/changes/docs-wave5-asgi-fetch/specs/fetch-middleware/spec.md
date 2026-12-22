# Spec Delta

## ADDED Requirements

### Requirement: FetchMiddleware shall wrap fetch and stream with a next function [REQ-FETCHMW-001]

- **Boundary**: `api`

`FetchMiddleware` SHALL wrap `fetch`, `stream`, and `stream_bytes` on `FetchPort`, receiving a mutable `FetchRequest` (`url`, `method`, `headers`, `body`) and `next`. `await next(request)` SHALL invoke the next middleware or the inner port and resolve to `Response`, `FetchStream`, or `ByteFetchStream`.

#### Scenario: [API] Pass-through middleware

- **WHEN** a middleware awaits `next(request)` unchanged on `fetch`, `stream`, or `stream_bytes` and returns its result
- **THEN** the inner layers SHALL receive the request and the `Response`, `FetchStream`, or `ByteFetchStream` SHALL be returned unmodified

#### Scenario: [API] Request mutation before next

- **WHEN** a middleware mutates `request.headers` (e.g. adds `Authorization`) or passes a replacement `FetchRequest` before calling `next(request)`
- **THEN** the inner layers SHALL receive the mutated headers or replacement request

### Requirement: Interception shall short-circuit via next without losing downstream processing [REQ-FETCHMW-002]

- **Boundary**: `api`

A middleware SHALL be able to intercept by returning a result without calling `next`. It MAY call `next(request, response=synthetic_response)` (a `FetchStream` or `ByteFetchStream` on the streaming path) to skip inner middlewares and the inner port while the supplied object returns through outer middlewares as the operation result.

#### Scenario: [API] Interceptor returns a synthetic response

- **WHEN** a middleware matches a URL pattern and returns a constructed `Response` without calling `next`
- **THEN** no network request SHALL be issued and the caller SHALL receive the synthetic response

#### Scenario: [API] Short-circuit via next(response=...)

- **WHEN** a middleware calls `next(request, response=Response(text="{}"))`
- **THEN** inner middlewares and the inner port `fetch` SHALL NOT be invoked and the synthetic response SHALL return through outer middlewares

### Requirement: Chain order shall place middlewares[0] outermost [REQ-FETCHMW-003]

- **Boundary**: `api`

Registered middlewares SHALL compose with `middlewares[0]` outermost — first to observe the request and last to observe the result — around the inner port. Registration order SHALL govern regardless of source (registry, plugin hook, `add_fetch_middleware`), and a registration after wrapper installation SHALL apply from the next request.

#### Scenario: [API] Declaration order equals execution order

- **WHEN** middlewares `[a, b, c]` are registered
- **THEN** the request SHALL pass through `a`, `b`, `c`, then the inner port, and the result SHALL return through `c`, `b`, `a`

### Requirement: Registries shall provide additive registration via DI [REQ-FETCHMW-004]

- **Boundary**: `api`

`FETCH_MIDDLEWARE_KEY` SHALL resolve to a fresh, empty registry per render context, exposing append-style `use(middleware)` and a read-only ordered `middlewares` snapshot; additions SHALL use `use`, not replacement DI `provide` values. `add_fetch_middleware(mw)` SHALL delegate to the active registry and SHALL raise `RuntimeError` when no registry is active.

#### Scenario: [API] Additions from multiple sources accumulate

- **WHEN** a plugin hook registers middleware `a` and application code later calls the registry `use(b)`
- **THEN** the chain SHALL contain `a` then `b` in registration order

#### Scenario: [API] Fresh registry per render context

- **WHEN** a new render context is created (SSR request or browser boot)
- **THEN** its registry SHALL start empty unless populated during that context's initialization

### Requirement: Plugin hooks shall aggregate middleware in declaration order [REQ-FETCHMW-005]

- **Boundary**: `api`

`WebComPyPlugin.get_fetch_middlewares()` SHALL return a list of middlewares, defaulting to empty. During render-context initialization — after plugin providers and `on_render_context_init` hooks — `PluginManager` SHALL register each plugin's middlewares on the context registry in `AppConfig.plugins` declaration order, preserving list order within a plugin.

#### Scenario: [API] Plugin-provided interceptor participates in ordering

- **WHEN** two plugins each declare fetch middlewares and are listed as `[first, second]`
- **THEN** `first`'s middlewares SHALL be registered before `second`'s and SHALL sit outermost relative to them

### Requirement: Streaming middleware shall resolve at header-commit time [REQ-FETCHMW-006]

- **Boundary**: `contract`

On `stream` and `stream_bytes`, `next` SHALL resolve with status and headers committed before any body chunk is consumed, so middleware MAY inspect `status_code`, `headers`, and `ok` before iteration. A synthetic stream passed via `next(response=...)` SHALL resolve identically, and chunk consumers SHALL receive its chunks indistinguishably from port-produced streams.

#### Scenario: [Contract] Header inspection before body consumption

- **WHEN** a middleware awaits `next(request)` on a streaming request
- **THEN** the returned stream SHALL expose `status_code`, `headers`, and `ok` immediately, with iteration deferred until the caller consumes it

### Requirement: The wrapper shall delegate port internals to the innermost port [REQ-FETCHMW-007]

- **Boundary**: `contract`

The middleware wrapper SHALL delegate `populate_from_transfer`, `get_transfer_data`, `clear_cache`, `close`, `is_self_site_url`, and `noop` to the inner port; absent optional delegates SHALL yield no-op/`{}`/`False`/`None` as applicable. Hydration seeding, transfer collection, blocked-path guards, and streaming degradation SHALL behave identically with and without middleware.

#### Scenario: [Contract] Hydration cache survives middleware

- **WHEN** a hydration payload seeds responses via `populate_from_transfer` on the wrapped port
- **THEN** subsequent matching fetches SHALL hit the seeded cache through the chain

#### Scenario: [Contract] Blocked-path guard not bypassed

- **WHEN** middleware passes a blocked self-site page route through `next`
- **THEN** the inner server port SHALL still apply its blocked-path guard

## REMOVED Requirements

### Requirement: FetchMiddleware shall wrap fetch and stream with a next function
**Reason**: Replaced by refreshed `REQ-FETCHMW-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FETCHMW-001` in ADDED Requirements above.

### Requirement: Interception shall short-circuit via next without losing downstream processing
**Reason**: Replaced by refreshed `REQ-FETCHMW-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FETCHMW-002` in ADDED Requirements above.

### Requirement: Chain order shall place middlewares[0] outermost
**Reason**: Replaced by refreshed `REQ-FETCHMW-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FETCHMW-003` in ADDED Requirements above.

### Requirement: Registries shall provide additive registration via DI
**Reason**: Replaced by refreshed `REQ-FETCHMW-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FETCHMW-004` in ADDED Requirements above.

### Requirement: Plugin hooks shall aggregate middleware in declaration order
**Reason**: Replaced by refreshed `REQ-FETCHMW-005` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FETCHMW-005` in ADDED Requirements above.

### Requirement: Streaming middleware shall resolve at header-commit time
**Reason**: Replaced by refreshed `REQ-FETCHMW-006` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FETCHMW-006` in ADDED Requirements above.

### Requirement: The wrapper shall delegate port internals to the innermost port
**Reason**: Replaced by refreshed `REQ-FETCHMW-007` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FETCHMW-007` in ADDED Requirements above.
