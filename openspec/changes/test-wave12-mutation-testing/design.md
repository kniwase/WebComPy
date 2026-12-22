# Design Notes: Wave 12: Introduce Scoped Mutation Testing (mutmut & StrykerJS) for tier-2/tier-3 Calibration

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- **Python workspace scoping (`mutmut`)**: Configure `[tool.mutmut]` in root `pyproject.toml` with explicit `paths_to_mutate` targeting deterministic `tier-2`/`tier-3` modules across the 6-package uv workspace (e.g., `packages/webcompy/src/webcompy/signal/`, `packages/webcompy/src/webcompy/router/`, `packages/webcompy/src/webcompy/template/`, `packages/webcompy/src/webcompy/hydration/`, `packages/webcompy/src/webcompy/rpc/_binary_codec.py`, `packages/webcompy/src/webcompy/ajax/_sse.py`, `packages/webcompy/src/webcompy/ajax/_serde.py`, `packages/webcompy-data/src/webcompy_data/`) and `tests_dir = "tests/acceptance/"`, adding `mutmut` to `[dependency-groups] dev` and updating `uv.lock`.
- **TypeScript workspace wiring (`StrykerJS`)**: Install `@stryker-mutator/core` and `@stryker-mutator/vitest-runner` into the `runtime` npm workspace (`npm install -w runtime -D ...`, updating root `package-lock.json`) and verify compatibility with `vitest` `4.1.12` in `runtime/package.json`.
- **Triage policy**: Scope strictly to `tier-2`/`tier-3` modules + `tests/acceptance/` and `runtime/tests/` (exclude Playwright E2E) on a weekly Nightly / pre-release calibration cadence. If a surviving mutant exposes a real implementation bug, file a GitHub Discussion per `CONTRIBUTING.md` rather than silently altering product code; document equivalent mutants explicitly in calibration notes.
