## MODIFIED Requirements

### Requirement: No files config in iframe

The iframe's PyScript `files` config SHALL NOT map demo application source files or demo data files (such as JSON fixtures); data file access SHALL use absolute HTTP URLs such as `HttpClient.get("/_demos/fetch_sample/sample.json")`. Only the inherited framework `.zip` archive (`{ [fwArchive]: "./*" }`) MAY appear in `files`, except `local_sqlite_analytics`, which MAY additionally map `webcompy_data.zip` (`"./*"`) and shared worker modules (`__init__.py`, `contracts.py`, `compute_tasks.py`).

#### Scenario: Data files are accessed via absolute HTTP URLs

- **WHEN** the fetch sample demo runs
- **THEN** it SHALL use `HttpClient.get("/_demos/fetch_sample/sample.json")`
- **AND** SHALL NOT rely on PyScript's `files` virtual filesystem mapping for demo data files

#### Scenario: Local SQLite Analytics maps webcompy_data.zip and shared worker modules

- **WHEN** `standard.html?app=local_sqlite_analytics` initializes
- **THEN** `config.files` SHALL include `/_demos/local_sqlite_analytics/webcompy_data.zip` (`"./*"`) alongside the shared worker modules (`__init__.py`, `contracts.py`, `compute_tasks.py`) without mapping `app.py`

## ADDED Requirements

### Requirement: Local SQLite & Parallel Analytics demo SHALL execute in an isolated standard.html iframe with webcompy_data.zip and __webcompy_executor__

`docs_app/static/_demos/standard.html` SHALL whitelist `"local_sqlite_analytics": []`, inject `<meta name="webcompy-workers" content='{"__webcompy_executor__": "/_demos/local_sqlite_analytics/_wc_executor.py"}'>`, and load `/_demos/local_sqlite_analytics/app.py` using PyScript's bundled stdlib `sqlite3` (zero external CDN packages) and `db_worker.py` (`if IS_WORKER:` guarded for CPython `TestRenderer`). `docs_app/app.py` SHALL NOT depend on `webcompy_data` or register `sales-db`.

#### Scenario: Isolated iframe runs SqliteWorkerConnection and WorkerPoolExecutor P2P without polluting docs shell

- **WHEN** a user opens `/documents/examples/local-sqlite-analytics`
- **THEN** the parent `docs_app` document SHALL NOT contain `/_webcompy-worker/` script tags and `<meta name="webcompy-workers">` SHALL contain only `"__webcompy_executor__"` with zero user-registered workers
- **AND** `/_demos/standard.html?app=local_sqlite_analytics` SHALL initialize `SqliteWorkerConnection`, persist snapshots via `IndexedDBPort`, execute `TableSyncSpec` (`replace` / `upsert`), and run parallel `WorkerPoolExecutor` P2P aggregations via `inject_worker_peer`
