# Tasks: Wave 12: Introduce Scoped Mutation Testing (mutmut & StrykerJS) for tier-2/tier-3 Calibration

- [ ] 1. Configure `mutmut` in `pyproject.toml` scoped to `tier-2`/`tier-3` core modules and `tests/acceptance/`.
- [ ] 2. Configure `StrykerJS` (`@stryker-mutator/core` + Vitest runner) in `runtime/` scoped to `runtime/src/` and `runtime/tests/`.
- [ ] 3. Run baseline calibration, strengthen weak assertions for top Survived Mutants until Mutation Score >= 80% on target modules.
- [ ] 4. Add a scheduled weekly Nightly workflow (`.github/workflows/mutation-nightly.yml`) uploading survived-mutant summaries.
