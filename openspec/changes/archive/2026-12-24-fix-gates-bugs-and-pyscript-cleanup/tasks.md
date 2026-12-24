# Tasks

## 1. Mutation Gate Hardening

- [x] 1.1 Harden `[tool.mutmut]` and StrykerJS config guard comparisons in `scripts/check_protected_tests.py` to an explicit widening-only allowlist, add dynamic-import limitation note to `_check_python_file` docstring, update `tests/unit/test_check_protected_tests.py`, and verify `uv run python -m pytest tests/unit/test_check_protected_tests.py --tb=short` passes.
- [x] 1.2 Add `--count-tolerance` (default `0.10`) absolute `detected`/`total` drop enforcement with warning output in `scripts/check_mutation_floors.py`, add unit tests in `tests/unit/test_mutation_floors.py`, and verify `uv run python -m pytest tests/unit/test_mutation_floors.py --tb=short` passes.

## 2. Core Runtime Bug Fixes

- [x] 2.1 Narrow `repeat()` and `RepeatElement.__init__` `@overload` signatures and docstrings in `packages/webcompy/src/webcompy/elements/generators.py` and `packages/webcompy/src/webcompy/elements/types/_repeat.py` to the 3 runtime-matched forms, and verify `uv run pyright` and `uv run python -m pytest tests/unit/test_repeat.py tests/unit/test_dict_mutation.py tests/unit/test_keyed_repeat.py --tb=short` pass.
- [x] 2.2 Introduce `_ENCODE_FAILED` sentinel in `packages/webcompy/src/webcompy/hydration/_payload.py` so `None` values survive in `fetches`, `async_results`, and `signals`, add unit and acceptance round-trip tests in `tests/unit/test_hydration_payload_private.py` and `tests/acceptance/contracts/test_signal_value_transfer.py`, and verify those suites pass.
- [x] 2.3 Replace the raw truthiness parent guard in `packages/webcompy/src/webcompy/elements/types/_dynamic.py` (`_reposition_node`) with `_is_null_dom_node(parent)`, add falsy live/null parent tests in `tests/unit/test_switch_patch.py`, and verify `uv run python -m pytest tests/unit/test_switch_patch.py --tb=short` passes.

## 3. CLI, Config, Legacy Shims, and E2E Guard Fixes

- [x] 3.1 Validate `--property` upfront and handle `--property count` outside the element loop in `packages/webcompy-cli/src/webcompy_cli/_inspect.py` (`cmd_query`), add unit tests in `tests/unit/test_inspect_pyexec_unit.py`, and verify `uv run python -m pytest tests/unit/test_inspect_pyexec_unit.py --tb=short` passes.
- [x] 3.2 Merge module-level `lockfile_sync_config` inside `discover_config()` in `packages/webcompy-cli/src/webcompy_cli/_utils.py` with `LockfileSyncConfig` validation and `dataclasses.replace`, update its docstring, add tests in `tests/unit/test_config_discovery.py` and `tests/unit/test_lockfile_sync.py`, and verify both pass.
- [x] 3.3 Delete empty legacy shim packages `packages/webcompy/src/webcompy/testing/` and `packages/webcompy/src/webcompy/cli/`, update `docs_app/documents/server_testing.md`, add `ImportError` verification in `tests/unit/test_config_discovery.py`, and verify `python3 scripts/check-docstrings.py` and `uv run python -m pytest tests/unit/test_config_discovery.py --tb=short` pass.
- [x] 3.4 Add `WEBCOMPY_RUN_E2E=1` guidance to `e2e/conftest.py`, add a guard message check in `tests/unit/test_e2e_log_filename.py`, and verify `uv run python -m pytest tests/unit/test_e2e_log_filename.py --tb=short` passes.

## 4. Legacy PyScript Terminology and Dual-Run Bucket Cleanup

- [x] 4.1 Replace obsolete `PyScript` terminology with `Pyodide` across `packages/*/src` docstrings, CLI help, package READMEs, `docs_app/templates/home.py`, `docs_app/docs_search_index.py`, `docs_app/static/_demos/worker_matplotlib/app.py`, and `docs_app/documents/*.md` (preserving intentional legacy/compatibility references), regenerate `docs_app/documents/api_*.md` with `python3 scripts/generate_api_reference.py`, and verify `python3 scripts/generate_api_reference.py --check` and `python3 scripts/check_llms_docs.py` pass.
- [x] 4.2 Rename `"PyScript-only-fail"` to `"Browser-only-fail"` and `"pyscript_map"` to `"browser_map"` across `packages/webcompy-cli/src/webcompy_cli/_browser_probes.py`, `_version_sweep.py`, `tests/browser/conftest.py`, `tests/unit/test_browser_dualrun_sweep.py`, and `tests/unit/test_browser_version_sweep.py`, and verify `uv run python -m pytest tests/unit/test_browser_dualrun_sweep.py tests/unit/test_browser_version_sweep.py tests/unit/test_browser_probes_classifier.py --tb=short` passes.

## 5. Integration Verification

- [x] 5.1 Run full local CI checks (`ruff check`, `ruff format --check`, `pydoclint`, `check-browser-imports.py`, `pyright`, `pytest tests/`, `webcompy generate`, `openspec validate --strict`, `audit_specs.py --strict --check-legacy`, `check_protected_tests.py` modes, `check-docstrings.py`, `generate_api_reference.py --check`, `check-doc-spec-refs.py`, `check_llms_docs.py`, `bump_version.py --check`) and confirm all pass.
- [x] 5.2 Verify SSR and SSG builds in a real browser (checking `/`, docs pages, an interactive `repeat()` demo, zero console errors, and `inspect query --property count` returning `[0]` on unmatched selectors).
- [x] 5.3 Complete iterative `webcompy-review` review cycle until approved with zero Must-Fix or Should-Improve findings.

## Workflow follow-up

- Sync delta specs into `openspec/specs/`, clear `LEGACY_REQ_ALLOWLIST` in `scripts/audit_specs.py` (updating `tests/unit/test_audit_specs.py`), and archive `fix-gates-bugs-and-pyscript-cleanup` after the review cycle completes.
- Re-run full local CI verification after archive and draft the English PR title and body following `.github/PULL_REQUEST_TEMPLATE.md`.
