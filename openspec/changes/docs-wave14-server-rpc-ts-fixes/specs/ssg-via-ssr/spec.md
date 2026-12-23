# Delta for ssg-via-ssr

## MODIFIED Requirements

### Requirement: send_html() shall be async and await html_generator() [REQ-SSG-003]

- **Boundary**: `contract`

The HTML request handler SHALL be async for both modes: history-mode routes SHALL await the HTML generator, and hash-mode requests SHALL return cached pre-rendered HTML when present without forwarded `Cookie` or `Authorization` headers, dynamically awaiting per-request rendering when those headers exist.

#### Scenario: [Contract] Handling a history-mode request

- **WHEN** a request arrives for a history-mode route
- **THEN** the handler SHALL enter the DI scope, set the path, await the HTML generator, and return an HTML response

#### Scenario: [Contract] Handling a hash-mode request

- **WHEN** a request arrives for a hash-mode app with cached HTML and no `Cookie` or `Authorization` headers
- **THEN** the pre-rendered HTML SHALL be returned without awaiting per-request rendering
- **AND** when `Cookie` or `Authorization` headers are present, the async handler SHALL render dynamically per request

### Requirement: create_asgi_app() shall remain synchronous; hash-mode pre-rendering shall be a separate step [REQ-SSG-007]

- **Boundary**: `api`

`create_asgi_app()` SHALL remain synchronous and expose the ASGI app, HTML generator, hash cache, and build artifacts; hash-mode pre-rendering SHALL run asynchronously afterward. In `run_server()`, non-reload prod runs SHALL call `create_asgi_app()` synchronously, while dev reload on importable apps SHALL delegate to `uvicorn.run(..., reload=True, factory=True)`.

#### Scenario: [API] Creating an ASGI app for a hash-mode app

- **WHEN** `create_asgi_app()` is called for a hash-mode app
- **THEN** it SHALL return a serving object whose ASGI app returns pre-cached HTML synchronously
- **AND** the separate hash-mode pre-render step SHALL be called afterward to populate the cache

#### Scenario: [API] Creating an ASGI app for a history-mode app

- **WHEN** `create_asgi_app()` is called for a history-mode app
- **THEN** it SHALL return a serving object
- **AND** no async pre-rendering SHALL be performed (each request renders dynamically)

#### Scenario: [API] Calling create_asgi_app() from run_server()

- **WHEN** `run_server()` runs in non-reload prod mode vs importable dev reload mode
- **THEN** prod mode SHALL call `create_asgi_app()` synchronously (running hash pre-render via `asyncio.run()` when hash-mode) and pass the ASGI app to `uvicorn.run()`
- **AND** dev mode with an importable app SHALL evaluate the dev flag beforehand and pass the factory target to `uvicorn.run(..., reload=True, factory=True)`

#### Scenario: [API] Hash-mode pre-rendering raises during component rendering

- **WHEN** the hash-mode pre-render step is called for a hash-mode app
- **AND** a component raises during SSR rendering
- **THEN** the error SHALL propagate to the caller
- **AND** the ASGI app SHALL NOT be started
- **AND** the render context SHALL be disposed in a finally step before the exception propagates
