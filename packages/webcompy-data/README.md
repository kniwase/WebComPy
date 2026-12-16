# webcompy-data

Pure-Python declarative data layer for [WebComPy](https://webcompy.net/documents/).

## Installation

```bash
pip install "webcompy[data]"
```

## Features

- **Declarative Data Contracts** (`QueryContract`, `MutationContract`, `StreamingQueryContract`) composed over `webcompy.rpc` with zero raw-SQL client endpoints.
- **Zero-Dependency Columnar Wrappers & Dataset Tickets** (`ArrowTableBytes`, `ParquetBytes`, `DatasetTicket`) traveling zero-Base64 over `WCPB` v1 and Web Worker Transferable codecs.
- **Transport-Decoupled `DataSource` DI** (`ServerDataSource`, `WorkerDataSource` with root `shared=True` pinning and automatic worker P2P routing).
- **Per-Context SWR `ClientQueryCache` & L2 `IndexedDBCachePersistence`** with singleflight deduplication, tag/contract invalidation, and reactive hooks (`use_query`, `use_mutation`, `use_streaming_query`, `use_table_sync`).
- **Browser Single-Writer SQLite (`SqliteWorkerConnection`)** with lazy `sqlite3` import, `set_authorizer` + `PRAGMA query_only = ON` read-only enforcement, synchronous `COMMIT`-turn snapshots, 2-tier durability (`"immediate"` / `"debounced"` + `flush()` barrier), and atomic `TableSyncSpec` (`replace` / watermark `upsert`).
- **Testing Utilities** (`FakeQueryClient`, `SqliteTestHarness`) for zero-worker unit tests and sub-millisecond in-memory SQLite resets in E2E tests.

## Documentation

- Documentation: https://webcompy.net/documents/
- LLM Documentation: https://webcompy.net/llms.txt
- LLM Documentation (Compact): https://webcompy.net/llms-small.txt
- LLM Documentation (Full): https://webcompy.net/llms-full.txt
