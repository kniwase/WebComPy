# Tasks: Consolidate Data Packages into Core and Server

## 1. Move `webcompy-data` into `webcompy.data` (<= 2h)

- [x] **1.1 (Red)** Add failing tests asserting `webcompy.data` lazy PEP 562 export (`sqlite3` not imported on `import webcompy`), `webcompy.data.testing` doubles (`TEST-DATA-010`, `TEST-DATASYNC-004`), and 4-package workspace topology (`INV-PKGTOP-001`, `INV-PKGTOP-002`, `INV-PKGTOP-006`, `INV-PKGTOP-010`).
  - Verify: `uv run pytest tests/invariants/test_lazy_imports.py tests/invariants/test_package_topology.py tests/acceptance/api/test_webcompy_data_core.py tests/unit/test_webcompy_data_contracts_and_datasource.py` (expected Red before move).
- [x] **1.2 (Green)** Move `packages/webcompy-data/src/webcompy_data/` into `packages/webcompy/src/webcompy/data/`, register `data` in `webcompy/__init__.py` `__getattr__`, update internal imports to `webcompy.data`, and remove `packages/webcompy-data/`.
  - Verify: `uv run --no-sync pytest tests/invariants/test_lazy_imports.py tests/acceptance/api/test_webcompy_data_core.py tests/unit/test_webcompy_data_contracts_and_datasource.py tests/unit/test_webcompy_data_cache_and_hooks.py tests/unit/test_webcompy_data_sqlite_worker.py tests/unit/test_webcompy_data_sync_and_testing.py && uv run --no-sync pyright`

## 2. Move `webcompy-data-server` into `webcompy_server.data` (<= 2h)

- [x] **2.1 (Red)** Add failing tests asserting `webcompy_server.data` exports, `CONNECTOR_ENTRY_POINT_GROUP == "webcompy_server.data.connectors"` (`TEST-DATASRV-003`), `webcompy_server.data.testing` doubles (`TEST-DATASRV-010`), lazy `pyarrow` error message referencing `webcompy-server[arrow]` (`TEST-DATACTR-007`), and `webcompy-server[arrow]` / `webcompy[arrow]` optional extras (`INV-PKGTOP-003`, `INV-PKGTOP-010`).
  - Verify: `uv run --no-sync pytest tests/acceptance/api/test_webcompy_data_server_config_and_secrets.py tests/unit/test_webcompy_data_server_core.py tests/unit/test_webcompy_data_server_adapters.py tests/invariants/test_package_distribution.py tests/invariants/test_package_topology.py tests/invariants/test_release_scripts.py` (expected Red before move).
- [x] **2.2 (Green)** Move `packages/webcompy-data-server/src/webcompy_data_server/` into `packages/webcompy-server/src/webcompy_server/data/`, update root `pyproject.toml` workspace members, `packages/webcompy-server/pyproject.toml` (`arrow = ["pyarrow>=17.0"]`), and `packages/webcompy/pyproject.toml` (`server`, `cli`, `testing`, `arrow`, `all`), remove `packages/webcompy-data-server/`, run `uv lock`, verify `packages/webcompy/src/webcompy/_version.py` parity, and update lockstep release scripts (`scripts/bump_version.py`, `scripts/changelog_section.py`, `scripts/verify_built_distributions.py`) and CI/release workflows (`INV-RELEASE-002`..`005`).
  - Verify: `uv run pytest tests/acceptance/api/test_webcompy_data_server_config_and_secrets.py tests/unit/test_webcompy_data_server_core.py tests/unit/test_webcompy_data_server_adapters.py tests/invariants/test_package_distribution.py tests/invariants/test_package_topology.py tests/invariants/test_release_scripts.py tests/invariants/test_lazy_imports.py && uv run pyright`

## 3. Worker `.zip` UI Pruning & Dependency Resolver Update (<= 2h)

- [x] **3.1 (Red)** Add failing tests for 4-package server-only rejection (`TEST-DEPRES-012`) and worker `.zip` `webcompy/ui/` pruning across direct and transitive import forms (`TEST-DEPRES-013`).
  - Verify: `uv run pytest tests/unit/test_dependency_resolver.py tests/unit/test_wheel_builder.py tests/unit/test_worker_cli_build.py tests/acceptance/contracts/test_dependency_resolver_consolidation.py` (expected Red).
- [x] **3.2 (Green)** Update server-only package list in dependency resolver and implement AST-based `webcompy/ui/` exclusion in worker archive packaging when `webcompy.ui` is unreferenced.
  - Verify: `uv run pytest tests/unit/test_dependency_resolver.py tests/unit/test_wheel_builder.py tests/unit/test_worker_cli_build.py tests/unit/test_prebuild_manifest.py tests/unit/test_prebuild_app.py tests/unit/test_pwa_sw_generation.py tests/acceptance/contracts/test_dependency_resolver_consolidation.py tests/acceptance/contracts/test_html_generation.py tests/acceptance/contracts/test_single_file_html.py && uv run pyright`

## 4. Docs, Demos, Governance Sync & Full Suite Verification (<= 1.5h)

- [x] **4.1** Migrate all references in `docs_app/` (including removing `webcompy_data.zip` from `local_sqlite_analytics` demo per `REQ-DEMOISO-003`/`016`), `templates/`, CI workflows, and `scripts/` from `webcompy_data` / `webcompy_data_server` to `webcompy.data` / `webcompy_server.data`.
- [x] **4.2** Update `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/llms_preamble.md`, `docs_app/_llms.py`, `scripts/check_llms_docs.py`, `scripts/check-docstrings.py`, and `scripts/generate_api_reference.py` to reflect the 4-package topology (`INV-DOCSTR-001`, `REQ-DOCSAPI-005`, `REQ-DOCSLLMS-005`, `REQ-DOCSLLMS-007`).
  - Verify: `uv run python scripts/check-docstrings.py && uv run python scripts/generate_api_reference.py --check && uv run python scripts/check_llms_docs.py && uv run python scripts/audit_specs.py --strict --check-legacy && uv run pytest && uv run ruff check && uv run pyright`
