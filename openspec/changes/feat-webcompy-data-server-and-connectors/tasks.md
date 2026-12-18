# Tasks

> **Prerequisite**: Execute after Change 1 (`feat-server-rpc-context-and-security`), Change 2 (`feat-rpc-binary-transport-and-streaming`), and Change 3 (`feat-webcompy-data-client-and-sqlite`) are merged.

## 1. Workspace Package Scaffolding, CLI Guard & CI/Release Integration (`packages/webcompy-data-server`)

- [x] 1.1 Create `packages/webcompy-data-server/` (`pyproject.toml` depending at base on lockstep `webcompy`, `webcompy-server`, and `webcompy-data` with optional extras `sql`, `d1`, `duckdb`, `snowflake`, `arrow`, and `all`; `README.md`; `LICENSE`; `src/webcompy_data_server/__init__.py`; `src/webcompy_data_server/py.typed`), and register `webcompy-data-server` in root `pyproject.toml`, `packages/webcompy/pyproject.toml` (`data-server` and `full` extras), and `uv.lock`.
- [x] 1.2 Update `packages/webcompy-cli/src/webcompy_cli/_dependency_resolver.py` to reject server-only workspace packages (`webcompy-data-server`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`) when declared in browser or worker `dependencies`, emitting an actionable error pointing to `webcompy-data`.
- [x] 1.3 Update `scripts/bump_version.py`, `scripts/verify_built_distributions.py`, `scripts/check-docstrings.py`, `scripts/_api_surface.py`, `.github/workflows/ci.yml`, and `.github/workflows/release.yml` (adding TestPyPI/PyPI OIDC publish jobs for `webcompy-data-server` ordered after `webcompy`, `webcompy-server`, and `webcompy-data`) and verify `python3 scripts/bump_version.py --check` passes.

## 2. `connections.toml` Loader, Env Overrides & `SecretValue` (`config.py`, `secrets.py`)

- [x] 2.1 Implement `SecretValue`, `redact_dsn()`, and `load_secret_file()` in `packages/webcompy-data-server/src/webcompy_data_server/secrets.py` enforcing `"***"` `repr`/`str`/`format` masking, `TypeError` on `json.dumps`, constant-time equality, `*_file` mounted-secret loading, and POSIX group/world permission warnings (`strict_permissions=True` error escalation).
- [x] 2.2 Implement `ConnectionsConfig` and `load_connections_config()` in `config.py` using stdlib `tomllib` with discovery order (`WEBCOMPY_CONNECTIONS_FILE` → `./connections.toml` → `./.webcompy/connections.toml`), parent-relative path resolution, 5-tier precedence, `WEBCOMPY_CONN_<NAME>__<FIELD>[__<SUBFIELD>]` overrides (including fileless env-only startup), safe `${ENV}` / `${ENV:-default}` expansion, and fail-closed unknown-key validation.
- [x] 2.3 Add unit tests for `secrets.py` and `config.py` covering discovery precedence, fileless env-only startup, `__` nested overrides, `${ENV:-default}` and missing-env errors, unknown-key rejection, `SecretValue` log/JSON non-exposure, DSN password redaction, and POSIX `*_file` permission checks.

## 3. `BaseConnection`, `ConnectorRegistry`, `ServerCacheStore`, `DataServerPlugin` & Test Doubles (`registry.py`, `connection.py`, `cache.py`, `plugin.py`, `tickets.py`, `testing.py`)

- [ ] 3.1 Implement `ConnectorRegistry` (`register_connector`, lazy built-in loader, and `importlib.metadata.entry_points(group="webcompy_data.connectors")` discovery) in `registry.py` and `BaseConnection[TClient]` (`scope="singleton" | "request"`, `bind_query`, `bind_mutation`, `bind_streaming_query`, timeout enforcement, `healthcheck`, `close`) plus declarative import-time `bind_query` / `bind_mutation` / `bind_streaming_query(..., connection="default")` and `DataServerPlugin.bind_*` helpers (resolving `inject_connection(connection)` at call time and validating at `on_startup`) in `connection.py` / `plugin.py`.
- [ ] 3.2 Implement `ServerCacheStore` in `cache.py` keyed by `(conn_name, contract_name, principal_key, params_hash)` with singleflight deduplication, TTL expiration, tag/contract invalidation, mandatory `cache_scope="user"` on `scope="request"`, and fail-closed uncached execution when `principal_key` cannot be resolved.
- [ ] 3.3 Implement `DataServerPlugin(ServerPlugin)` in `plugin.py` (startup validation, `server_scope` `inject_connection` provisioning, per-request `AsyncExitStack` teardown, driver exception DSN/SQL sanitization, reverse-order shutdown), `build_dataset_ticket()` in `tickets.py`, and Layer 1/2 `FakeConnection` + `InMemorySQLiteConnection` (`file_path=None, load_env=False` default) in `testing.py`, backed by ASGI + `test_rpc_context` + `WCPB` integration tests.

## 4. Standard Relational & Edge SQL Connectors (`connectors/sql.py`, `connectors/d1.py`)

- [ ] 4.1 Implement `SQLConnection` (`type = "sql"`) in `connectors/sql.py` wrapping SQLAlchemy 2.x `AsyncEngine` with Writer `url` / Reader `read_url` automatic routing, `token_provider` + `do_connect` dynamic IAM/OAuth token refresh, `pool_pre_ping`/`pool_recycle`/`isolation_level`, per-request `rls_setup` bound to `AsyncExitStack`, server-side cursor streaming, and `.engine` / `.read_engine` / `.session()` escape hatches.
- [ ] 4.2 Implement `D1Connection` (`type = "d1"`) in `connectors/d1.py` over async `httpx.AsyncClient` supporting both `mode="rest_api"` (`account_id` / `database_id`) and `mode="worker_proxy"` (`endpoint_url`), `:param` to positional `?` prepared parameter binding, batch statements, and bounded idempotent query retry/backoff on HTTP `429`/`502`/`503`/`504`.
- [ ] 4.3 Add unit and integration tests for `SQLConnection` (using `sqlite+aiosqlite` and engine hooks to verify Writer/Reader split, `do_connect` dynamic token refresh, RLS transaction scoping, and cursor streaming) and `D1Connection` (using `httpx.MockTransport` across REST API and Worker Proxy modes, prepared params, and `429` retry vs non-retried mutations).

## 5. Standard Analytical & Cloud DWH Connectors (`connectors/duckdb.py`, `connectors/snowflake.py`)

- [ ] 5.1 Implement `DuckDBConnection` (`type = "duckdb"`) in `connectors/duckdb.py` with bounded `ThreadPoolExecutor` off-loop execution, `:memory:` / file / `read_only` / validated `pragmas` configuration, and zero-dict `ArrowTableBytes` / `ParquetBytes` unary and `StreamingQueryContract` batch extraction, plus unit/WCPB tests.
- [ ] 5.2 Implement `SnowflakeConnection` (`type = "snowflake"`) in `connectors/snowflake.py` with `auth_mode="auto" | "spcs_caller" | "spcs_oauth" | "keypair" | "pat" | "externalbrowser"` (forcing `scope="request"` and fail-closed `cache_scope="user"` on SPCS Restricted Caller's Rights), direct `fetch_arrow_all()` / `fetch_arrow_batches()` → `ArrowTableBytes` streaming, off-loop execution, and `.cursor()` / `.snowpark_session()` escape hatches, plus auth-resolution and mock-cursor Arrow tests.

## 6. Documentation, Spec Index Sync & Quality Verification

- [ ] 6.1 Update `scripts/generate_api_reference.py` and `scripts/check_llms_docs.py` to cover `webcompy_data_server`, add `webcompy_data_server` topic clusters to the `docs_app/documents/api_data_packages.md` skeleton introduced in Change 3, review and update `docs_app/llms_preamble.md`, and verify `python3 scripts/generate_api_reference.py --check`, `python3 scripts/check_llms_docs.py`, and `python3 scripts/check-docstrings.py` pass.
- [ ] 6.2 Update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` to register `webcompy-data-server-core` and `webcompy-data-connectors` and update `package-topology`, `meta-package-extras`, `dependency-resolver`, and `release-process` mappings, and run `pytest`, `pyright`, `ruff`, and built-distribution smoke verification.
