## MODIFIED Requirements

### Requirement: E2E collection requires opt-in [INV-TESTPATH-003]

- **Boundary**: `contract`
- **Scope**: `e2e/conftest.py` (`WEBCOMPY_RUN_E2E` guard)

E2E collection SHALL require the opt-in environment variable set to `1`. Without it, collection SHALL abort with a usage error naming both the canonical runner script (with example invocations) and `WEBCOMPY_RUN_E2E=1` for direct pytest runs, before any fixture initializes and without launching a browser or server.

#### Scenario: [Contract] Direct invocation without opt-in aborts

- **WHEN** a developer runs pytest on the E2E directory without the opt-in variable
- **THEN** collection SHALL abort with a usage error naming the runner script, example invocations, and `WEBCOMPY_RUN_E2E=1`

#### Scenario: [Contract] Direct invocation with opt-in proceeds

- **WHEN** a developer sets the opt-in variable and runs one E2E file
- **THEN** collection SHALL proceed and E2E fixtures SHALL function

### Requirement: Property, oracle, and scoped mutation suites verify core invariants [INV-TESTPATH-012]

- **Boundary**: `contract`
- **Scope**: `tests/acceptance/`, `pyproject.toml`, `scripts/run-mutmut.sh`, `scripts/check_mutation_floors.py`, `runtime/stryker.config.mjs`

Property/oracle suites SHALL live in acceptance. Mutation testing SHALL run `mutmut` and StrykerJS weekly/manually, publish scores, and fail nightly runs below percent floors or beyond `10%` default count tolerance, warning on smaller drops without blocking PRs.

#### Scenario: [Contract] Scoped mutation configuration targets protected acceptance and runtime suites

- **WHEN** mutation runners or the nightly mutation workflow invoke `mutmut` and StrykerJS
- **THEN** mutations SHALL run against configured core modules using `tests/acceptance/` and `runtime/tests/`, publish score tables, upload survived-mutant summaries, and fail the nightly job on percent floor regression or count shrinkage beyond tolerance

### Requirement: Protected-test anti-tampering, traceability, and diff-guard CI gates [INV-TESTPATH-013]

- **Boundary**: `contract`
- **Scope**: `scripts/check_protected_tests.py`, guarded baseline/floor/mutation configs, `.github/workflows/ci.yml`

CI SHALL run anti-tamper always, `--trace` against the non-increasing baseline, and `--guard` on protected or guarded-config edits. The guard SHALL require matching specs or `approved-protected-test-edit`, including for untagged/deleted files, added baseline IDs, weakened floors, and any non-allowlisted mutation-config key diff.

#### Scenario: [Contract] Unapproved protected-layer edit fails the CI guard

- **WHEN** a pull request modifies files under `tests/acceptance/`, `tests/invariants/`, or `runtime/tests/` without a co-modified matching capability spec under `openspec/specs/` or `openspec/changes/<id>/specs/` and without the `approved-protected-test-edit` label
- **THEN** the guard check SHALL exit non-zero and block the pull request

#### Scenario: [Contract] Approved or spec-backed protected-layer edit passes the CI guard

- **WHEN** a pull request modifying protected tests also modifies a matching capability spec under `openspec/specs/` or an active change delta under `openspec/changes/<id>/specs/`, or carries the `approved-protected-test-edit` label
- **THEN** the guard check SHALL pass with zero exit status

#### Scenario: [Contract] Unrelated spec edit or new uncovered ID fails CI

- **WHEN** a pull request modifies protected tests alongside only an unrelated capability spec, or introduces an uncovered `TEST-*` or `INV-*` ID absent from the committed baseline
- **THEN** the guard or traceability check SHALL exit non-zero

#### Scenario: [Contract] Unapproved baseline or floor weakening fails the CI guard

- **WHEN** a pull request adds uncovered IDs to `tests/.trace-baseline.json`, lowers or removes recorded floor percentages or `detected`/`total` counts in `scripts/mutation_floors.json` (including Stryker overall counts), changes any mutmut target `prefixes` set in `scripts/mutation_floors.json`, modifies any non-allowlisted key or narrows scope in `pyproject.toml` `[tool.mutmut]` or `runtime/stryker.config.mjs` (or makes those configs unparseable) compared with the base revision, even alongside a co-modified matching capability spec
- **THEN** the guard check SHALL exit non-zero unless the `approved-protected-test-edit` label is present

#### Scenario: [Contract] Baseline tightening or floor raising passes the CI guard

- **WHEN** a pull request only removes uncovered IDs from `tests/.trace-baseline.json`, raises recorded floor values and counts in `scripts/mutation_floors.json` without changing mutmut `prefixes`, applies only allowlisted widening edits in `pyproject.toml` `[tool.mutmut]` or `runtime/stryker.config.mjs`, or edits unrelated `pyproject.toml` sections compared with the base revision
- **THEN** the guard check SHALL pass without requiring the approval label

#### Scenario: [Contract] Guarded baseline and floor edits trigger the guard check

- **WHEN** a pull request modifies `tests/.trace-baseline.json`, `scripts/mutation_floors.json`, `pyproject.toml`, or `runtime/stryker.config.mjs`
- **THEN** CI SHALL evaluate protected-test changes as true and run the `--guard` check

#### Scenario: [Contract] Root workspace manifest changes trigger runtime checks

- **WHEN** a pull request changes root `package.json` or `package-lock.json`
- **THEN** CI SHALL evaluate runtime changes as true and run the TypeScript runtime lint, typecheck, test, and build checks
