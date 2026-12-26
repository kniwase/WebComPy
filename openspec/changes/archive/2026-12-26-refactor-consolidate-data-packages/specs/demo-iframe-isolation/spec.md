## MODIFIED Requirements

### Requirement: No files config in iframe [REQ-DEMOISO-003]

- **Boundary**: `contract`

The manifest `files` mapping SHALL contain only the demo entry file, the inherited framework archive (which includes `webcompy.data`), and declared shared modules (`local_sqlite_analytics/__init__.py`, `contracts.py`, `compute_tasks.py`). Demo data files SHALL NOT be mapped; data access SHALL use absolute HTTP URLs.

#### Scenario: [Contract] Data files are accessed over HTTP

- **WHEN** the `fetch_sample` demo runs
- **THEN** it SHALL request `/_demos/fetch_sample/sample.json` with `HttpClient.get`
- **AND** it SHALL NOT rely on a `files` mapping for demo data files

#### Scenario: [Contract] SQLite analytics maps archive and shared modules

- **WHEN** `standard.html?app=local_sqlite_analytics` initializes
- **THEN** `files` SHALL inherit the core framework archive containing `webcompy.data` without a separate `webcompy_data.zip`
- **AND** `files` SHALL include `/_demos/local_sqlite_analytics/__init__.py`, `contracts.py`, and `compute_tasks.py`

## ADDED Requirements

### Requirement: Local SQLite & Parallel Analytics demo SHALL execute in an isolated standard.html iframe with core webcompy.data and __webcompy_executor__ [REQ-DEMOISO-016]

- **Boundary**: `contract`

The shell SHALL whitelist `local_sqlite_analytics` with no CDN packages, inherit `webcompy.data` through the core framework archive without a separate `webcompy_data.zip`, map shared modules, and register only the `__webcompy_executor__` worker entry.

#### Scenario: [Contract] Isolated iframe runs SQLite worker analytics

- **WHEN** a user opens the local-SQLite analytics example page
- **THEN** the parent document SHALL register zero user workers, listing only `__webcompy_executor__`
- **AND** the iframe SHALL initialize `SqliteWorkerConnection` from `webcompy.data`, persist snapshots to IndexedDB, run `TableSyncSpec` replace and upsert, and run parallel aggregations

## REMOVED Requirements

### Requirement: Local SQLite & Parallel Analytics demo SHALL execute in an isolated standard.html iframe with webcompy_data.zip and __webcompy_executor__ [REQ-DEMOISO-014]
**Reason**: Replaced by `REQ-DEMOISO-016` after consolidating `webcompy-data` into `webcompy.data`.
**Migration**: Remove `webcompy_data.zip` and inherit `webcompy.data` from the core framework archive.
