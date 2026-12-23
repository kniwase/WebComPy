# Delta for demo-iframe-isolation

## REMOVED Requirements

### Requirement: Matplotlib in Worker demo shall boot zero-micropip in an isolated iframe and load Matplotlib in PyWorker [REQ-DEMOISO-013]
**Reason**: Title referenced obsolete `PyWorker` terminology instead of Direct Pyodide Web Worker.
**Migration**: Replaced by `Matplotlib in Worker demo boots zero-micropip in an isolated iframe and runs Matplotlib in a Pyodide Web Worker [REQ-DEMOISO-013]`.

## MODIFIED Requirements

### Requirement: No files config in iframe [REQ-DEMOISO-003]

- **Boundary**: `contract`

The manifest `files` mapping SHALL contain only the demo entry file, the inherited framework archive, and declared shared modules (`local_sqlite_analytics/__init__.py`, `contracts.py`, `compute_tasks.py`). Demo data files SHALL NOT be mapped; data access SHALL use absolute HTTP URLs.

#### Scenario: [Contract] Data files are accessed over HTTP

- **WHEN** the `fetch_sample` demo runs
- **THEN** it SHALL request `/_demos/fetch_sample/sample.json` with `HttpClient.get`
- **AND** it SHALL NOT rely on a `files` mapping for demo data files

#### Scenario: [Contract] SQLite analytics maps archive and shared modules

- **WHEN** `standard.html?app=local_sqlite_analytics` initializes
- **THEN** `files` SHALL include `/_demos/local_sqlite_analytics/webcompy_data.zip` mapped to `./`
- **AND** `files` SHALL include `/_demos/local_sqlite_analytics/__init__.py`, `contracts.py`, and `compute_tasks.py`

### Requirement: Lightweight demos SHALL use local Pyodide; heavy demos SHALL use CDN Pyodide [REQ-DEMOISO-006]

- **Boundary**: `contract`

Lightweight demos with no extra packages (except `worker_matplotlib`, which needs CDN worker package resolution) SHALL inherit the parent `index_url` and `lockfile_url` for locally served versioned Pyodide assets. Demos with extra packages and `worker_matplotlib` SHALL use the CDN Pyodide index.

#### Scenario: [Contract] Lightweight demo inherits local index

- **WHEN** `helloworld` loads under a parent page with local runtime serving
- **THEN** `index_url` SHALL point to the local `/_webcompy-assets/{version}/` Pyodide directory
- **AND** `lockfile_url` SHALL point to the local lockfile under the same versioned prefix
- **AND** Pyodide SHALL initialize from the same origin

#### Scenario: [Contract] Heavy demo uses CDN index

- **WHEN** `matplotlib_sample` loads
- **THEN** `index_url` SHALL point to the CDN Pyodide index
- **AND** the bare package names `numpy` and `matplotlib` SHALL resolve from the CDN

### Requirement: Web Worker showcase demo SHALL execute in an isolated standard.html iframe without registering workers on the docs shell [REQ-DEMOISO-012]

- **Boundary**: `contract`

The shell SHALL whitelist `web_workers` with no extra packages and run its app in an isolated iframe spawning `/_demos/web_workers/worker.py`. The worker script SHALL guard entry under `IS_WORKER`; the docs shell SHALL register zero user workers in `#wc-manifest.workers.entries`.

#### Scenario: [Contract] Shell registers zero user workers

- **WHEN** a user visits a web-workers documentation page
- **THEN** the parent document SHALL NOT contain `/_webcompy-worker/` script tags
- **AND** `#wc-manifest.workers.entries` SHALL list only `__webcompy_executor__`
- **AND** the iframe SHALL spawn `/_demos/web_workers/worker.py` and execute its RPC contracts

#### Scenario: [Contract] CPython rendering skips the worker loop

- **WHEN** the worker demo renders under CPython test rendering
- **THEN** `IS_WORKER` SHALL be false and the worker loop SHALL NOT start
- **AND** the in-process transport SHALL execute the unary, streaming, and binary contracts

## ADDED Requirements

### Requirement: Matplotlib in Worker demo boots zero-micropip in an isolated iframe and runs Matplotlib in a Pyodide Web Worker [REQ-DEMOISO-013]

- **Boundary**: `contract`

The shell SHALL whitelist `worker_matplotlib` with no main-thread packages while `matplotlib_sample` keeps `numpy` and `matplotlib`. The app SHALL spawn its Pyodide Web Worker lazily with config `{"packages": ["numpy", "matplotlib"], "interpreter": None, "lockFileURL": None}`.

#### Scenario: [Contract] Main thread stays package-free while worker renders

- **WHEN** a user opens the worker-matplotlib example and renders the chart
- **THEN** the parent page SHALL register zero user workers, listing only `__webcompy_executor__`
- **AND** `"micropip" in sys.modules` SHALL be `False` at mount and after worker rendering
- **AND** the worker SHALL return PNG `bytes` rendered visibly in the iframe

#### Scenario: [Contract] CPython rendering preserves existing demos

- **WHEN** the demo renders under CPython test rendering
- **THEN** the contracts SHALL run in-process without starting a worker loop
- **AND** `matplotlib_sample` SHALL keep `["numpy", "matplotlib"]` and `web_workers` SHALL keep `[]` in the whitelist
