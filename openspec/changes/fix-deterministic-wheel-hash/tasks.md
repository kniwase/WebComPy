# Tasks

## 1. Deterministic Wheel Builder Implementation

- [x] 1.1 Update `_ALWAYS_PRUNED_DIRS` in `packages/webcompy-cli/src/webcompy_cli/_wheel_builder.py` to include `".venv"` and `"venv"`, and enforce sorted directory (`dirs[:]`) and filename iteration in `_discover_packages()` and `_collect_package_files()` returning lexicographically sorted `(filepath, arc_path)` entries; verify `_discover_packages` and `_collect_package_files` unit tests pass.
- [x] 1.2 Normalize `ZipInfo` metadata in `_write_zip_entry()` (`create_system=3`, `external_attr=0o100644 << 16`, `date_time=(1980, 1, 1, 0, 0, 0)`, `compress_type=zipfile.ZIP_DEFLATED`); verify archive entry metadata inspection in `tests/test_wheel_builder.py`.
- [x] 1.3 Implement `_compute_canonical_wheel_hash()` and `_write_wheel_archive()`, refactor `make_wheel()`, `make_bundled_wheel()`, `make_browser_webcompy_wheel()`, and `make_webcompy_app_package()` to deduplicate and sort all payload entries (including `extra_files`) by `arc_path` in a single pass, and remove `_content_hash_wheel()`; verify all existing `make_*` callers and `tests/test_wheel_builder.py` pass without signature changes.

## 2. Adjacent Build & Static Asset Enumeration Alignment

- [x] 2.1 Add `".venv"` and `"venv"` to `_ALWAYS_EXCLUDED_NAMES` in `packages/webcompy-cli/src/webcompy_cli/_build.py` and sort `temp_path.iterdir()` when populating `app_package_files`; verify `_detect_resources` and `BuildArtifacts` tests pass.
- [x] 2.2 Update `_list_up_files()` and `get_static_files()` in `packages/webcompy-cli/src/webcompy_cli/_static_files.py` to traverse and return POSIX relative paths in sorted order; verify static file enumeration returns a canonically sorted tuple regardless of filesystem entry order.
- [x] 2.3 Update `copy_static_files()` and `materialize_build_assets()` in `packages/webcompy-cli/src/webcompy_cli/_output.py` to iterate and return entries (`app_package_files`, `wasm_asset_files`, `runtime_asset_files`, `resource_allow_list`, `get_styles_files()`) in sorted order, ensuring public docstrings under `packages/*/src` match the updated behavior; verify build artifact materialization tests pass.

## 3. Unit Tests for Determinism and Exclusions

- [x] 3.1 Expand `tests/test_wheel_builder.py` to test determinism under mocked reversed/shuffled `os.walk()` output for multi-file packages, byte-identical output and hashes across `bundled_deps` permutations, invariance of `make_browser_webcompy_wheel()` and `make_webcompy_app_package()` to `version` / `app_version`, normalized `ZipInfo` fields (`create_system`, `external_attr`, `date_time`), canonical sorted order of archive entries and `RECORD`, and `.venv` / `venv` pruning; verify with `uv run python -m pytest tests/test_wheel_builder.py`.
- [x] 3.2 Add tests in `tests/test_detect_resources.py` and static/build artifact tests verifying `.venv` / `venv` exclusion in resource detection, deterministic sorted output of `get_static_files()` / `copy_static_files()` under mocked shuffled `iterdir()`, and deterministic `app_package_files` / materialized build output; verify with `uv run python -m pytest tests/test_detect_resources.py tests/test_build_wheels.py tests/test_build_artifacts.py`.

## 4. Specification, Governance & Docstring Sync

- [x] 4.1 Review and update `openspec/SPEC_INDEX.md` (`wheel-builder`, `ssg-via-ssr`, `cli` entries if descriptions need refinement) and `.agents/skills/webcompy-review/SKILL.md` to confirm File -> Spec mapping and invariants remain accurate, and confirm `docs_app/llms_preamble.md` requires no changes; verify `python3 scripts/check-doc-spec-refs.py` and `python3 scripts/check_llms_docs.py` exit 0.

## 5. Local CI & End-to-End Build Verification

- [ ] 5.1 Run static and docstring checks (`uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `python3 scripts/check-docstrings.py`, `uv run pydoclint packages/`, and `openspec validate --strict`) and resolve any issues until all pass cleanly.
- [ ] 5.2 Run unit test suite (`uv run python -m pytest tests/ --tb=short`) and execute two separate `uv run python -m webcompy generate --config docs_app.webcompy_config` builds (clean `dist/` between runs) to verify identical `webcompy-0+sha.*.whl` and `docs_app-0+sha.*.whl` filenames and SHA-256 digests.
