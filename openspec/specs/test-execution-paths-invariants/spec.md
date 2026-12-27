# test-execution-paths-invariants Specification

## Purpose

Permanent test-execution-path invariants: the four physical test layers (acceptance, invariants, unit, browser) plus the separate E2E tree are the default discovery target layout, E2E and browser tiers require opt-in environment variables, canonical runner scripts set those gates, the conformance harness runs in the unit tier, layer conftest files are isolated by fixture privilege, and the TypeScript runtime tests are protected Boundary C contract tests.

## Requirements


### Requirement: Non-browser test layers are the default pytest discovery target [INV-TESTPATH-001]

- **Boundary**: `contract`
- **Scope**: `pyproject.toml` (`[tool.pytest.ini_options] testpaths`)

Default pytest invocations without path arguments SHALL discover all non-browser test layers under the test root (acceptance, invariants, unit, and conformance). The browser tier SHALL be excluded from default discovery unless explicitly selected by path, and no flat test module SHALL remain directly under the test root.

#### Scenario: [Contract] Bare invocation discovers non-browser test root layers only

- **WHEN** a developer runs pytest without path arguments
- **THEN** acceptance, invariants, unit, and conformance files under the test root SHALL be discovered and no E2E or browser-tier test SHALL be collected

#### Scenario: [Contract] Explicit unit file runs alone

- **WHEN** a developer runs pytest on one unit test file
- **THEN** only that file SHALL run

### Requirement: E2E tests reside in a physically separate directory [INV-TESTPATH-002]

- **Boundary**: `contract`
- **Scope**: `e2e/core/`, `e2e/docs/`, `e2e/conftest.py`

E2E tests SHALL reside under a top-level directory separate from unit tests, with framework tests and docs tests in their own subdirectories. That directory SHALL NOT be listed in the default test paths.

#### Scenario: [Contract] E2E tests are never discovered by default

- **WHEN** a developer runs pytest without path arguments
- **THEN** no E2E file SHALL be collected and no browser or server setup SHALL be attempted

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

### Requirement: E2E runner script is the canonical entry point [INV-TESTPATH-004]

- **Boundary**: `contract`
- **Scope**: `scripts/run-e2e-tests.sh`

The E2E runner script SHALL be the canonical entry point, SHALL set the opt-in variable for every spawned pytest invocation, and SHALL accept group names plus serving-mode, console-level, and parallel options over both E2E suites.

#### Scenario: [Contract] Script invocation passes the guard

- **WHEN** a developer runs the E2E script for one group
- **THEN** the subprocess SHALL receive the opt-in variable and the group SHALL run in its configured serving modes (both modes by default, or only the scoped mode for mode-scoped groups)

#### Scenario: [Contract] CDN-dependent E2E groups remain opt-in locally and non-blocking in PR CI

- **WHEN** the E2E script runs without `--include-cdn` or pull-request CI executes blocking E2E jobs
- **THEN** CDN-dependent groups SHALL require `--include-cdn` locally and SHALL run in the non-blocking CDN E2E CI job so regressions surface in CI job logs and manual runs without blocking pull requests on external CDN outages

### Requirement: Conformance harness runs in the unit tier [INV-TESTPATH-005]

- **Boundary**: `contract`
- **Scope**: `tests/conformance/`

The conformance harness SHALL be collected by the default unit invocation without a browser, real-time network access, or the E2E opt-in, caching its specification input locally after first use. Browser parity scenarios SHALL live in the E2E tier.

#### Scenario: [Contract] Default discovery includes conformance

- **WHEN** the unit suite runs without environment flags
- **THEN** conformance examples SHALL be collected and executed from cache when present

### Requirement: Browser tier resides apart and requires opt-in [INV-TESTPATH-006]

- **Boundary**: `contract`
- **Scope**: `tests/browser/` (`WEBCOMPY_RUN_BROWSER` gate)

Browser tests SHALL reside in their own directory excluded from bare default discovery. Collection SHALL require the browser opt-in variable; without it collection SHALL skip or abort that subtree naming the canonical runner, without launching a browser or harness server.

#### Scenario: [Contract] Browser tier is not discovered by default

- **WHEN** pytest runs without the browser opt-in and without an explicit browser path
- **THEN** no browser-tier file SHALL be collected and no harness SHALL start

#### Scenario: [Contract] Browser tier runs with opt-in

- **WHEN** a developer sets the browser opt-in and selects one browser test file
- **THEN** collection SHALL proceed and the harness session SHALL establish before the first test

### Requirement: Browser runner script is the canonical entry point [INV-TESTPATH-007]

- **Boundary**: `contract`
- **Scope**: `scripts/run-browser-tests.sh`

The browser runner script SHALL be the canonical browser-tier entry point, SHALL set the opt-in variable in the pytest subprocess, SHALL forward path and selection arguments, and SHALL run the whole session against one harness boot unless a crash forces restart.

#### Scenario: [Contract] Script invocation runs the browser tier

- **WHEN** a developer runs the browser script with a path and filter
- **THEN** the subprocess SHALL receive the opt-in variable with arguments forwarded and tests SHALL run in one session

### Requirement: Four physical test layers hold acceptance, invariant, and unit tests [INV-TESTPATH-008]

- **Boundary**: `contract`
- **Scope**: `tests/acceptance/`, `tests/invariants/`, `tests/unit/`

Python tests SHALL be separated into acceptance, invariant, and unit layers with no flat modules under the test root. Public checks SHALL live in acceptance, governance checks in invariants, and internal checks in unit.

#### Scenario: [Contract] No flat test modules remain

- **WHEN** the test root is listed after migration
- **THEN** every Python test module SHALL be inside a layer directory, the browser directory, or the conformance directory

#### Scenario: [Contract] Layer discovery runs under the default invocation

- **WHEN** a developer runs pytest without path arguments
- **THEN** acceptance, invariant, unit, and conformance tests SHALL all be collected while browser-tier tests are excluded

### Requirement: Layer conftest isolation and runtime contract tests [INV-TESTPATH-009]

- **Boundary**: `contract`
- **Scope**: layer conftest files, `runtime/tests/`

The root conftest SHALL hold only collection exclusion and safe state reset. Private fixtures SHALL live only in the unit conftest; acceptance conftest SHALL use public APIs only. Runtime tests SHALL be protected Boundary C contract tests.

#### Scenario: [Contract] Acceptance collection needs no private fixture

- **WHEN** acceptance tests are collected
- **THEN** collection SHALL succeed using only the root and acceptance conftest files

#### Scenario: [Contract] Runtime tests run as contract tests

- **WHEN** the TypeScript runtime test command runs
- **THEN** the runtime test files SHALL execute as the Boundary C suite for the host runtime

### Requirement: Async test suite uses pytest-asyncio strict mode [INV-TESTPATH-010]

- **Boundary**: `contract`
- **Scope**: `pyproject.toml` (`[tool.pytest.ini_options]`, `asyncio_mode` unset), `webcompy_testing` (`run_sync`, `TestRenderer`)

Async Python tests SHALL use `pytest-asyncio` strict mode: async tests SHALL be `async def` with explicit `pytest.mark.asyncio` markers, and `asyncio_mode` SHALL NOT be enabled globally. Synchronous test helpers SHALL drive coroutines through a running-loop-aware helper rather than calling `asyncio.run()` inside an active loop.

#### Scenario: [Contract] Async and sync test execution coexist without event-loop conflict

- **WHEN** the test suite executes both `async def` tests marked with `pytest.mark.asyncio` and synchronous `TestRenderer` / `run_sync` calls
- **THEN** all async and sync tests SHALL execute without `asyncio.run()` nested-loop errors

### Requirement: Protected test layers enforce public-API isolation and spec tagging [INV-TESTPATH-011]

- **Boundary**: `contract`
- **Scope**: `tests/`, `docs_app/`, `e2e/`, `scripts/`, `templates/`, `runtime/tests/`, `pyproject.toml`

Protected suites SHALL forbid skips, xfails, `.todo`, `.only`, `# type: ignore`, `# ty: ignore`, `# pyright: ignore`, `@ts-ignore`, `@ts-expect-error`. Acceptance SHALL avoid mocks, `sleep(`, private `getattr`/`setattr`, and carry `@pytest.mark.spec`; runtime SHALL carry `TEST-*`; all Python SHALL pass `uv run ty check`.

#### Scenario: [Contract] Protected test layers pass type checking and marker resolution

- **WHEN** `uv run ty check` and protected-test validation run over the repository
- **THEN** all repository Python code (packages, every test layer, documentation app, E2E suites, scripts, and templates) SHALL type-check with zero errors and zero warnings, protected Python tests SHALL contain no `# type: ignore`, `# ty: ignore`, or `# pyright: ignore` comments, and every acceptance, invariant, and runtime test SHALL resolve to a valid registered spec ID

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
