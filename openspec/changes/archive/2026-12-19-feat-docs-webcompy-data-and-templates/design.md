# Design: Documentation, Live Local-SQLite Showcase, Dual-Mode Playwright E2E, and Multi-Environment Deployment Templates

## Context

WebComPy's documentation site (`docs_app`) is governed by strict structural invariants (`docs-site-documents`, `docs-api-reference`, `docs-llms-txt`, `docs-e2e`, `e2e-testing`):

1. `DOCS_SECTIONS` in `docs_app/docs_manifest.py` is the single source of truth for routes, sidebar navigation, Navbar dropdowns, Prev/Next paging, search indexing, and `/llms*.txt` generation, restricted strictly to the eight canonical top-level categories (`Getting Started`, `Guides`, `Basic Usage`, `Advanced Usage`, `Server & Tooling`, `Examples`, `Migration`, `API Reference`).
2. Every public symbol resolved by `scripts/_api_surface.py` across workspace packages must appear on **exactly one** `/documents/api/*` page, verified by `scripts/generate_api_reference.py --check`.
3. `scripts/check_llms_docs.py` verifies `llmstxt.org` heading rules, byte budgets, demo source inlining (`_demos/**/app.py` and `worker.py`), and symbol membership for every row of the `docs_app/llms_preamble.md` cheat sheet.
4. Interactive showcase demos under `/documents/examples/*` must run inside isolated demo iframes (`docs_app/static/_demos/<name>/`) without registering user workers on the parent `docs_app` shell and must function identically on both `webcompy start` (`prod`) and static hosting (`webcompy generate`, Cloudflare Pages).

## Goals / Non-Goals

### Goals

- Integrate comprehensive, vendor-neutral database & Local-First SQLite documentation into `docs_app` within existing canonical top-level categories, centered on `DBAPIConnection` (PEP 249), `AsyncClientConnection`, and copy-pasteable driver recipes.
- Ship a real in-browser `SqliteWorkerConnection` + `WorkerPoolExecutor` + `TableSyncSpec` live showcase (`/documents/examples/local-sqlite-analytics`) that works 100% offline/statically with zero external DB server.
- Maintain 100% automated parity across `generate_api_reference.py --check`, `check-docstrings.py`, `check_llms_docs.py`, `test_docs_manifest.py`, `test_docs_links.py`, and `test_docs_cli_reference.py`.
- Prove the full data stack in real Chromium across **both** `runtime_mode="pyodide"` and `runtime_mode="micropython-worker"` (verifying zero MicroPython main-thread binary relay and `<1ms` `SqliteTestHarness` resets) and provide three secret-guard-verified multi-environment deployment templates.

### Non-Goals

- Modifying runtime behavior of `webcompy`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`, `webcompy-data`, or `webcompy-data-server`.

## Architecture & Decisions

### 1. Information Architecture in `docs_app/docs_manifest.py`

To preserve the 8-category manifest invariant while giving data integration first-class visibility:

- **`Advanced Usage` — new sub-group `"Data & Databases"`** (placed immediately after `"Architecture & Integration"`):
  1. `Data Contracts & SWR Cache` (`/documents/advanced/data-contracts-and-cache` → `documents/data_contracts_and_cache.md`):
     - Teaches contract-first schema modules (`QueryContract`, `MutationContract`, `StreamingQueryContract`), binary columnar payloads (`ArrowTableBytes`, `ParquetBytes`, `DatasetTicket`), `DataSource` DI (`ServerDataSource` vs `WorkerDataSource`, plus multi-source `source="server"` / `source="local"` screens), reactive hooks (`use_query`, `use_mutation`, `use_streaming_query`), L1 `ClientQueryCache` (singleflight, `stale_time`, tag invalidation, SSR hydration), and L2 `IndexedDBCachePersistence`.
  2. `Local SQLite Worker & Table Sync` (`/documents/advanced/local-sqlite-and-sync` → `documents/local_sqlite_and_sync.md`):
     - Teaches `SqliteWorkerConnection` (3-layer defense: worker-isolated SQL, typed dataclass parameter binding, `set_authorizer` + `PRAGMA query_only` engine guard, Leaf-Worker DAG rule), `WorkerPoolExecutor` + `inject_worker_peer` coordination (root `provide_data_source(WorkerDataSource(db_worker, pin=True))` Pinning preventing `idle_timeout` collateral `PyWorker.terminate()`, 2-tier `immediate`/`debounced` durability + `await source.flush()` barrier, synchronous `COMMIT`-turn `conn.serialize()`), `TableSyncSpec` (`mode="replace"` and `_webcompy_sync_meta` watermark `mode="upsert"`), `.db` export/import with `webcompy.files`, and the 4-layer testing pyramid (`FakeQueryClient` Layer 3 + `SqliteTestHarness` `<1ms` `deserialize()` reset & failure `.db` dump Layer 4).
- **`Server & Tooling` — two new operational pages** (placed after `Testing`):
  3. `Database Connections` (`/documents/server/database-connections` → `documents/server_database_connections.md`):
     - Covers `webcompy-data-server` Pure Glue architecture: optional `connections.toml` (3-tier precedence + `WEBCOMPY_CONN_<NAME>__<FIELD>` + `${ENV}`), `SecretValue` + `*_file` + CLI fail-closed secret guard (keeping `connections.toml` outside `app_package_path`), `DataServerPlugin`, fail-closed `ServerCacheStore` (`cache_scope="user"`), `ConnectorRegistry` (`entry_points(group="webcompy_data.connectors")`), `DBAPIConnection` (PEP 249) + `SQLiteConnection`, `AsyncClientConnection`, and copy-pasteable connection recipes for:
       - SQLite (`SQLiteConnection` / `DBAPIConnection`) and DuckDB (`DBAPIConnection` + duck-typed `ArrowTableBytes` fast path).
       - PostgreSQL / MySQL / AWS Aurora (`DBAPIConnection(borrow=psycopg_pool.connection)` or `AsyncClientConnection` wrapping `SQLAlchemy AsyncEngine` / `asyncpg`).
       - Cloudflare D1 (`AsyncClientConnection` wrapping `httpx.AsyncClient` against REST API or Worker Proxy).
       - Snowflake (`DBAPIConnection` with `scope="request"` SPCS Caller's Rights factory + Arrow IPC streaming).
  4. `Deployment Templates` (`/documents/server/deployment-templates` → `documents/server_deployment_templates.md`):
     - Architectural comparison table and step-by-step walkthroughs of the three runnable blueprints under `templates/`, covering container layout, secret mounting, reverse-proxy streaming timeouts vs `DatasetTicket`, and strict CSP (`standalone=True`).
- **`Examples` — live browser showcase** (placed immediately after `Hybrid Runtime Showcase`):
  5. `Local SQLite & Parallel Analytics` (`/documents/examples/local-sqlite-analytics` → `documents/example_local_sqlite_analytics.md` via `ExampleLocalSqliteAnalyticsPage`):
     - Embeds `docs_app/static/_demos/local_sqlite_analytics/` (`contracts.py`, `db_worker.py`, `compute_tasks.py`, `app.py`).
     - Runs 100% client-side on static hosting: seeds or syncs regional sales records via an in-app mock `ServerDataSource` (`TableSyncSpec` `replace` and watermark `upsert` delta batches), stores and queries them through a Single-Writer `SqliteWorkerConnection` (using PyScript's bundled stdlib `sqlite3`, zero external CDN packages) persisted to `IndexedDBPort` (`storage_key="wcp-demo-sales-v1"`), dispatches parallel partition aggregations across `WorkerPoolExecutor` (`inject_worker_peer(db_worker)`), and lets users add/mutate rows or export/import a `.db` snapshot file.
     - Both `app.py` and `db_worker.py` sources are rendered on the page and inlined automatically into `/documents/examples/local-sqlite-analytics.md` and `/llms-full.txt`.
- **`API Reference` — dedicated 9th reference page**:
  6. `Data & Database Connectors` (`/documents/api/data-packages` → `documents/api_data_packages.md`):
     - Generated by `scripts/generate_api_reference.py` with topic clusters for `webcompy_data` (Contracts & Binary Types, DataSource DI, Client Cache & IndexedDB Persistence, Reactive Hooks, SqliteWorkerConnection & Sync, Client/E2E Testing) and `webcompy_data_server` (Config & SecretValue, BaseConnection & ConnectorRegistry, ServerCacheStore & DataServerPlugin, PEP 249 `DBAPIConnection` & `AsyncClientConnection`, Server Testing).

### 2. Multi-Environment Reference Deployment Templates (`templates/`)

Each template directory is a self-contained, minimal project demonstrating clean separation between server secrets/config at the project root and browser-bundled UI code under `app_pkg/`, using `AsyncClientConnection` and `DBAPIConnection` directly with standard Python drivers:

```
templates/
├── fastapi-aurora-pg/
│   ├── README.md
│   ├── pyproject.toml
│   ├── connections.toml.example     # Outside app_pkg/; uses ${DATABASE_URL}
│   ├── Dockerfile
│   ├── compose.yaml
│   ├── server.py                    # FastAPI + compose_server_lifespan([DataServerPlugin(...)]) + AsyncClientConnection(SQLAlchemy AsyncEngine)
│   └── sales_app/                   # Browser/SSR WebComPy package (contracts.py + UI components only)
├── cloudflare-d1-edge/
│   ├── README.md
│   ├── pyproject.toml
│   ├── connections.toml.example     # Common options; URL & token via D1_PROXY_URL / D1_PROXY_TOKEN_FILE
│   ├── d1-proxy-worker/             # Cloudflare Worker (wrangler.toml + src/index.js prepared D1 binding)
│   ├── server.py                    # WebComPy ASGI server + AsyncClientConnection(httpx.AsyncClient)
│   └── edge_app/                    # Shared SQLite-dialect contracts + SqliteWorkerConnection offline sync
└── closed-network-spcs/
    ├── README.md
    ├── pyproject.toml
    ├── connections.toml.example     # SPCS token file / keypair env config
    ├── Dockerfile                   # Prebuilds standalone=True (zero external CDN, SHA-256 verified)
    ├── spcs_service_spec.yaml
    ├── server.py                    # DataServerPlugin + DBAPIConnection(scope="request", snowflake-connector-python) ArrowTableBytes WCPB
    └── warehouse_app/               # UI + Web Worker zero-copy ArrowTableBytes processing
```

`tests/test_deployment_templates.py` validates that every template's `WebComPyBuildConfig` passes `resolve_build_artifacts()` and `scan_directory_for_secrets()` across both `runtime_mode="pyodide"` and `runtime_mode="micropython-worker"`, and fails closed as expected if a synthetic `connections.toml` or `rsa.p8` is dropped into `sales_app/`, `edge_app/`, or `warehouse_app/`.

### 3. Dual-Mode Core E2E & Dedicated `docs-data` E2E Group

- **Framework Dual-Mode Data E2E (`e2e/core/test_data_layer_dual_mode.py`)**:
  - Added to a `data-layer` E2E group in `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml` running in **both** `--runtime-mode=pyodide` and `--runtime-mode=micropython-worker`.
  - Verifies:
    1. In `prod` mode (across both `pyodide` and `micropython-worker`), server `DataServerPlugin` (`InMemorySQLiteConnection` / `DBAPIConnection`) serving `WCPB` v1 binary payloads (`ArrowTableBytes` + row batches) into browser `SqliteWorkerConnection` via `TableSyncSpec` (`replace` and watermark `upsert`), asserting via a main-thread probe in `micropython-worker` mode that `WCPB` binary responses are **not** baked into SSR `boot_app` JSON and do **not** transit the MicroPython main thread.
    2. Across both `prod` and `static` modes (and both `pyodide` and `micropython-worker`), concurrent `WorkerPoolExecutor` P2P writes/reads against root-pinned `WorkerDataSource(db_worker)` + `await source.flush()` surviving full page reload (`IndexedDBPort`) and `executor.shutdown()` without collateral worker termination.
    3. Across both `prod` and `static` modes (and both `pyodide` and `micropython-worker`), stateful E2E workflow (`create -> filter -> mutate -> re-aggregate`) using `SqliteTestHarness` `<1ms` in-memory `deserialize()` reset between tests and verifying `.db` file dump output via `sqlite3` in CPython.
- **Docs E2E Isolation (`e2e/docs/`)**:
  - `e2e/docs/test_data_guides.py` joins `docs-documents` (`prod` and `static` serving modes) to test all 5 new Markdown/API pages.
  - `e2e/docs/test_examples_local_sqlite_analytics.py` runs in a dedicated `docs-data` group (`static` mode) so `docs-fetch` remains untouched (preserving the existing `docs-e2e` invariant on `docs-fetch`).

## Risks / Trade-offs

- **[Risk] `/llms-small.txt` or `/llms.txt` exceeding byte budgets in `scripts/check_llms_docs.py`** → Keep `docs_app/llms_preamble.md` concise and high-density (covering core data contracts, `DataSource` DI, `SqliteWorkerConnection` Pinning/durability, `DBAPIConnection`/`AsyncClientConnection`, and `connections.toml` placement in ~25–35 lines), place detailed driver recipes in `Server & Tooling` guides, and verify `python3 scripts/check_llms_docs.py` byte budgets directly in CI.
- **[Risk] Parent `docs_app` shell loading `sqlite3` on non-demo pages** → Prevented by running `local_sqlite_analytics` inside an isolated demo iframe (`docs_app/static/_demos/local_sqlite_analytics/`); the parent `docs_app` shell declares zero user workers (`"__webcompy_executor__"` only).
