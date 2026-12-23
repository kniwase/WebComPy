# Proposal: Wave 9: Physically Separate Tests into 4 Layers (acceptance / invariants / unit / e2e)

- **Change ID**: `test-wave9-4layer-separation`
- **Wave / PR**: `wave-9` (PR 9-1)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

304 flat `test_*.py` files currently coexist directly under `tests/` alongside `tests/files/` (`3` files), `tests/conformance/` (`3` test files), and `tests/browser/` (`26` files), mixing public contract checks with private-helper tests while `tests/conftest.py` exposes private-import fixtures (`FakePyScript`, `_raw`, `_active_di_scope`) and 34 `tests/**/*.py` files (`21` flat files; `36` / `23` including `py-script`/`micropython`) still mention PyScript. Physically separating `tests/acceptance/api/`, `tests/acceptance/contracts/`, `tests/invariants/`, and `tests/unit/` establishes clear protection boundaries.

## What Changes

| Spec | Planned Disposition |
| :--- | :--- |
| `test-execution-paths-invariants` | Update (`INV-TESTPATH-*`) via delta spec to codify the 4-layer test layout (`tests/acceptance/{api,contracts}/`, `tests/invariants/`, `tests/unit/`, `tests/browser/`, `e2e/`), `runtime/tests/*.test.ts` Boundary C classification, and layer-isolated `conftest.py` rules |

## Known Issues Addressed

None directly addressed (test restructuring and invariant spec alignment only).

## Non-goals

- No new framework feature behavior or breaking public API changes.
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring the `specs/test-execution-paths-invariants/spec.md` delta and run `npx --no-install openspec validate --changes`.
- Run `uv run python -m pytest tests/ --tb=short` (confirming `0` flat `tests/test_*.py` files remain), `npm -w runtime run test`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, and `python3 scripts/check-browser-imports.py`.
- Run `python3 scripts/audit_specs.py --strict --only test-execution-paths-invariants --check-legacy` and `npx --no-install openspec validate --all --strict` after syncing the delta spec.
