# Tasks

> **Prerequisite**: Change 1 (`feat-server-rpc-context-and-security`), Change 2 (`feat-rpc-binary-transport-and-streaming`), and Change 3 (`feat-webcompy-data-client-and-sqlite`) are merged on `main`.

## 1. Workspace Package Scaffolding, CLI Guard & CI/Release Integration (`packages/webcompy-data-server`)

- [x] 1.1 Create `packages/webcompy-data-server/` (`pyproject.toml` depending at base only on lockstep `webcompy`, `webcompy-server`, and `webcompy-data` with optional extra `arrow = ["pyarrow>=17.0"]`; `README.md`; `LICENSE`; `src/webcompy_data_server/__init__.py`; `src/webcompy_data_server/py.typed`), and register `webcompy-data-server` in root `pyproject.toml`, `packages/webcompy/pyproject.toml` (`data-server` and `full` extras), and `uv.lock`.
- [x] 1.2 Update `packages/webcompy-cli/src/webcompy_cli/_dependency_resolver.py` to reject server-only workspace packages (`webcompy-data-server`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`) when declared in browser or worker `dependencies`, emitting an actionable error pointing to `webcompy-data`.
- [x] 1.3 Update `scripts/bump_version.py`, `scripts/verify_built_distributions.py`, `scripts/check-docstrings.py`, `scripts/_api_surface.py`, `.github/workflows/ci.yml`, and `.github/workflows/release.yml` (adding TestPyPI/PyPI OIDC publish jobs for `webcompy-data-server` ordered after `webcompy`, `webcompy-server`, and `webcompy-data`) and verify `python3 scripts/bump_version.py --check` passes.

## 2. Minimal `connections.toml` Loader & `SecretValue` (`config.py`, `secrets.py`)

- [x] 2.1 Implement `SecretValue`, `redact_dsn()`, and `load_secret_file()` in `packages/webcompy-data-server/src/webcompy_data_server/secrets.py` enforcing `"***"` `repr`/`str`/`format` masking, `TypeError` on `json.dumps`, constant-time equality, `*_file` secret loading, and POSIX group/other permission warnings (`strict_permissions=True` error escalation).
- [x] 2.2 Implement `ConnectionsConfig` and `load_connections_config()` in `config.py` using stdlib `tomllib` with optional discovery (`WEBCOMPY_CONNECTIONS_FILE` → `./connections.toml`), 3-tier precedence (`kwargs > WEBCOMPY_CONN_<NAME>__<FIELD> > connections.toml`), safe `${ENV}` / `${ENV:-default}` expansion, and fail-closed unknown-key validation.
- [x] 2.3 Add unit tests for `secrets.py` and `config.py` covering 3-tier precedence, fileless startup, `__` overrides, `${ENV:-default}` and missing-env errors, unknown-key rejection, `SecretValue` log/JSON non-exposure, DSN password redaction, and POSIX `*_file` permission checks.

## 3. `BaseConnection`, `ConnectorRegistry`, `ServerCacheStore`, `DataServerPlugin` & Test Doubles (`registry.py`, `connection.py`, `cache.py`, `plugin.py`, `tickets.py`, `testing.py`)

- [x] 3.1 Implement `ConnectorRegistry` (`register_connector`, lazy built-in loader, and `importlib.metadata.entry_points(group="webcompy_data.connectors")` discovery) in `registry.py` and `BaseConnection[TClient]` (`scope="singleton" | "request"`, `bind_query`, `bind_mutation`, `bind_streaming_query`, timeout enforcement, `healthcheck`, `close`) plus declarative import-time `bind_*` helpers and `DataServerPlugin.bind_*` in `connection.py` / `plugin.py`.
- [x] 3.2 Implement `ServerCacheStore` in `cache.py` keyed by `(conn_name, contract_name, principal_key, params_hash)` with singleflight deduplication, TTL expiration, tag/contract invalidation, mandatory `cache_scope="user"` on `scope="request"`, and fail-closed uncached execution when `principal_key` cannot be resolved.
- [x] 3.3 Implement `DataServerPlugin(ServerPlugin)` in `plugin.py` (startup validation, `server_scope` `inject_connection` provisioning, per-request `AsyncExitStack` teardown, driver exception DSN/SQL sanitization, reverse-order shutdown), `build_dataset_ticket()` in `tickets.py`, and Layer 1/2 `FakeConnection` + `InMemorySQLiteConnection` (`file_path=None, load_env=False` default) in `testing.py`, backed by ASGI + `test_rpc_context` + `WCPB` integration tests.

## 4. Universal PEP 249 `DBAPIConnection` & `AsyncClientConnection` (`dbapi.py`, `async_client.py`)

- [ ] 4.1 Implement `DBAPIConnectionProto`, `DBAPICursorProto`, `DBAPIConnection` (`type = "dbapi"`), and stdlib `SQLiteConnection` (`type = "sqlite"`) in `dbapi.py` supporting `factory` or pool `borrow` context managers, bounded `ThreadPoolExecutor` off-loop execution, transparent SQL/param passthrough, `cursor.description` row/dataclass mapping, commit/rollback on `bind_mutation`, `fetchmany(chunk_size)` streaming, and duck-typed Arrow IPC (`fetch_arrow_table` / `fetch_arrow_all` / `fetch_record_batch` / `fetch_arrow_batches` → `ArrowTableBytes` with lazy `pyarrow` import).
- [ ] 4.2 Implement `AsyncClientConnection[TClient]` (`type = "async_client"`) in `async_client.py` supporting `open_fn`, `close_fn`, `healthcheck_fn`, and optional per-request `request_scope_fn(client, ctx, exit_stack)` bound to `AsyncExitStack`.
- [ ] 4.3 Add unit and integration tests for `DBAPIConnection` / `SQLiteConnection` (factory, pool `borrow`, commit/rollback, chunk streaming, mock Arrow cursor → `WCPB` `ArrowTableBytes`, missing `pyarrow` error message) and `AsyncClientConnection` (async pool startup/shutdown, per-request `AsyncExitStack` teardown, `ServerCacheStore`, error sanitization).

## 5. Documentation, Spec Index Sync & Quality Verification

- [ ] 5.1 Update `scripts/generate_api_reference.py` and `scripts/check_llms_docs.py` to cover `webcompy_data_server`, add `webcompy_data_server` topic clusters to `docs_app/documents/api_data_packages.md`, review and update `docs_app/llms_preamble.md`, and verify `python3 scripts/generate_api_reference.py --check`, `python3 scripts/check_llms_docs.py`, and `python3 scripts/check-docstrings.py` pass.
- [ ] 5.2 Update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` to register `webcompy-data-server-core` and `webcompy-data-connectors` and update `package-topology`, `meta-package-extras`, `dependency-resolver`, and `release-process` mappings, and run `pytest`, `pyright`, `ruff`, and built-distribution smoke verification.
