## ADDED Requirements

### Requirement: Docs E2E suite SHALL cover data-layer guides, API reference, and the live Local SQLite Analytics showcase

`e2e/docs/test_data_guides.py` (in `docs-documents`, running `prod` and `static`) SHALL verify `/documents/advanced/data-contracts-and-cache`, `/documents/advanced/local-sqlite-and-sync`, `/documents/server/database-connections`, `/documents/server/deployment-templates`, and `/documents/api/data-packages`. `e2e/docs/test_examples_local_sqlite_analytics.py` SHALL run in a dedicated `docs-data` E2E group (`static`), leaving `docs-fetch` unchanged.

#### Scenario: Data guides and API reference pass in prod and static serving modes

- **WHEN** `e2e/docs/test_data_guides.py` runs via `docs-documents` across `prod` and `static` modes
- **THEN** all five routes SHALL render with `"Data & Databases"` sidebar grouping, active sidebar links, working TOC anchors, Prev/Next navigation, client-side search hits, and zero console errors

#### Scenario: Live Local SQLite & Parallel Analytics demo passes in dedicated docs-data E2E group

- **WHEN** `scripts/run-e2e-tests.sh docs-data --serving-mode=static` runs
- **THEN** `e2e/docs/test_examples_local_sqlite_analytics.py` SHALL verify `SqliteWorkerConnection` row creation/filtering, `TableSyncSpec` delta upsert, `WorkerPoolExecutor` parallel P2P aggregation + `IndexedDBPort` reload persistence, `.db` export/import, WCAG AA contrast, zero user workers on the parent `docs_app` shell, and zero console errors while leaving `docs-fetch` untouched
