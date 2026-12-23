# Delta for ssg-via-ssr-testing

## MODIFIED Requirements

### Requirement: async HTML handler verification [TEST-SSG-003]

- **Traces**: `REQ-SSG-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a history-mode request renders through the awaiting handler inside a DI scope with the path set; a hash-mode request with cached HTML and no `Cookie`/`Authorization` headers returns the cached HTML without per-request rendering, while forwarded `Cookie`/`Authorization` headers trigger dynamic async rendering.

#### Scenario: Traced requirement 003 holds

- **WHEN** history-mode and hash-mode requests (with and without `Cookie`/`Authorization` headers) are dispatched through the ASGI app
- **THEN** the history response HTML, cached hash HTML, and dynamic forwarded-header response SHALL equal the expected strings exactly

### Requirement: synchronous app creation and hash pre-render verification [TEST-SSG-007]

- **Traces**: `REQ-SSG-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: creation returns synchronously without awaiting rendering, exposing ASGI app, HTML generator, hash cache, and artifacts; hash pre-rendering populates the cache and propagates raising errors before server start; `run_server()` calls `create_asgi_app()` in prod mode and passes `factory=True, reload=True` to `uvicorn.run()` in importable dev mode.

#### Scenario: Traced requirement 007 holds

- **WHEN** hash/history apps are created synchronously, hash pre-rendering runs (including a raising case), and `run_server` runs in prod and dev modes with a recording server runner
- **THEN** exposed fields, cache contents, factory-mode dev invocation, and aborted server start SHALL match expectations exactly
