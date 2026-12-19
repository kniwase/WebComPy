## ADDED Requirements

### Requirement: Advanced Usage SHALL include a Data & Databases guide group covering contracts, SWR cache, local SQLite, and sync

`docs_app/docs_manifest.py` SHALL register `group: "Data & Databases"` in `Advanced Usage` immediately after `"Architecture & Integration"`, holding `/documents/advanced/data-contracts-and-cache` (`data_contracts_and_cache.md`) and `/documents/advanced/local-sqlite-and-sync` (`local_sqlite_and_sync.md`) structured with standard Advanced H2 sections and reciprocal links to RPC, Web Workers, and Persistence guides.

#### Scenario: Data & Databases guides render in Advanced Usage order with valid cross-links

- **WHEN** `docs_app.docs_manifest` is validated and `/documents/advanced/data-contracts-and-cache` and `/documents/advanced/local-sqlite-and-sync` render
- **THEN** the sidebar SHALL display a `"Data & Databases"` group sub-header after `"Architecture & Integration"`, Prev/Next SHALL walk the pages in manifest order, and both pages SHALL document `QueryContract`, `DataSource` DI, root `shared=True` Pinning with `WorkerPoolExecutor`, 2-tier durability + `flush()` + sync `COMMIT`-turn `serialize()`, `TableSyncSpec` (`replace`/`upsert`), and Layer 3/4 testing

### Requirement: Server & Tooling SHALL document database connections, driver recipes, and secret-guard-verified deployment templates

`Server & Tooling` SHALL register `/documents/server/database-connections` (`server_database_connections.md`) and `/documents/server/deployment-templates` (`server_deployment_templates.md`), backed by three reference starter projects under `templates/` (`fastapi-aurora-pg`, `cloudflare-d1-edge`, `closed-network-spcs`) verified by CI to pass `resolve_build_artifacts()` and CLI fail-closed secret guards across both `pyodide` and `micropython-worker` modes.

#### Scenario: Server database and deployment template guides match CLI secret-guard-verified blueprints

- **WHEN** `/documents/server/database-connections`, `/documents/server/deployment-templates`, and `tests/test_deployment_templates.py` are evaluated
- **THEN** the guides SHALL cover optional `connections.toml` (3-tier precedence), `WEBCOMPY_CONN_*` `__` overrides, `SecretValue`/`*_file`, `DataServerPlugin`, fail-closed `ServerCacheStore`, `ConnectorRegistry` `entry_points`, `DBAPIConnection` (PEP 249) + `SQLiteConnection`, `AsyncClientConnection`, and copy-pasteable connection recipes (SQLite, DuckDB, PostgreSQL/`psycopg`/SQLAlchemy, Cloudflare D1/`httpx`, Snowflake)
- **AND** all three `templates/` blueprints SHALL pass `resolve_build_artifacts()` and fail closed when a test `connections.toml` or `.p8` key is placed inside their browser app package directory

### Requirement: Examples category SHALL include a static-hostable Local SQLite & Parallel Analytics live showcase

`docs_app/docs_manifest.py` SHALL register `/documents/examples/local-sqlite-analytics` (`example_local_sqlite_analytics.md` via `example_local_sqlite_analytics.py`) in `Examples` immediately after `hybrid-runtime` (91 manifest pages, 23 demo-backed pages total across `DOCS_SECTIONS`), embedding an isolated demo iframe (`docs_app/static/_demos/local_sqlite_analytics/`) plus full `app.py` and `db_worker.py` listings without adding user workers to the parent `docs_app` shell.

#### Scenario: Local SQLite & Parallel Analytics showcase runs live on static hosting with theme parity

- **WHEN** `/documents/examples/local-sqlite-analytics` is opened on `webcompy start` or the generated static site in light or dark mode
- **THEN** the isolated demo iframe SHALL execute live `SqliteWorkerConnection` queries/mutations persisted via `IndexedDBPort`, run simulated `TableSyncSpec` (`replace` and watermark `upsert`), execute parallel `WorkerPoolExecutor` P2P aggregations via `inject_worker_peer` + `flush()`, and export/import `.db` bytes with WCAG AA contrast and zero console errors
