# Tasks

## 1. External Worker Package Discovery & Validation (`webcompy-cli.config` & `_lockfile_sync.py`)

- [x] 1.1 Update `WorkerBuildConfig` docstrings in `packages/webcompy-cli/src/webcompy_cli/config/_build_config.py` to document active `package_path` semantics (and sync API reference with `python3 scripts/generate_api_reference.py`), verifying `python3 scripts/check-docstrings.py` and `python3 scripts/check-browser-imports.py` pass.
- [x] 1.2 Implement `WorkerPackageLayout` and `resolve_worker_package_layouts()` in `packages/webcompy-cli/src/webcompy_cli/_lockfile_sync.py` supporting relative path resolution from `app_package_path`, layout discovery (`direct`, `src/<pkg>`, flat `<pkg>`), unambiguous package selection via entrypoint prefix and `[project].name`, pure-Python enforcement via `_is_pure_python_package()`, overlap rejection against `app_package_path`, and package-name clash checks against `"webcompy"` and `app_package_path.name`, and verify with unit tests in `tests/test_config_dataclasses.py` and `tests/test_lockfile_sync.py`.

## 2. External Worker `pyproject.toml` Dependency Resolution & `lock --sync`

- [x] 2.1 Update `resolve_worker_dependencies()` in `packages/webcompy-cli/src/webcompy_cli/_lockfile_sync.py` so workers with `package_path` read `[project.dependencies]` by default (or `[project.optional-dependencies.<group>]` when `dependencies_from` is set, failing fast on missing `pyproject.toml`/group), respect explicit `dependencies` overrides, filter framework/main/self package names (`webcompy`, `app_package_path.name`, worker package/project name), and persist only third-party dependencies in `webcompy-lock.json`; verify with unit tests in `tests/test_lockfile_sync.py` and `tests/test_lockfile.py`.
- [x] 2.2 Update `sync()` in `packages/webcompy-cli/src/webcompy_cli/_lockfile_sync.py` and `lock_command()` in `packages/webcompy-cli/src/webcompy_cli/_lock.py` so `webcompy lock --sync` inspects each external worker's own `pyproject.toml` using the same self/framework filter and optional-group handling, and verify with CLI lock tests in `tests/test_lockfile_sync.py`.

## 3. External Worker Archive Bundling (`_build.py`)

- [x] 3.1 Update `resolve_build_artifacts()` in `packages/webcompy-cli/src/webcompy_cli/_build.py` to iterate over the union of `lockfile.workers` and `worker_layouts`, prepending `(layout.pkg_name, layout.pkg_dir)` to `combined_worker_deps` (including workers with zero third-party dependencies) while deduplicating against `w_local_deps` / `w_cdn_deps` and excluding external sources from main `app-*.zip`/`.whl` and `extra_wheel_filenames`, and verify with unit tests in `tests/test_worker_cli_build.py`, `tests/test_prebuild_app.py`, and `tests/test_pwa_sw_generation.py`.

## 4. Static External Entrypoint Validation (`_workers.py`)

- [x] 4.1 Extend `_validate_entrypoint_source()` and `resolve_worker_scripts()` in `packages/webcompy-cli/src/webcompy_cli/_workers.py` to accept external worker package layouts, require matching external top-level package names, resolve the target source file under `layout.pkg_dir`, and run `ast.parse()` static verification (syntax validity, static attribute binding/re-export presence, and rejection of unguarded top-level `run_worker()` calls) without importing or executing worker modules on CPython, verifying with unit tests in `tests/test_worker_cli_build.py`.

## 5. Dev Server Watch Directories & Build/Server Integration (`_server.py`)

- [x] 5.1 Add `_collect_dev_reload_dirs()` in `packages/webcompy-cli/src/webcompy_cli/_server.py` and pass deduplicated resolved external worker package directories alongside `build_config.app_package_path` to `uvicorn.run(..., reload_dirs=...)` in `run_server()`, verifying with unit tests in `tests/test_worker_cli_build.py`.

## 6. End-to-End Multi-Package Chromium Verification (`e2e/core/test_web_workers.py`)

- [x] 6.1 Add Chromium Playwright E2E tests in `e2e/core/test_web_workers.py` covering a multi-package workspace layout (`shared_contracts` + `main_app` with empty main `dependencies` + external `chart_worker` package in `src/` layout with its own `pyproject.toml`) across `prod` SSR, `generate` SSG, `prebuild`, and `standalone=True` (`base_url="/sub/"`), verifying zero-`micropip` main startup, external worker execution, zero external CDN requests in standalone mode, and full `uv run pytest tests/` + `scripts/run-browser-tests.sh` + `scripts/run-e2e-tests.sh web-workers` passage.

## 7. Documentation, Spec Index, & Review Skill Synchronization

- [x] 7.1 Update `docs_app/llms_preamble.md` and regenerate `docs_app/documents/api_server_cli.md` / `docs_app/docs_search_index.py` for active `WorkerBuildConfig.package_path` semantics, verifying `uv run python scripts/check_llms_docs.py`, `uv run python scripts/generate_api_reference.py --check`, `uv run pydoclint packages/`, `uv run ruff check .`, and `uv run pyright` pass.
- [x] 7.2 Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` so file-to-spec mappings, Current Specs entries, and Critical Framework Invariants reflect external worker package resolution and static AST checks, and verify `python3 scripts/check-doc-spec-refs.py` passes.

## Workflow follow-up

- Run iterative repository review cycles (`webcompy-review` / `openspec-verify-change`) until zero actionable findings remain.
- Sync completed delta specs to `openspec/specs/` and archive `feat-worker-external-package` once implementation and all verifications pass.
