# Proposal: Wave 14: Atomize Mega-Requirement Specs into Single-Boundary Atomic Contracts (P1)

- **Change ID**: `docs-wave14-mega-req-atomization`
- **Wave / PR**: `wave-14` (PR 14-6)
- **Affected Behavior Boundaries**: `end-user`, `api`, `contract`

## Why

Per `openspec/config.yaml`, every requirement must follow "1 Requirement = 1 Boundary = 1 atomic contract". Eight specifications currently pack multi-class subsystems, mixed `api`/`contract` boundaries, and omitted public exports into 2–5 mega-requirements:
1. `indexed-db-storage` (2 reqs): mixes `IndexedDBPort`/`BrowserIndexedDBPort` (also falsely marking `close()` as `async`), `use_indexed_db`/`IndexedDBState`, write coalescing, quota/SSR fallback, and omits `get_indexed_db_port()`.
2. `file-io` (3 reqs): `REQ-FILEIO-003` packs three separate subsystems (`extract_files`/`FilePort`, `matches_accept`, and `download_*`/`DownloadPort`) into one requirement.
3. `ui-file-controls` (3 reqs): packs `field`/`value` binding, User Activation labels, nested `drag_depth`, Clear/`<input>.value` reset, `accept`/`on_reject`, orthogonal attributes, and `default`-slot replacement into 3 mega-requirements.
4. `single-file-html-output` (4 reqs): `REQ-SINGLEHTML-001` mixes bundle emission with 8 mutual-exclusion validation rules; `REQ-SINGLEHTML-002` mixes Base64 `inline:` decoding, `file://` storage fallback, and Blob Worker spawning.
5. `webcompy-data-core` (4 reqs), `webcompy-data-local-sync` (4 reqs), `webcompy-data-server-core` (5 reqs), `webcompy-data-connectors` (4 reqs): pack entire package subsystems and testing submodules (`webcompy_data.testing`, `webcompy_data_server.testing`), omit exported public constants/result types/functions (`get_indexed_db_port`, `get_query_cache`, `get_cache_persistence`, `load_secret_file`, `get_server_cache_store`, `inject_connection`, `bind_*`, etc.), conflate `SqliteWorkerConnection.bind_table_sync` method as a top-level function, and assign `contract` boundaries to public `api` helpers.

## What Changes

- Atomize all 8 specs (`indexed-db-storage`, `file-io`, `ui-file-controls`, `single-file-html-output`, `webcompy-data-core`, `webcompy-data-local-sync`, `webcompy-data-server-core`, `webcompy-data-connectors`) into single-boundary atomic requirements, preserving existing IDs (`001..00N`) for primary contracts and assigning trailing IDs to extracted child contracts.
- Refresh all 8 paired `-testing` specs with strict 1-to-1 `TEST-*` traceability and concrete equivalence/boundary `Boundary-Classes` (Check 11 compliant).
- Update `@pytest.mark.spec` tags on the 3 affected `tests/acceptance/` files (`test_files_api.py`, `test_file_ports_and_fakes.py`, `test_single_file_html.py`, plus `test_webcompy_data_server_config_and_secrets.py`) to point to the exact split child `TEST-*` IDs without changing any test logic or assertions.

## Known Issues Addressed

- Fixes `IndexedDBPort.close()` synchronous signature (`REQ-IDB-001`), clarifies `SqliteWorkerConnection.bind_table_sync` as a connection method (`REQ-DATASYNC-003`), and documents previously omitted public exports of `webcompy.storage`, `webcompy_data`, and `webcompy_data_server`.

## Non-goals

- No production or `docs_app/` code changes (`git diff --stat -- packages/ runtime/src/ docs_app/` stays empty).
- No changes to test assertions in `tests/acceptance/` (only `@pytest.mark.spec(...)` marker IDs are updated to match split child IDs alongside the `openspec/specs/` co-modification).
- No OpenSpec `schema fork`.

## Verification Strategy

- `npx --no-install openspec validate docs-wave14-mega-req-atomization --type change --strict` passes.
- Virtual-merge preview audit passes `python3 scripts/audit_specs.py --specs-root /tmp/opencode/spec-preview/docs-wave14-mega-req-atomization/specs --strict --only <all 16 caps> --check-legacy --extended` (all 13 checks including Check 11 = 0 issues!).
- `python3 scripts/check_protected_tests.py`, `python3 scripts/check_protected_tests.py --trace`, `uv run python -m pytest tests/acceptance/ -q`, `uv run ruff check .`, and `uv run pyright` pass.
