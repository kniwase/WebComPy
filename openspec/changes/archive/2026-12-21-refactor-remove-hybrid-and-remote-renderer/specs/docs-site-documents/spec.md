# Delta Specification: docs-site-documents

## REMOVED Requirements

### Requirement: Server & Tooling guides shall document Web Worker testing and build artifacts
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: Official docs_app shall use default pyodide runtime while keeping micropython-worker as an experimental opt-in
**Reason**: The `micropython-worker` runtime mode and `/_demos/hybrid_runtime/` static routes are removed.
**Migration**: Build and serve `docs_app` using the single Pyodide runtime.

### Requirement: The Rendering & Performance block shall include a Hybrid Runtime Mode guide
**Reason**: `/documents/advanced/hybrid-runtime` is retired with the MicroPython renderer and Remote DOM runtime.
**Migration**: Remove `hybrid_runtime.md` and link `web-workers` directly to `dependency-injection-deep-dive`.

### Requirement: Examples section shall include a Hybrid Runtime Mode showcase page
**Reason**: `/documents/examples/hybrid-runtime` and `docs_app/static/_demos/hybrid_runtime/` are retired with the MicroPython renderer.
**Migration**: Remove the hybrid showcase page and demo assets; keep the remaining interactive demos including `local-sqlite-analytics`.

## MODIFIED Requirements

### Requirement: Docs site SHALL ship static hosting cache headers for immutable runtime and wheel assets

`docs_app/static/_headers` SHALL declare `Cache-Control: public, max-age=31536000, immutable` for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, and `/_webcompy-worker/*` so static deployments copy `_headers` to the output root and cache versioned Pyodide runtime bundles, content-hashed application archives, content-hashed worker bootstrap scripts (generated worker entrypoints), and build-versioned `_webcompy-resource/*` fetches without overriding revalidation on HTML pages, `/llms*.txt`, mirrored `/documents/**/*.md` endpoints, or unhashed static files.

#### Scenario: Generated docs output includes static cache header rules for runtime, packages, resources, and workers

- **WHEN** `webcompy generate` runs for `docs_app`
- **THEN** `dist/_headers` SHALL exist and configure `public, max-age=31536000, immutable` for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, and `/_webcompy-worker/*`

### Requirement: Documentation site shall document FileInput and FileDropzone with dual-mode E2E coverage

`docs_app/` SHALL document `FileInput` and `FileDropzone` (props, `Field` validation, `accept` / `on_reject` handling, and `LocalFile` consumption) with synchronized API reference and `llms.txt` entries, verified by Playwright E2E tests.

#### Scenario: File control documentation and E2E verification succeed
- **WHEN** `docs_app` is built and Playwright E2E tests exercise `FileInput` and `FileDropzone`
- **THEN** file selection, drag-and-drop without browser navigation, and clear/re-selection SHALL succeed with zero console errors

### Requirement: Server & Tooling SHALL document database connections, driver recipes, and secret-guard-verified deployment templates

`Server & Tooling` SHALL register `/documents/server/database-connections` (`server_database_connections.md`) and `/documents/server/deployment-templates` (`server_deployment_templates.md`), backed by three reference starter projects under `templates/` (`fastapi-aurora-pg`, `cloudflare-d1-edge`, `closed-network-spcs`) verified by CI to pass `resolve_build_artifacts()` and CLI fail-closed secret guards.

#### Scenario: Server database and deployment template guides match CLI secret-guard-verified blueprints

- **WHEN** `/documents/server/database-connections`, `/documents/server/deployment-templates`, and `tests/test_deployment_templates.py` are evaluated
- **THEN** the guides SHALL cover optional `connections.toml` (3-tier precedence), `WEBCOMPY_CONN_*` `__` overrides, `SecretValue`/`*_file`, `DataServerPlugin`, fail-closed `ServerCacheStore`, `ConnectorRegistry` `entry_points`, `DBAPIConnection` (PEP 249) + `SQLiteConnection`, `AsyncClientConnection`, and copy-pasteable connection recipes (SQLite, DuckDB, PostgreSQL/`psycopg`/SQLAlchemy, Cloudflare D1/`httpx`, Snowflake)
- **AND** all three `templates/` blueprints SHALL pass `resolve_build_artifacts()` and fail closed when a test `connections.toml` or `.p8` key is placed inside their browser app package directory

## ADDED Requirements

### Requirement: Server & Tooling guides shall document Web Worker build artifacts and testing helpers

`Server & Tooling` guides SHALL cover Web Worker build artifacts, CLI flags, and testing helpers:
- `server_cli_reference.md` SHALL preserve exact parser flag parity with `webcompy_cli._argparser` and `webcompy_cli._inspect`.
- `server_project_configuration.md` and `server_serving_modes.md` SHALL document `/_webcompy-worker/` script delivery and `PrebuildManifest` fields (`worker_scripts`).
- `server_testing.md` SHALL document `InProcessWorkerPort` (`WORKER_PORT_KEY`, `parent_scope`, `shared=True`), `TestRendererResult.worker_port`, and `FakeStoragePort` (`STORAGE_PORT_KEY`).

#### Scenario: CLI Reference remains synchronized with parser flags

- **WHEN** `tests/test_docs_cli_reference.py` runs
- **THEN** all subcommand tables and per-section documented long flags SHALL match `webcompy_cli._argparser` and `webcompy_cli._inspect` exactly

#### Scenario: Testing guide covers worker and storage helpers

- **WHEN** `/documents/server/testing` is read
- **THEN** `TestRendererResult.worker_port`, `InProcessWorkerPort` (`WORKER_PORT_KEY`), and `FakeStoragePort` (`STORAGE_PORT_KEY`) SHALL appear with browserless testing snippets
