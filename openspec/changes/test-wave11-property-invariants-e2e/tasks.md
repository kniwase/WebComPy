# Tasks: Wave 11: Add Hypothesis Property/Oracle Tests, Consolidate Invariants, and Slim Playwright E2E

- [ ] **T1a. Add `hypothesis` dependency and write Signal graph & List reconciliation Property/Oracle tests** (<= 2h): Add `hypothesis` to `[dependency-groups] dev` via `uv add --group dev hypothesis`, update `uv.lock`, and write Property / Stateful Oracle tests in `tests/acceptance/` for `tier-3` Signal graph (`reactive`, `effect`) and `list-reconciliation`.
  - Verification: `uv lock --check && uv run python -m pytest tests/acceptance/ -k "signal or reconciliation" --tb=short`
- [ ] **T1b. Write Property/Oracle tests for Router matching and WCPB/Transfer Codec** (<= 2h): Add Hypothesis Property / Stateful Oracle tests in `tests/acceptance/` for `router` matching and `transfer-codec` / `json-rpc` WCPB round-tripping.
  - Verification: `uv run python -m pytest tests/acceptance/ -k "router or codec or wcpb" --tb=short`
- [ ] **T2. Consolidate structural/governance tests into `tests/invariants/` (`INV-*`)** (<= 1.5h): Consolidate all architectural/invariant tests into `tests/invariants/` and map 1-to-1 to all `-invariants` specs (`INV-*`).
  - Verification: `uv run python -m pytest tests/invariants/ --tb=short && uv run pyright tests/invariants/`
- [ ] **T3. Demote replaceable E2E tests into `tests/acceptance/api/` and eliminate E2E skips** (<= 2h): Move UI/API/SSR checks replaceable by `webcompy-testing` FakePorts from `e2e/core/` and `e2e/docs/` into `tests/acceptance/api/`, separate `prod`-only / `static`-only checks cleanly so `0` permanent skips remain, and update `scripts/run-e2e-tests.sh` + `.github/workflows/ci.yml` matrices.
  - Verification: `uv run python -m pytest tests/ --tb=short && scripts/run-e2e-tests.sh --parallel`
- [ ] **T4. Remove `skip_specs: true`, author `docs-e2e` & `e2e-testing` delta specs, and archive** (<= 1h): Remove temporary `skip_specs: true` from `.openspec.yaml`, author delta specs under `specs/docs-e2e/spec.md` and `specs/e2e-testing/spec.md`, sync & archive the change, and sync `openspec/SPEC_INDEX.md` / `.agents/skills/webcompy-review/SKILL.md`.
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only docs-e2e e2e-testing --check-legacy && python3 scripts/check-doc-spec-refs.py && uv run ruff check .`
