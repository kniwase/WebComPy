# Proposal: Wave 12: Introduce Scoped Mutation Testing (mutmut & StrykerJS) for tier-2/tier-3 Calibration

- **Change ID**: `test-wave12-mutation-testing`
- **Wave / PR**: `wave-12` (PR 12-1)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

Line coverage does not verify whether acceptance tests actually reject regressions. Scoped mutation testing (`mutmut` for Python across `packages/*/src/` and `StrykerJS` for TypeScript `runtime/`) establishes deterministic per-module calibration baselines enforced as regression floors via `scripts/mutation_floors.json` and `scripts/check_mutation_floors.py`.

## What Changes

_No existing behavior specs directly refactored in this change (see tasks below)._

## Known Issues Addressed

None directly addressed (test calibration).

## Non-goals

- No new framework feature behavior or breaking public API changes.
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).

## Verification Strategy

- Verify `uv lock --check` after adding `mutmut` and confirm `scripts/run-mutmut.sh` executes cleanly against `tier-2`/`tier-3` modules under `packages/*/src/` and `tests/acceptance/`.
- Verify root `package-lock.json` sync and `StrykerJS` (`@stryker-mutator/core` + `@stryker-mutator/vitest-runner`) execution against `runtime/src/` and `runtime/tests/` (Vitest 4.x).
- Record calibrated per-module baselines in `scripts/mutation_floors.json`, confirm `.github/workflows/mutation-nightly.yml` parses cleanly and enforces floors via `scripts/check_mutation_floors.py`, and confirm `git diff --stat -- packages/ runtime/src/` remains empty.
