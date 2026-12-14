# Proposal: CPython `webcompy-data-server` Package — `connections.toml`, `SecretValue`, `ConnectorRegistry`, `ServerCacheStore`, `DataServerPlugin`, and Standard Database Connectors

## Why

With Server RPC request context, `ServerPlugin`, authenticated `Subscription` isolation, and CLI secret-file guards (`feat-server-rpc-context-and-security`), `WCPB` v1 zero-Base64 binary RPC framing and streaming (`feat-rpc-binary-transport-and-streaming`), and pure-Python client data contracts, `DataSource` DI, SWR caching, and `SqliteWorkerConnection` (`feat-webcompy-data-client-and-sqlite`) defined, WebComPy needs its CPython server-side counterpart to connect shared `QueryContract`, `MutationContract`, and `StreamingQueryContract` schemas to arbitrary production databases without coupling browser bundles to C extensions or vendor SDKs:

1. **Declarative, environment-overridable multi-database configuration (`connections.toml`)**: Production deployments across Docker/ECS, Kubernetes, Cloudflare, and closed-network containers need a standard `tomllib`-based configuration layer supporting `${ENV}` / `${ENV:-default}` substitution, `WEBCOMPY_CONN_<NAME>__<FIELD>` overrides, fileless env-only startup, `SecretValue` masking, and `*_file` mounted secrets with permission checks.
2. **Open plugin architecture (`BaseConnection` & `ConnectorRegistry`)**: Applications must not be locked into a single database vendor. A shared `BaseConnection[TClient]` contract and `importlib.metadata.entry_points(group="webcompy_data.connectors")` registry allow built-in and third-party connectors (BigQuery, ClickHouse, Turso/libSQL, Supabase, internal data services) to bind directly onto `ProcedureRegistry` with uniform `singleton` / `request` lifecycle management.
3. **Fail-closed multi-user server caching & credential-safe error handling**: Server-side query caching across authenticated users (`RpcRequestContext`) risks cross-user data leakage unless `scope="request"` / `cache_scope="user"` enforces per-principal cache partitioning and fails closed (bypassing cache) whenever a principal cannot be resolved. Likewise, raw driver exceptions often embed connection DSNs, hosts, or SQL text that must never leak to browser RPC responses.
4. **First-class connectors for OLTP RDBs, Edge SQL, Analytical OLAP, and Cloud DWH**: Validating `BaseConnection` against four distinct execution models in the same change prevents leaky abstractions:
   - Relational OLTP (`SQLConnection` via SQLAlchemy 2.x `AsyncEngine` for PostgreSQL, MySQL, AWS Aurora Writer/Reader endpoints + IAM `do_connect` token refresh + RLS).
   - Edge HTTP SQL (`D1Connection` for Cloudflare D1 REST API & high-throughput Worker Proxy modes, sharing SQLite SQL dialect parity with `SqliteWorkerConnection`).
   - In-process OLAP (`DuckDBConnection` with off-loop thread execution and zero-dict `ArrowTableBytes` extraction).
   - Cloud Data Warehouse (`SnowflakeConnection` with `auth_mode="auto"` SPCS Caller's Rights / OAuth / Key-Pair / PAT and direct `fetch_arrow_all()` / `fetch_arrow_batches()` streaming).
5. **Browserless Layer 1 & Layer 2 server verification**: Server handlers and caching policies need `FakeConnection` and `InMemorySQLiteConnection` test doubles isolated from host `connections.toml` and environment variables by default.

## What Changes

- **New CPython Server Workspace Package (`packages/webcompy-data-server`, `webcompy[data-server]`)**:
  - Add `packages/webcompy-data-server` (`webcompy_data_server`) depending at base only on lockstep `webcompy`, `webcompy-server`, and `webcompy-data` (plus Python 3.12+ stdlib), exposing optional driver extras `sql`, `d1`, `duckdb`, `snowflake`, `arrow`, and `all`.
  - Wire `webcompy-data-server` into workspace config, `webcompy[data-server]` / `webcompy[full]` extras, CLI browser-dependency guard (rejecting server-only packages from `WebComPyBuildConfig.dependencies`), lockstep version scripts, docstring/API-surface gates, and CI/release workflows.
- **`connections.toml` Loader, Env Overrides & `SecretValue` (`config.py`, `secrets.py`)**:
  - Implement stdlib `tomllib` config discovery (`WEBCOMPY_CONNECTIONS_FILE` → `./connections.toml` → `./.webcompy/connections.toml`), 5-tier precedence (`constructor kwargs > WEBCOMPY_CONN_<NAME>__<FIELD> env > connections.toml > opt-in external standard config > connector defaults`), `${ENV}` / `${ENV:-default}` expansion without `eval`, unknown-key startup validation, `SecretValue` (`repr`/`str` `"***"`, `json.dumps` `TypeError`, DSN password scrubbing), and `*_file` secret resolution with POSIX file permission checks.
- **`BaseConnection`, `ConnectorRegistry`, Fail-Closed `ServerCacheStore` & `DataServerPlugin` (`registry.py`, `connection.py`, `cache.py`, `plugin.py`, `tickets.py`)**:
  - Implement `BaseConnection[TClient]` (`scope="singleton" | "request"`, `bind_query`, `bind_mutation`, `bind_streaming_query`, `healthcheck`, `close`) and `ConnectorRegistry` (`register_connector`, `entry_points(group="webcompy_data.connectors")`).
  - Implement `ServerCacheStore` keyed by `(conn_name, contract_name, principal_key, params_hash)` with singleflight deduplication, TTL expiration, tag/contract invalidation, mandatory `cache_scope="user"` on `scope="request"` connections, and fail-closed uncached execution when `principal_key` is `None` or empty.
  - Implement `DataServerPlugin(ServerPlugin)` managing startup config validation, `server_scope` DI provisioning (`inject_connection`), per-request `AsyncExitStack` session teardown, driver exception sanitization, graceful reverse-order shutdown, and `DatasetTicket` presigned URL helper utilities.
- **Standard 4 Database Connectors (`connectors/{sql,d1,duckdb,snowflake}.py`) & Layer 1/2 Test Doubles (`testing.py`)**:
  - Implement `SQLConnection` (SQLAlchemy 2.x `AsyncEngine`, Writer `url` / Reader `read_url` split, `token_provider` IAM `do_connect` refresh, `pool_pre_ping`/`pool_recycle`/`isolation_level`, `rls_setup`, server-side cursor streaming, `.engine`/`.session()`).
  - Implement `D1Connection` (Cloudflare D1 async HTTP via `httpx`, `mode="rest_api" | "worker_proxy"`, mandatory prepared parameter arrays, idempotent query retry/backoff).
  - Implement `DuckDBConnection` (bounded thread-pool execution, `:memory:` / file / `read_only` / `pragmas`, zero-dict `ArrowTableBytes` / `ParquetBytes` and batch streaming).
  - Implement `SnowflakeConnection` (`auth_mode="auto"` SPCS Restricted Caller's Rights forcing `scope="request"` → SPCS OAuth → Key-Pair / PAT, `fetch_arrow_all()` / `fetch_arrow_batches()`, `.cursor()` / `.snowpark_session()`).
  - Provide `FakeConnection` and `InMemorySQLiteConnection` (defaulting to `file_path=None, load_env=False`).

## Capabilities

### New Capabilities

- `webcompy-data-server-core`: `connections.toml` loader and `__` env overrides, `SecretValue` and `*_file` secret protection, `BaseConnection` and `entry_points`-extensible `ConnectorRegistry`, fail-closed multi-tenant `ServerCacheStore`, `DataServerPlugin`, and Layer 1/2 `FakeConnection` / `InMemorySQLiteConnection`.
- `webcompy-data-connectors`: Standard database connectors (`SQLConnection` for PostgreSQL/MySQL/AWS Aurora, `D1Connection` for Cloudflare D1 REST API & Worker Proxy, `DuckDBConnection`, and `SnowflakeConnection`) with lazy optional-extra imports and `WCPB` columnar `ArrowTableBytes` / streaming integration.

### Modified Capabilities

- `package-topology`: Add `packages/webcompy-data-server` (`webcompy_data_server`) as a CPython server workspace package with optional driver extras.
- `meta-package-extras`: Add `webcompy[data-server]` extra and include `webcompy-data-server` in `webcompy[full]`.
- `dependency-resolver`: Reject server-only workspace distributions (`webcompy-data-server`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`) when mistakenly listed in browser or worker dependencies.
- `release-process`: Register `webcompy-data-server` in lockstep version checks (`scripts/bump_version.py`), distribution verification (`scripts/verify_built_distributions.py`), CI scope checks, and OIDC TestPyPI/PyPI publishing jobs.

## Known Issues Addressed

- **No New Globals / Multi-App Isolation (`_app_di_scope`, `_app_instance`)**: Connection instances, `ServerCacheStore`, and loaded `ConnectionsConfig` live strictly inside per-ASGI-app `server_scope` and per-request child `DIScope`s; `ConnectorRegistry` maps immutable connector type names to classes with isolated per-plugin overrides for tests.
- **Deterministic Async Resource Teardown (`BrowserHistoryPort.__del__` anti-pattern)**: Request-scoped connections, RLS transactions, server-side streaming cursors, and `httpx.AsyncClient` / `AsyncEngine` pools close deterministically via `contextlib.AsyncExitStack` and `DataServerPlugin.on_shutdown` without relying on `__del__`.
- **Unaddressed known issues**: Element-level `ReactiveList`/`ReactiveDict` granularity, MD5 component IDs, general VDOM diffing, and `BrowserHistoryPort.__del__` itself remain out of scope.

## Non-goals

- Bundling `webcompy-data-server` or native database C extensions into Pyodide or MicroPython browser archives (`webcompy-data-server` is strictly CPython server-side).
- Providing an ORM model layer or schema migration tool (teams use SQLite/SQL strings, SQLAlchemy Core/ORM via `SQLConnection.session()`, Alembic, or external migration pipelines).
- Bundling external distributed cache servers such as Redis or Memcached in base dependencies (`ServerCacheStore` defines a clean pluggable backend protocol with an in-memory TTL/LRU default).
- Full `docs_app` user guides, Dual-mode Playwright E2E showcase, and cloud IaC/deployment templates (delivered in Change 5, `feat-docs-webcompy-data-and-templates`).

## Impact

- **Prerequisite**: Change 1 (`feat-server-rpc-context-and-security`), Change 2 (`feat-rpc-binary-transport-and-streaming`), and Change 3 (`feat-webcompy-data-client-and-sqlite`).
- `packages/webcompy-data-server` (new): `pyproject.toml`, `README.md`, `LICENSE`, `src/webcompy_data_server/{__init__.py, py.typed, config.py, secrets.py, registry.py, connection.py, cache.py, plugin.py, tickets.py, testing.py, connectors/{__init__.py, sql.py, d1.py, duckdb.py, snowflake.py}}`.
- `packages/webcompy` & `packages/webcompy-cli`: Update `packages/webcompy/pyproject.toml` (`data-server` and `full` extras) and `packages/webcompy-cli/src/webcompy_cli/_dependency_resolver.py` (server-only package browser-bundle rejection).
- Workspace, CI & Scripts: Update root `pyproject.toml`, `uv.lock`, `scripts/bump_version.py`, `scripts/verify_built_distributions.py`, `scripts/check-docstrings.py`, `scripts/_api_surface.py`, `scripts/generate_api_reference.py`, `scripts/check_llms_docs.py`, `.github/workflows/ci.yml`, and `.github/workflows/release.yml`.
- `tests/` & `openspec/`: Unit and ASGI/WCPB integration tests for config, secrets, cache isolation, `DataServerPlugin`, and all 4 connectors, plus `SPEC_INDEX.md` and `webcompy-review` skill updates.
