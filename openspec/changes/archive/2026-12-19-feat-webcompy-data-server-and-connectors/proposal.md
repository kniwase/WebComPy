# Proposal: CPython `webcompy-data-server` Package — Pure Glue Core, PEP 249 `DBAPIConnection`, and `AsyncClientConnection`

## Why

With Server RPC request context, `ServerPlugin`, authenticated `Subscription` isolation, and CLI secret-file guards (`feat-server-rpc-context-and-security`), `WCPB` v1 zero-Base64 binary RPC framing and streaming (`feat-rpc-binary-transport-and-streaming`), and pure-Python client data contracts, `DataSource` DI, SWR caching, and `SqliteWorkerConnection` (`feat-webcompy-data-client-and-sqlite`) merged on `main`, WebComPy needs a lean, zero-vendor-lock-in CPython server counterpart that connects shared `QueryContract`, `MutationContract`, and `StreamingQueryContract` schemas to arbitrary databases while keeping WebComPy's own maintenance surface and dependency footprint minimal:

1. **Zero-third-party-driver Pure Glue core**: WebComPy should own the RPC-to-data glue—lifecycle/DI (`DataServerPlugin`), fail-closed per-user query caching (`ServerCacheStore`), automatic DSN/SQL error sanitization, and `WCPB` binary transport—without absorbing vendor SDK version churn, proprietary ORM wrappers, or cloud-specific auth reimplementations.
2. **Universal PEP 249 (DB-API 2.0) adapter (`DBAPIConnection`)**: Most synchronous Python database drivers (`sqlite3`, `duckdb`, `psycopg`, `PyMySQL`, `snowflake-connector-python`, `oracledb`, ADBC) already implement PEP 249. A single Protocol-based `DBAPIConnection` adapter running calls off the asyncio event loop—with transparent SQL/parameter passthrough, optional pool checkout context managers, and duck-typed Arrow IPC extraction—covers the entire PEP 249 ecosystem with zero driver dependencies in WebComPy.
3. **First-class async client escape hatch (`AsyncClientConnection`)**: For async-native clients without a PEP standard (`SQLAlchemy AsyncEngine`, `asyncpg`, `psycopg.AsyncConnection`, `httpx.AsyncClient` for Cloudflare D1), a minimal `AsyncClientConnection[TClient]` wrapper lets applications plug in their native client lifecycle and immediately inherit `DataServerPlugin` DI, `AsyncExitStack` teardown, `ServerCacheStore`, and error sanitization.
4. **Simple, optional `connections.toml` & `SecretValue`**: Deployments that prefer declarative configuration get a clean 3-tier `tomllib` loader (`kwargs > WEBCOMPY_CONN_<NAME>__<FIELD> > connections.toml`), `${ENV}` / `${ENV:-default}` substitution, `SecretValue` masking, and `*_file` secret loading, while programmatic `DataServerPlugin(connections={...})` works with zero TOML files.
5. **Open `entry_points` extensibility for future optional connectors**: Keeping `ConnectorRegistry` (`entry_points(group="webcompy_data.connectors")`) leaves a clean seam to ship optional vendor extras (e.g., `webcompy-data-server[snowflake,duckdb,sqlalchemy]`) or third-party connector packages later without changing core contracts.

## What Changes

- **New CPython Server Workspace Package (`packages/webcompy-data-server`, `webcompy[data-server]`)**:
  - Add `packages/webcompy-data-server` (`webcompy_data_server`) depending at base only on lockstep `webcompy`, `webcompy-server`, and `webcompy-data` (plus Python 3.12+ stdlib), with only one optional extra: `arrow = ["pyarrow>=17.0"]`.
  - Wire `webcompy-data-server` into workspace config, `webcompy[data-server]` / `webcompy[full]` extras, CLI browser-dependency guard (rejecting server-only packages from `WebComPyBuildConfig.dependencies`), lockstep version scripts, docstring/API-surface gates, and CI/release workflows.
- **Minimal `connections.toml` Loader & `SecretValue` (`config.py`, `secrets.py`)**:
  - Implement stdlib `tomllib` discovery (`WEBCOMPY_CONNECTIONS_FILE` → `./connections.toml`, optional), 3-tier precedence (`constructor kwargs > WEBCOMPY_CONN_<NAME>__<FIELD> env > connections.toml`), `${ENV}` / `${ENV:-default}` expansion without `eval`, unknown-key startup validation, `SecretValue` (`repr`/`str` `"***"`, `json.dumps` `TypeError`, DSN password scrubbing), and `*_file` secret resolution with POSIX file permission checks.
- **`BaseConnection`, `ConnectorRegistry`, Fail-Closed `ServerCacheStore` & `DataServerPlugin` (`registry.py`, `connection.py`, `cache.py`, `plugin.py`, `tickets.py`)**:
  - Implement `BaseConnection[TClient]` (`scope="singleton" | "request"`, `bind_query`, `bind_mutation`, `bind_streaming_query`, timeout enforcement, `healthcheck`, `close`), declarative import-time `bind_query` / `bind_mutation` / `bind_streaming_query(..., connection="default")`, and `ConnectorRegistry` (`register_connector`, `entry_points(group="webcompy_data.connectors")`).
  - Implement `ServerCacheStore` keyed by `(conn_name, contract_name, principal_key, params_hash)` with singleflight deduplication, TTL expiration, tag/contract invalidation, mandatory `cache_scope="user"` on `scope="request"` connections, and fail-closed uncached execution when `principal_key` is `None` or empty.
  - Implement `DataServerPlugin(ServerPlugin)` managing startup config validation, `server_scope` DI provisioning (`inject_connection`), per-request `AsyncExitStack` teardown, driver exception sanitization, graceful reverse-order shutdown, and `DatasetTicket` helper utilities.
- **Universal Built-in Adapters (`dbapi.py`, `async_client.py`) & Layer 1/2 Test Doubles (`testing.py`)**:
  - Implement `DBAPIConnection` (PEP 249 `DBAPIConnectionProto` / `DBAPICursorProto` off-loop adapter supporting `factory` or pool `borrow` context managers, transparent SQL/parameter passthrough, `cursor.description` row/dataclass mapping, `fetchmany` streaming, and duck-typed Arrow IPC `ArrowTableBytes` extraction) plus `SQLiteConnection` (`type = "sqlite"`, stdlib `sqlite3`).
  - Implement `AsyncClientConnection[TClient]` (thin generic async client lifecycle wrapper for `SQLAlchemy AsyncEngine`, `asyncpg`, `httpx.AsyncClient`, etc., with optional per-request `AsyncExitStack` scope hook).
  - Provide `FakeConnection` and `InMemorySQLiteConnection` (defaulting to `file_path=None, load_env=False`).

## Capabilities

### New Capabilities

- `webcompy-data-server-core`: Simplified 3-tier `connections.toml` loader and `__` env overrides, `SecretValue` and `*_file` secret protection, `BaseConnection` and `entry_points`-extensible `ConnectorRegistry`, fail-closed multi-tenant `ServerCacheStore`, `DataServerPlugin`, and Layer 1/2 `FakeConnection` / `InMemorySQLiteConnection`.
- `webcompy-data-connectors`: Zero-driver-dependency universal server adapters (`DBAPIConnection` for PEP 249 / DB-API 2.0 drivers including stdlib `SQLiteConnection`, and `AsyncClientConnection` for async-native database/HTTP clients) with duck-typed `ArrowTableBytes` / streaming integration and lazy `pyarrow` loading.

### Modified Capabilities

- `package-topology`: Add `packages/webcompy-data-server` (`webcompy_data_server`) as a CPython server workspace package with zero third-party DB driver dependencies and an optional `arrow` extra.
- `meta-package-extras`: Add `webcompy[data-server]` extra and include `webcompy-data-server` in `webcompy[full]`.
- `dependency-resolver`: Reject server-only workspace distributions (`webcompy-data-server`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`) when mistakenly listed in browser or worker dependencies.
- `release-process`: Register `webcompy-data-server` in lockstep version checks (`scripts/bump_version.py`), distribution verification (`scripts/verify_built_distributions.py`), CI scope checks, and OIDC TestPyPI/PyPI publishing jobs.

## Known Issues Addressed

- **No New Globals / Multi-App Isolation (`_app_di_scope`, `_app_instance`)**: Connection instances, `ServerCacheStore`, and loaded `ConnectionsConfig` live strictly inside per-ASGI-app `server_scope` and per-request child `DIScope`s; `ConnectorRegistry` maps immutable connector type names to classes with isolated per-plugin overrides for tests.
- **Deterministic Async Resource Teardown (`BrowserHistoryPort.__del__` anti-pattern)**: Request-scoped connections, streaming cursors, thread-pool executors, and async client pools close deterministically via `contextlib.AsyncExitStack` and `DataServerPlugin.on_shutdown` without relying on `__del__`.
- **Unaddressed known issues**: Element-level `ReactiveList`/`ReactiveDict` granularity, MD5 component IDs, general VDOM diffing, and `BrowserHistoryPort.__del__` itself remain out of scope.

## Non-goals

- Bundling `webcompy-data-server` or native database C extensions into Pyodide or MicroPython browser archives (`webcompy-data-server` is strictly CPython server-side).
- Shipping vendor-specific connectors (`SQLConnection` / SQLAlchemy, `D1Connection`, `DuckDBConnection`, `SnowflakeConnection`) or custom SQL lexers/poolers inside this change; vendor-specific convenience presets can be added later as thin optional extras or external `entry_points` packages.
- Providing an ORM model layer, schema migration tool, or distributed cache server (Redis/Memcached) in base dependencies.
- Full `docs_app` user guides, Dual-mode Playwright E2E showcase, and deployment templates (delivered in Change 5, `feat-docs-webcompy-data-and-templates`).

## Impact

- **Prerequisite**: Change 1 (`feat-server-rpc-context-and-security`), Change 2 (`feat-rpc-binary-transport-and-streaming`), and Change 3 (`feat-webcompy-data-client-and-sqlite`) — all merged on `main`.
- `packages/webcompy-data-server` (new): `pyproject.toml`, `README.md`, `LICENSE`, `src/webcompy_data_server/{__init__.py, py.typed, config.py, secrets.py, registry.py, connection.py, dbapi.py, async_client.py, cache.py, plugin.py, tickets.py, testing.py}`.
- `packages/webcompy` & `packages/webcompy-cli`: Update `packages/webcompy/pyproject.toml` (`data-server` and `full` extras) and `packages/webcompy-cli/src/webcompy_cli/_dependency_resolver.py` (server-only package browser-bundle rejection).
- Workspace, CI & Scripts: Update root `pyproject.toml`, `uv.lock`, `scripts/bump_version.py`, `scripts/verify_built_distributions.py`, `scripts/check-docstrings.py`, `scripts/_api_surface.py`, `scripts/generate_api_reference.py`, `scripts/check_llms_docs.py`, `.github/workflows/ci.yml`, and `.github/workflows/release.yml`.
- `tests/` & `openspec/`: Unit and ASGI/WCPB integration tests for config, secrets, cache isolation, `DataServerPlugin`, `DBAPIConnection` / `SQLiteConnection`, and `AsyncClientConnection`, plus `SPEC_INDEX.md` and `webcompy-review` skill updates.
