## MODIFIED Requirements

### Requirement: Declarative data contracts enforce typed schemas and reject reserved prefixes [REQ-DATA-001]

- **Boundary**: `api`

`webcompy.data` SHALL export `QueryContract` (`stale_time`, `gc_time`, `tags`, `persist`), `MutationContract` (`invalidates_tags`, `invalidates_contracts`), `StreamingQueryContract` (`tags`), and `INTERNAL_CONTROL_PREFIX`, wrapping `Procedure`/`StreamingProcedure` with zero raw-SQL endpoints. Names starting with `INTERNAL_CONTROL_PREFIX` or `_webcompy` SHALL raise `ValueError`.

#### Scenario: [API] Valid contracts declare schemas and reserved prefixes are rejected

- **WHEN** `QueryContract`, `MutationContract`, and `StreamingQueryContract` construct valid contracts and separately use `__wcp_data__` or `_webcompy` prefixes
- **THEN** valid contracts SHALL preserve metadata and reserved-prefix names SHALL raise `ValueError`

### Requirement: DataSource DI decouples server and worker transports [REQ-DATA-002]

- **Boundary**: `contract`

`webcompy.data` SHALL export `DataSource`, `ServerDataSource` (`"http"`, `"ws"`, or custom `RpcTransport`), `WorkerDataSource`, `provide_data_source()`, and `inject_data_source()`, allowing components to switch transports transparently via named or default DI bindings.

#### Scenario: [Contract] Switching between ServerDataSource and WorkerDataSource via DI

- **WHEN** `use_query(list_orders, params)` runs with `ServerDataSource()` vs. `WorkerDataSource(db_worker)` provided (including named `"server"` / `"local"` sources)
- **THEN** the component SHALL execute without code changes and resolve each named source independently

### Requirement: Zero-dependency binary wrappers transport columnar payloads without pyarrow or sqlite3 [REQ-DATA-005]

- **Boundary**: `api`

`webcompy.data` SHALL export `ArrowTableBytes` and `ParquetBytes` with zero `sqlite3` or `pyarrow` imports on package import or construction, round-tripping exact `bytes` payloads without Base64 expansion through WCPB v1 and Web Worker Transferable codecs.

#### Scenario: [API] Importing and round-tripping columnar wrappers without heavy deps

- **WHEN** `webcompy.data` imports and constructs `ArrowTableBytes` and `ParquetBytes` and transfers them across WCPB v1 and worker codecs
- **THEN** `sqlite3` and `pyarrow` SHALL remain absent from `sys.modules` and exact `bytes` payloads SHALL round-trip

### Requirement: DatasetTicket and DatasetFormat describe out-of-band columnar datasets [REQ-DATA-006]

- **Boundary**: `api`

`webcompy.data` SHALL export `DatasetTicket` and `DatasetFormat`, representing out-of-band dataset fetch descriptors (`url`, `format`, metadata) constructible with zero heavy database or Arrow dependencies.

#### Scenario: [API] DatasetTicket construction stays dependency-free

- **WHEN** `DatasetTicket(url="...", format="parquet")` is constructed
- **THEN** fields SHALL retain exact values with `sqlite3` and `pyarrow` absent from `sys.modules`

## ADDED Requirements

### Requirement: webcompy.data.testing provides zero-worker Layer 3 test doubles [REQ-DATA-010]

- **Boundary**: `api`

`webcompy.data.testing` SHALL export `FakeQueryClient`, `FakeDataSource`, and `RecordedCall` implementing `DataSource` in memory without workers or ASGI servers, recording invoked calls for component tests under `TestRenderer`.

#### Scenario: [API] FakeQueryClient and FakeDataSource record calls without workers

- **WHEN** components using `use_query`, `use_streaming_query`, and `use_mutation` run under `TestRenderer` with `FakeQueryClient`
- **THEN** handlers SHALL execute in memory and `RecordedCall` entries SHALL record all invoked calls

## REMOVED Requirements

### Requirement: webcompy_data.testing provides zero-worker Layer 3 test doubles [REQ-DATA-009]
**Reason**: Replaced by `REQ-DATA-010` after consolidating `webcompy-data` into `webcompy.data`.
**Migration**: Import `FakeQueryClient`, `FakeDataSource`, and `RecordedCall` from `webcompy.data.testing` instead of `webcompy_data.testing`.
