# Tasks: Wave 12: Introduce Scoped Mutation Testing (mutmut & StrykerJS) for tier-2/tier-3 Calibration

- [x] **T1. Configure `mutmut` in `pyproject.toml` and `uv.lock` for workspace `tier-2`/`tier-3` cores** (<= 1.5h): Add `mutmut` via `uv add --group dev mutmut`, configure `[tool.mutmut]` with `source_paths`, `only_mutate`, and `pytest_add_cli_args_test_selection = ["tests/acceptance/"]` (run via `scripts/run-mutmut.sh` ephemeral `src/` symlinks), and verify `uv lock --check`.
  - Verification: `uv lock --check && uv run mutmut --version`
- [x] **T2. Configure `StrykerJS` in `runtime/` workspace and root `package-lock.json`** (<= 1.5h): Install `@stryker-mutator/core` and `@stryker-mutator/vitest-runner` in `runtime/` (`npm install -w runtime -D ...`), configure `runtime/stryker.config.mjs` scoped to `runtime/src/` and `runtime/tests/`, and verify Vitest `4.1.12` compatibility.
  - Verification: `npm -w runtime run test && npx -w runtime stryker run --dryRunOnly || npm -w runtime exec stryker -- --version`
- [x] **T3. Run Python & TypeScript mutation baselines and strengthen `tests/acceptance/` & `runtime/tests/` assertions** (<= 2h): Run `mutmut` and `StrykerJS`, strengthen weak assertions on top Survived Mutants, record calibrated per-module regression floors in `scripts/mutation_floors.json` (document equivalent mutants and modules remaining below 80%; file GitHub Discussions for any product bugs found without modifying `packages/` or `runtime/src/`).
  - Verification: `uv run python -m pytest tests/acceptance/ --tb=short && npm -w runtime run test && git diff --stat -- packages/ runtime/src/`
- [x] **T4. Add scheduled weekly Nightly workflow (`.github/workflows/mutation-nightly.yml`)** (<= 1h): Create `.github/workflows/mutation-nightly.yml` running `mutmut` and `StrykerJS` on a weekly cron + `workflow_dispatch` and uploading survived-mutant summary artifacts.
  - Verification: `python3 -c "import yaml; yaml.safe_load(open('.github/workflows/mutation-nightly.yml'))"`
- [x] **T5. Archive Change & verify clean repo checks** (<= 0.5h): Archive `test-wave12-mutation-testing` and confirm `ruff`, `pyright`, `runtime-check`, and `openspec validate` pass cleanly.
  - Verification: `npx --no-install openspec validate --all --strict && uv run ruff check . && uv run pyright && npm -w runtime run lint && npm -w runtime run typecheck`
