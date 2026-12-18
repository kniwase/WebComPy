# webcompy-data-server

CPython server-side data configuration, fail-closed multi-tenant query caching, `DataServerPlugin`, and standard database connectors for [WebComPy](https://webcompy.net/documents/).

## Installation

```bash
pip install "webcompy[data-server]"
```

Install optional database driver extras as needed:

```bash
pip install "webcompy-data-server[sql]"
pip install "webcompy-data-server[d1]"
pip install "webcompy-data-server[duckdb,arrow]"
pip install "webcompy-data-server[snowflake,arrow]"
pip install "webcompy-data-server[all]"
```

## Features

- **Declarative Configuration (`connections.toml`)** via stdlib `tomllib` with 5-tier precedence, `WEBCOMPY_CONN_<NAME>__<FIELD>` environment overrides, fileless env-only startup, safe `${ENV}` / `${ENV:-default}` expansion, and strict unknown-key validation.
- **Credential Protection (`SecretValue`)** with `"***"` masking, `json.dumps` `TypeError` guard, constant-time equality, DSN password redaction, and `*_file` mounted-secret loading with POSIX permission checks.
- **Open Connector Plugin System (`BaseConnection` & `ConnectorRegistry`)** extensible via `register_connector()` and `importlib.metadata.entry_points(group="webcompy_data.connectors")`.
- **Fail-Closed `ServerCacheStore` & `DataServerPlugin`** providing per-principal cache partitioning, singleflight deduplication, post-mutation tag invalidation, per-request `AsyncExitStack` teardown, and driver exception sanitization.
- **Standard Database Connectors** (`SQLConnection`, `D1Connection`, `DuckDBConnection`, `SnowflakeConnection`) plus host-isolated testing doubles (`FakeConnection`, `InMemorySQLiteConnection`).

## Documentation

- Documentation: https://webcompy.net/documents/
- LLM Documentation: https://webcompy.net/llms.txt
- LLM Documentation (Compact): https://webcompy.net/llms-small.txt
- LLM Documentation (Full): https://webcompy.net/llms-full.txt
