# Tasks: feat-cli-single-script-run-and-generate

## Phase 1: OpenSpec Specification
- [x] 1.1 Author proposal, design, tasks, and delta specs for `cli`, `cli-testing`, `single-file-html-output`, and `single-file-html-output-testing`.
  - Verify: `npx --no-install openspec validate --changes --strict && python3 scripts/audit_specs.py --strict --check-legacy`

## Phase 2: Flow `__module__` Fix & Single-Script Runner (2-commit TDD)
- [x] 2.1 Commit 1 (Red): Add `tests/unit/test_script_runner.py` covering target parsing (incl. Windows paths), PEP 723 dependency and `[tool.webcompy]` parsing/validation (all 9 keys, `bool` port rejection, unknown key fail-closed), host package exclusion, OS cache resolution, staging isolation, entrypoint discovery (`@define_component()`, `@define_flow_component()`, `with reactive_view:`, imported exclusion, `app` priority, `:Attr`, 0/2+ errors), precedence, cross-source `out`/`dist` override, and cleanup.
  - Verify: `uv run python -m pytest tests/unit/test_script_runner.py` (fails before implementation)
- [x] 2.2 Commit 2 (Green): Preserve `__module__` on `_async_setup` and `_sync_setup` in `packages/webcompy/src/webcompy/flow/_flow.py`, and implement private `packages/webcompy-cli/src/webcompy_cli/_script_runner.py` (not exported from `webcompy_cli/__init__.py`).
  - Verify: `uv run python -m pytest tests/unit/test_script_runner.py -v && uv run ruff check packages/webcompy/src/webcompy/flow/_flow.py packages/webcompy-cli/src/webcompy_cli/_script_runner.py tests/unit/test_script_runner.py && uv run ty check`

## Phase 3: CLI, Build, Generate, Server & Main Integration (2-commit TDD)
- [x] 3.1 Commit 1 (Red): Add `tests/unit/test_single_script_cli.py` and anti-tamper-compliant `tests/acceptance/cli/test_cli_single_script.py` (`TEST-CLI-057`..`063`, `TEST-SINGLEHTML-008`).
  - Verify: `uv run python -m pytest tests/unit/test_single_script_cli.py tests/acceptance/cli/test_cli_single_script.py` (fails before implementation)
- [x] 3.2 Commit 2 (Green): Add `init=False` `_modules_dir` and `_lockfile_path` to `WebComPyBuildConfig`, honor them in `_build.py`, extract `_add_build_override_args` and add `run` + extended `generate` flags/validation in `_argparser.py`, add safe direct-file and CWD-relative directory single-script output in `_generate.py`, add `run_script_server()` and reload re-staging in `_server.py`, and dispatch `command == "run"` in `packages/webcompy/src/webcompy/__main__.py`.
  - Verify: `uv run python -m pytest tests/unit/test_single_script_cli.py tests/acceptance/cli/test_cli_single_script.py -v && uv run python scripts/check_protected_tests.py --trace`

## Phase 4: Documentation, Invariant Test & Dual-Run Baseline
- [x] 4.1 Update `docs_app/documents/server_cli_reference.md` (`webcompy run` row, `### run` before `### start`, updated `### generate`), `installation.md`, `quickstart.md`, `basic_flow_ui.md`, `docs_app/templates/home.py`, `docs_app/llms_preamble.md`, `README.md`, `README.ja.md`, `packages/webcompy-cli/README.md`, and `openspec/SPEC_INDEX.md`.
- [x] 4.2 Regenerate and format `docs_app/docs_search_index.py`, update `tests/invariants/test_docs_cli_reference.py` for `run_section`, and refresh `tests/.dualrun/` baseline.
  - Verify: `uv run python scripts/check_llms_docs.py && uv run python scripts/check-doc-spec-refs.py && uv run python -m pytest tests/invariants/test_docs_cli_reference.py tests/invariants/test_docs_page.py tests/unit/test_browser_probes_classifier.py`

## Phase 5: 4-Layer Verification
- [x] 5.1 Run full static CI, OpenSpec, protected tests, and `pytest tests/`.
  - Verify: `uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run pydoclint packages/webcompy/src/webcompy/flow/_flow.py packages/webcompy-cli/src/webcompy_cli/ && uv run python scripts/check-docstrings.py && uv run python scripts/check-browser-imports.py && uv run python scripts/generate_api_reference.py --check && uv run python scripts/check-doc-spec-refs.py && uv run python scripts/check_llms_docs.py && uv run python scripts/check_protected_tests.py && uv run python scripts/check_protected_tests.py --trace && npx --no-install openspec validate --changes --strict && python3 scripts/audit_specs.py --strict --check-legacy && uv run python -m pytest tests/ --tb=short`
- [x] 5.2 Run real Chromium + Pyodide smoke verification (`webcompy inspect`) for single-script Flow UI `--single-file`, `with reactive_view:` `--single-file`, `webcompy run` hot reload targeting, and updated `docs_app` SSR/SSG pages under `.tmp/smoke-2b/`.
  - Verify: zero console errors, interactive DOM updates pass, unrelated sibling file edits do not trigger reload, and adjacent CWD files stay untouched.

## Phase 6: Review Loop, Spec Sync, Archive & PR Draft
- [x] 6.1 Run flat review cycles via fresh Antigravity `research` subagents (`webcompy-review` + EN/JA naturalness) until `approved` with 0 Must Fix and 0 Should Improve.
- [x] 6.2 Sync delta specs into `openspec/specs/`, archive the change, verify post-archive checks, run final post-archive flat review, write `.tmp/report-feat-cli-single-script-run-and-generate.md`, and present PR draft for user approval.
  - Verify: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --check-legacy && uv run python scripts/check_protected_tests.py --trace && uv run python scripts/check-doc-spec-refs.py && uv run python scripts/check_llms_docs.py && uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run python -m pytest tests/ --tb=short`
