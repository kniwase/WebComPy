# Spec Delta

## ADDED Requirements

### Requirement: WebComPyBuildConfig shall support programmatic virtual static routes

`WebComPyBuildConfig` SHALL accept an optional `static_routes` callable returning a sequence of `StaticRoute` objects (each declaring `path`, content `handler`, and optional `media_type` and `cache_control`). Startup and build SHALL reject empty paths, root `/`, trailing slashes, `..` traversal, path-template braces (`{` / `}`), `/_webcompy*` reserved prefixes, framework-generated root files (`index.html`, `404.html`), duplicate paths, directory-prefix overlaps with `app.routes`, sibling `static_routes`, or `static_files_dir`, and collisions with `PWA` outputs or `WebComPyServerConfig.mounts` prefixes.

#### Scenario: Conflicting or reserved virtual static route paths fail fast

- **WHEN** `static_routes` declares an empty path, a `..` traversal segment, `{param}` template braces, a `/_webcompy*` prefix, `index.html` or `404.html`, duplicate normalized paths, or a path colliding (directly or via directory-prefix overlap) with an existing page route, sibling virtual static route, PWA output, `WebComPyServerConfig.mounts` prefix, or `static_files_dir` file
- **THEN** `create_asgi_app()` and `generate_static_site()` SHALL fail fast with a `WebComPyException` naming the offending path

#### Scenario: Valid virtual static route configures media type and cache control

- **WHEN** a `StaticRoute` specifies a valid path with optional `media_type` and `cache_control`
- **THEN** unspecified `media_type` SHALL default via MIME type inference (with `charset=utf-8` for `text/*` types) and unspecified `cache_control` SHALL follow the active serving mode defaults

### Requirement: Virtual static routes shall be served via exact ASGI routes without redirects

`create_asgi_app()` SHALL register each virtual static route as an exact Starlette `Route` before the catch-all HTML route (under `/` and `{base_url}` when non-root), returning `200 OK` without trailing-slash redirects. In `dev` mode (`mode="dev"`), the route SHALL evaluate its handler per request and emit `Cache-Control: no-cache, must-revalidate` unless overridden. In `prod` mode (`mode="prod"`), it SHALL cache the rendered bytes per route after first evaluation, offload synchronous handlers off the event loop, and default `Cache-Control` to `public, max-age=0, must-revalidate`.

#### Scenario: Exact route returns 200 OK without 307 redirect

- **WHEN** a client requests a registered virtual static route such as `/llms.txt` or `/documents/basic/components.md`
- **THEN** the ASGI app SHALL return `200 OK` directly without emitting a `307` trailing-slash redirect
- **AND** the response `Content-Type` SHALL include UTF-8 charset for text/markdown payloads

#### Scenario: Dev mode evaluates per request while prod mode caches rendered bytes

- **WHEN** the ASGI app runs with `mode="dev"` and an underlying source file read by a `StaticRoute` handler changes between requests
- **THEN** a subsequent GET request to that route SHALL return the updated content and `Cache-Control: no-cache, must-revalidate`
- **WHEN** the ASGI app runs with `mode="prod"`
- **THEN** subsequent GET requests SHALL reuse the cached response payload without re-invoking the handler

#### Scenario: Non-root base_url exposes both unprefixed and prefixed virtual routes

- **WHEN** `app.config.base_url` is set to `"/app/"`
- **THEN** both `/<path>` and `/app/<path>` SHALL resolve the registered `StaticRoute` with `200 OK`

### Requirement: Top-level CLI help shall surface documentation and LLM index URLs

The top-level `python -m webcompy --help` argument parser SHALL include an epilog referencing the official documentation URL (`https://webcompy.net/documents/`) and LLM documentation index (`https://webcompy.net/llms.txt`).

#### Scenario: Top-level CLI help displays URLs in epilog

- **WHEN** `python -m webcompy --help` is executed
- **THEN** the help output SHALL include both `https://webcompy.net/documents/` and `https://webcompy.net/llms.txt`
