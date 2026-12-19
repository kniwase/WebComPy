# Proposal: Documentation, Live Local-SQLite Showcase, Dual-Mode Playwright E2E, and Multi-Environment Deployment Templates for `webcompy-data` & `webcompy-data-server`

## Why

Once Server RPC request context/security (`feat-server-rpc-context-and-security`), `WCPB` v1 binary transport & streaming (`feat-rpc-binary-transport-and-streaming`), pure-Python `webcompy-data` (`feat-webcompy-data-client-and-sqlite`), and the lean Pure Glue + PEP 249 `webcompy-data-server` (`feat-webcompy-data-server-and-connectors`) are implemented, developers and AI coding agents need a complete, end-to-end verified documentation, showcase, E2E, and deployment layer:

1. **Unified multi-database & Local-First architectural guidance**: Readers need clear conceptual guides and copy-pasteable connection recipes showing how a single `QueryContract` / `MutationContract` / `StreamingQueryContract` schema connects unchanged to any PEP 249 driver (`sqlite3`, `duckdb`, `psycopg`, `snowflake-connector-python`) via `DBAPIConnection` or any async client (`SQLAlchemy AsyncEngine`, `asyncpg`, `httpx` / Cloudflare D1) via `AsyncClientConnection` on the server (`webcompy-data-server`), and to browser-resident `SqliteWorkerConnection` on the client (`webcompy-data`).
2. **Interactive static-hostable live showcase (`/documents/examples/local-sqlite-analytics`)**: Following the precedent of `/documents/examples/web-workers` and `/documents/examples/worker-matplotlib`, `docs_app` needs a live browser-executable showcase demonstrating `SqliteWorkerConnection` + `IndexedDBPort` persistence + `TableSyncSpec` delta sync + `WorkerPoolExecutor` parallel P2P aggregation + `.db` binary export/import without requiring a backend database server on `webcompy.net`.
3. **Complete API Reference & `llms.txt` coverage across all six workspace packages**: `docs_app`'s generated API Reference, `docs_search_index.py`, `llms_preamble.md`, `/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, and package `__init__.py` docstrings must cover `webcompy_data` and `webcompy_data_server` with anti-hallucination guardrails so LLM agents write idiomatic contract-first, secret-safe data code on the first pass.
4. **Real-browser Dual-mode (`pyodide` & `micropython-worker`) E2E verification**: Playwright E2E must prove in real Chromium that `WCPB` binary `ArrowTableBytes` and `.db` payloads flow end-to-end across both `pyodide` and `micropython-worker` runtime modes (confirming zero MicroPython main-thread binary relay in hybrid mode), and exercise stateful SQL E2E testing with `<1ms` `SqliteTestHarness` between-test `deserialize()` resets.
5. **Production-ready multi-environment deployment blueprints**: Teams deploying WebComPy data apps need CLI-secret-guard-verified starter templates showing real-world `AsyncClientConnection` and `DBAPIConnection` wiring for (a) FastAPI + PostgreSQL / AWS Aurora (Docker / ECS), (b) Cloudflare D1 with a high-throughput Proxy Worker, and (c) Closed-Network / Snowpark Container Services (`standalone=True` zero-external-CDN + per-request Caller's Rights).

## What Changes

- **Conceptual & Operational Documentation Pages (`docs_app/documents/`, `docs_app/docs_manifest.py`)**:
  - Under `Advanced Usage` (`group: "Data & Databases"`):
    - Add `/documents/advanced/data-contracts-and-cache` (`data_contracts_and_cache.md`): `QueryContract`, `MutationContract`, `StreamingQueryContract`, `ArrowTableBytes` / `ParquetBytes` / `DatasetTicket`, `DataSource` DI (`ServerDataSource`, `WorkerDataSource`), `use_query` / `use_mutation` / `use_streaming_query`, L1 `ClientQueryCache`, and L2 `IndexedDBCachePersistence`.
    - Add `/documents/advanced/local-sqlite-and-sync` (`local_sqlite_and_sync.md`): `SqliteWorkerConnection` (raw-SQL isolation, `set_authorizer` read-only guard, Leaf-Worker DAG rule), root `shared=True` Pinning with `WorkerPoolExecutor` P2P `inject_worker_peer`, 2-tier durability (`immediate` / `debounced` + `await source.flush()` barrier + synchronous `COMMIT`-turn `serialize()`), `TableSyncSpec` (`replace` & watermark `upsert`), `.db` import/export, and Layer 3 (`FakeQueryClient`) + Layer 4 (`SqliteTestHarness`) testing.
  - Under `Server & Tooling`:
    - Add `/documents/server/database-connections` (`server_database_connections.md`): `webcompy-data-server` Pure Glue core (`connections.toml` 3-tier precedence + `WEBCOMPY_CONN_*` `__` overrides + `${ENV}`, `SecretValue` + `*_file` + CLI fail-closed secret guard, `DataServerPlugin`, fail-closed `ServerCacheStore`, `ConnectorRegistry` `entry_points`), `DBAPIConnection` (PEP 249) + `SQLiteConnection`, `AsyncClientConnection`, and copy-pasteable connection recipes for SQLite, DuckDB (with Arrow fast path), PostgreSQL (`psycopg` / `SQLAlchemy AsyncEngine`), Cloudflare D1 (`httpx`), and Snowflake (`DBAPIConnection` + `scope="request"`).
    - Add `/documents/server/deployment-templates` (`server_deployment_templates.md`): Production deployment guide walking through the three reference templates and security/CSP checklists.
  - Cross-link existing `rpc_contracts.md`, `web_workers.md`, `persistence_patterns.md`, `server_asgi_integration.md`, and `server_testing.md` to the new data pages and regenerate `docs_app/docs_search_index.py`.
- **Live Showcase Example (`/documents/examples/local-sqlite-analytics`)**:
  - Register `/documents/examples/local-sqlite-analytics` (`example_local_sqlite_analytics.md`, `example_local_sqlite_analytics.py`, and isolated iframe app `docs_app/static/_demos/local_sqlite_analytics/`) demonstrating browser-resident `SqliteWorkerConnection` (`IndexedDBPort` persistence across reloads), simulated server `TableSyncSpec` (`replace` and watermark `upsert`), `WorkerPoolExecutor` P2P parallel aggregation via `inject_worker_peer`, and `.db` file export/import, synchronized with light/dark theme tokens.
- **API Reference & LLM Documentation Suite (`api_data_packages.md`, `llms_preamble.md`, `README.md`, `README.ja.md`)**:
  - Add `/documents/api/data-packages` (`api_data_packages.md`) generated via `scripts/generate_api_reference.py` covering all public symbols of `webcompy_data` and `webcompy_data_server`.
  - Update `docs_app/llms_preamble.md`, `packages/webcompy-data/src/webcompy_data/__init__.py`, `packages/webcompy-data-server/src/webcompy_data_server/__init__.py`, `README.md`, `README.ja.md`, and `AGENTS.md` with data-layer overview, guardrails, cheat-sheet entries, and `https://webcompy.net/llms.txt` discovery links.
- **Multi-Environment Reference Deployment Templates (`templates/`)**:
  - Add three runnable, secret-guard-verified reference templates under `templates/` built directly on `AsyncClientConnection` and `DBAPIConnection`:
    1. `templates/fastapi-aurora-pg/` (FastAPI + `AsyncClientConnection` wrapping `SQLAlchemy AsyncEngine` + Docker/Compose).
    2. `templates/cloudflare-d1-edge/` (`AsyncClientConnection` wrapping `httpx.AsyncClient` to a Cloudflare D1 Proxy Worker + browser `SqliteWorkerConnection` sync).
    3. `templates/closed-network-spcs/` (`standalone=True` zero-CDN build + `DBAPIConnection` wrapping `snowflake-connector-python` with `scope="request"` Caller's Rights + `ArrowTableBytes` streaming + container spec).
  - Add `tests/test_deployment_templates.py` verifying every template passes `resolve_build_artifacts()` and CLI secret-guard checks in both `pyodide` and `micropython-worker` modes.
- **Dual-Mode Core E2E & Docs E2E Suites (`e2e/core/`, `e2e/docs/`)**:
  - Add `e2e/core/test_data_layer_dual_mode.py` exercising `DataServerPlugin` (`WCPB` binary `ArrowTableBytes` & delta sync) ⇄ `SqliteWorkerConnection` ⇄ `WorkerPoolExecutor` P2P analytics + `<1ms` `SqliteTestHarness` reset + failure `.db` dump across **both `runtime_mode="pyodide"` and `runtime_mode="micropython-worker"`** (`prod` and `static` modes).
  - Add `e2e/docs/test_data_guides.py` (`docs-documents`) and `e2e/docs/test_examples_local_sqlite_analytics.py` (dedicated `docs-data` CI group, keeping `docs-fetch` untouched).

## Capabilities

### New Capabilities

- None (extends existing documentation, LLM docs, and E2E testing capabilities).

### Modified Capabilities

- `docs-site-documents`: Register `Advanced Usage` `"Data & Databases"` guides, `Server & Tooling` database connections (PEP 249 `DBAPIConnection` + `AsyncClientConnection` + recipes) and deployment templates guides, runnable `templates/` blueprints verified by CLI secret guards, and the `/documents/examples/local-sqlite-analytics` live showcase.
- `demo-iframe-isolation`: Permit `local_sqlite_analytics` to mount `webcompy_data.zip`, shared worker-imported modules, and isolated `<meta name="webcompy-workers">` (`__webcompy_executor__`) inside `standard.html` while keeping the parent `docs_app` shell free of `webcompy_data` and user workers.
- `docs-api-reference`: Expand API Reference coverage across all six workspace packages by adding `/documents/api/data-packages` for `webcompy_data` and `webcompy_data_server`.
- `docs-llms-txt`: Surface `https://webcompy.net/llms.txt` in `webcompy_data` and `webcompy_data_server` package metadata/docstrings and add data-layer idioms, anti-hallucination guardrails, and verified cheat-sheet symbols to `docs_app/llms_preamble.md`.
- `docs-e2e`: Cover the new data guides and API reference in `docs-documents` (`prod` and `static`) and verify the live `/documents/examples/local-sqlite-analytics` showcase in a dedicated `docs-data` E2E group.
- `e2e-testing`: Verify end-to-end `WCPB` binary sync, `SqliteWorkerConnection` + `WorkerPoolExecutor` P2P access, zero MicroPython main-thread binary relay in hybrid mode, and `<1ms` `SqliteTestHarness` resets across `runtime_mode="pyodide"` and `runtime_mode="micropython-worker"`.

## Known Issues Addressed

- **No New Globals / Isolated Demo State**: The `local_sqlite_analytics` demo app runs inside an isolated demo iframe (`DemoDisplay`) using a dedicated `IndexedDBPort` database/key prefix and per-context `DIScope`, leaving the parent `docs_app` shell free of user workers or IndexedDB mutations.
- **Unaddressed known issues**: Element-level `ReactiveList`/`ReactiveDict` granularity, MD5 component IDs, general VDOM diffing, and `BrowserHistoryPort.__del__` remain out of scope.

## Non-goals

- Adding new runtime APIs or modifying wire protocols in `webcompy`, `webcompy-server`, `webcompy-data`, or `webcompy-data-server` (this change documents, showcases, E2E-verifies, and templates the public APIs finalized in Changes 1–4).
- Provisioning live cloud infrastructure (AWS RDS/Aurora clusters, Cloudflare accounts, or Snowflake warehouses) inside CI—CI runs hermetic `InMemorySQLiteConnection` / `DBAPIConnection` / `SqliteWorkerConnection` Dual-mode Playwright E2E and template build/secret-guard smoke tests.

## Impact

- **Prerequisite**: Change 3 (`feat-webcompy-data-client-and-sqlite`) and Change 4 (`feat-webcompy-data-server-and-connectors`).
- `docs_app/`: `docs_manifest.py`, `docs_search_index.py`, `llms_preamble.md`, 6 new Markdown documents under `docs_app/documents/` + corresponding `docs_app/pages/document/*.py` wrappers, cross-link updates on existing RPC/Worker/Server guides, and `docs_app/static/_demos/local_sqlite_analytics/`.
- `templates/` (new): `fastapi-aurora-pg/`, `cloudflare-d1-edge/`, `closed-network-spcs/`.
- `packages/webcompy-data` & `packages/webcompy-data-server`: Top-level `__init__.py` and primary entry-point docstrings referencing `https://webcompy.net/llms.txt`.
- `e2e/`, `tests/`, `scripts/`, `.github/workflows/ci.yml`, `README.md`, `README.ja.md`, `AGENTS.md`, `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`.
