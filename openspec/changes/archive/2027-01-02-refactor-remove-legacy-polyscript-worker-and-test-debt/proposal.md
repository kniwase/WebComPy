# Proposal: Remove Legacy `polyscript.xworker` Worker Fallback and Remaining Test Debt

## Summary

Remove the obsolete `polyscript.xworker` / `"wc_init"` fallback from `run_worker()` so Pyodide Web Workers fail closed with `WebComPyException` when `globalThis.__webcompy_worker_host__` or its `controlPort` is absent, drop `"polyscript"` from `pyproject.toml` `[tool.ty.analysis].allowed-unresolved-imports`, regenerate `docs_app/documents/api_core_data.md`, and clean up the remaining legacy PyScript / `PyWorker` comments, dead test fakes, and test/E2E helper identifiers.

## Motivation

- `REQ-TSRT-009` already limits plain `<script type="py">` compatibility to main-thread `app.run()` without Web Workers; worker spawning always requires `globalThis.__webcompy_host__.workerHost` and `globalThis.__webcompy_worker_host__`.
- Keeping the unreachable `polyscript.xworker` / `"wc_init"` fallback in `webcompy.worker` keeps `"polyscript"` allowlisted in `pyproject.toml`, leaks obsolete fallback instructions into the generated API reference (`docs_app/documents/api_core_data.md`), and forces unit tests to mock a retired module.
- Obsolete PyScript comments in `scripts/`, dead `FakePyScript*` classes in `tests/unit/conftest.py`, `PYSCRIPT_*` / `_wait_for_pyscript_init` helper names across 19 E2E files, and `PyWorker` / `test-pyscript.json` names in 3 browser tests obscure the current Pyodide runtime architecture.

## Behavior Boundaries Affected

- `contract`: `run_worker()` requires `globalThis.__webcompy_worker_host__` and its `controlPort` and raises `WebComPyException` if either is absent.
- `api`: `run_worker()` docstring and generated API reference drop the retired `polyscript.xworker` fallback description.

## Known Issues Addressed

None. This change does not touch component ID hashing, `BrowserHistoryPort` teardown, or module-level browser fallbacks.

## Non-goals

- No changes to the plain `<script type="py">` main-thread fallback (`REQ-TSRT-009` / `e2e/core/test_runtime_local.py`).
- No changes to intentional rejection/import guards (`BROWSER_ONLY_MODULES`, lockfile v2 rejection, prebuild retired-field rejection, `scripts/audit_specs.py`, `scripts/check-doc-spec-refs.py`).
- No changes to conditional `micropip` fallback inside `runtime/src/core/pyodide-loader.ts`.
- No changes to protected test layers (`tests/acceptance/`, `tests/invariants/`, `runtime/tests/`) or `[tool.mutmut]` in `pyproject.toml`.
