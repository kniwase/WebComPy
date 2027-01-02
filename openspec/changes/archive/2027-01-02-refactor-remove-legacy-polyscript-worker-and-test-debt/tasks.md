# Tasks: `refactor-remove-legacy-polyscript-worker-and-test-debt`

## 1. OpenSpec Change
- [x] 1.1 Validate `refactor-remove-legacy-polyscript-worker-and-test-debt` artifacts strictly — verify: `npx --no-install openspec validate refactor-remove-legacy-polyscript-worker-and-test-debt --strict`

## 2. Remove Legacy Worker Fallback (2-Commit TDD)
- [x] 2.1 Commit 1 (Red): Migrate `tests/unit/test_worker_client_and_runtime.py` and `tests/unit/test_worker_peer_and_di.py` to `js.__webcompy_worker_host__.controlPort` and add missing-host / missing-`controlPort` `WebComPyException` test — verify: `uv run python -m pytest tests/unit/test_worker_client_and_runtime.py tests/unit/test_worker_peer_and_di.py` fails on missing-host assertion while `uv run ty check` passes
- [x] 2.2 Commit 2 (Green): Remove `polyscript.xworker` / `"wc_init"` fallback and unused `import sys` from `packages/webcompy/src/webcompy/worker/_runtime.py`, update `run_worker()` docstring, drop `"polyscript"` from `pyproject.toml`, and regenerate `docs_app/documents/api_core_data.md` — verify: `uv run python -m pytest tests/unit/test_worker_client_and_runtime.py tests/unit/test_worker_peer_and_di.py && uv run ty check && uv run pydoclint packages/webcompy/src/webcompy/worker/_runtime.py && uv run python scripts/generate_api_reference.py --check && python3 scripts/check_llms_docs.py`

## 3. Clean Script Comments & Dead Test Fakes
- [x] 3.1 Update stale PyScript comments/docstrings in `scripts/run-browser-tests.sh` and `scripts/check-browser-imports.py` (keeping `BROWSER_ONLY_MODULES` intact) and remove unused `FakePyScriptFfi` / `FakePyScript` / `FakeBrowserModule.pyscript` from `tests/unit/conftest.py` — verify: `python3 scripts/check-browser-imports.py && uv run python -m pytest tests/invariants/test_check_browser_imports.py`

## 4. Rename Legacy E2E & Browser Test Identifiers
- [x] 4.1 Rename `PYSCRIPT_INIT_TIMEOUT`, `PYSCRIPT_POLL_INTERVAL`, `_wait_for_pyscript_init`, and `test_pre_paint_cookie_theme_applies_before_pyscript_loads` across 19 E2E files — verify: `rg -n "PYSCRIPT_INIT_TIMEOUT|PYSCRIPT_POLL_INTERVAL|_wait_for_pyscript_init|before_pyscript_loads" e2e/` returns 0 hits
- [x] 4.2 Clean `PyWorker` and `test-pyscript.json` naming in `tests/browser/probes/test_probe_indexed_db.py`, `tests/browser/test_worker_executor_browser.py`, and `tests/browser/test_teleport_browser.py` — verify: `python3 scripts/check-browser-imports.py && uv run ruff check . && uv run ty check`

## 5. Verification, Review, Sync & Archive
- [x] 5.1 Run full static CI checks, `pytest tests/`, real Pyodide browser tests (`--probes` + worker/teleport tests), SSG build, and E2E tests (`prod` + `static`) — verify: all exit 0
- [x] 5.2 Run flat local reviews until 0 Must Fix and 0 Should Improve, sync specs into `openspec/specs/`, archive change, run post-archive checks + final review, and write `.tmp/report-refactor-legacy-pyscript-worker-and-test-debt.md` and `.tmp/pr-body-refactor-legacy-pyscript-worker-and-test-debt.md`
