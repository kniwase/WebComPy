# webcompy-data-server

Lean CPython server-side data glue for [WebComPy](https://webcompy.net/documents/): optional `connections.toml` configuration, `SecretValue` masking, fail-closed multi-tenant query caching, `DataServerPlugin`, PEP 249 `DBAPIConnection` / `SQLiteConnection`, and `AsyncClientConnection`.

## Installation

```bash
pip install "webcompy[data-server]"
```

For optional Apache Arrow IPC (`ArrowTableBytes`) serialization:

```bash
pip install "webcompy-data-server[arrow]"
```

## Features

- **Zero Third-Party DB Driver Dependencies**: Base `webcompy-data-server` depends only on lockstep `webcompy`, `webcompy-server`, and `webcompy-data`.
- **Optional 3-Tier Configuration (`connections.toml`)** via stdlib `tomllib` (`kwargs > WEBCOMPY_CONN_<NAME>__<FIELD> > connections.toml`), safe `${ENV}` / `${ENV:-default}` expansion, and strict unknown-key validation.
- **Credential Protection (`SecretValue`)** with `"***"` masking, `json.dumps` `TypeError` guard, constant-time equality, DSN password redaction, and `*_file` secret loading with POSIX permission checks.
- **Open Connector Plugin System (`BaseConnection` & `ConnectorRegistry`)** extensible via `register_connector()` and `importlib.metadata.entry_points(group="webcompy_data.connectors")`.
- **Fail-Closed `ServerCacheStore` & `DataServerPlugin`** providing per-principal cache partitioning, singleflight deduplication, post-mutation tag invalidation, per-request `AsyncExitStack` teardown, and driver exception sanitization.
- **Universal Zero-Driver Adapters**: `DBAPIConnection` (PEP 249 off-loop adapter with `factory`/`borrow`, transparent SQL passthrough, `fetchmany` streaming, and duck-typed Arrow IPC extraction), `SQLiteConnection` (stdlib `sqlite3` preset), and `AsyncClientConnection` (for `SQLAlchemy AsyncEngine`, `asyncpg`, `httpx.AsyncClient`, etc.), plus host-isolated testing doubles (`FakeConnection`, `InMemorySQLiteConnection`).

## Documentation

- Documentation: https://webcompy.net/documents/
- LLM Documentation: https://webcompy.net/llms.txt
- LLM Documentation (Compact): https://webcompy.net/llms-small.txt
- LLM Documentation (Full): https://webcompy.net/llms-full.txt
