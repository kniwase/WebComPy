# test-execution-paths-invariants Specification

## Purpose

Permanent test-execution-path invariants: the four physical test layers (acceptance, invariants, unit, browser) plus the separate E2E tree are the default discovery target layout, E2E and browser tiers require opt-in environment variables, canonical runner scripts set those gates, the conformance harness runs in the unit tier, layer conftest files are isolated by fixture privilege, and the TypeScript runtime tests are protected Boundary C contract tests.

## Requirements

### Requirement: Unit tests are the default pytest discovery target [INV-TESTPATH-001]

- **Boundary**: `contract`
- **Scope**: `pyproject.toml` (`[tool.pytest.ini_options] testpaths`)

Unit tests SHALL reside under the test root and SHALL be the default discovery target for invocations without path arguments. The browser tier SHALL be excluded from default discovery unless explicitly selected by path, and no flat test module SHALL remain directly under the test root.

#### Scenario: [Contract] Bare invocation discovers only unit tests

- **WHEN** a developer runs pytest without path arguments
- **THEN** only unit test files SHALL be discovered and no E2E or browser-tier test SHALL be collected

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

E2E collection SHALL require the opt-in environment variable set to `1`. Without it, collection SHALL abort with a usage error naming the canonical runner script and example invocations, before any fixture initializes and without launching a browser or server.

#### Scenario: [Contract] Direct invocation without opt-in aborts

- **WHEN** a developer runs pytest on the E2E directory without the opt-in variable
- **THEN** collection SHALL abort with a usage error naming the runner script and example invocations

#### Scenario: [Contract] Direct invocation with opt-in proceeds

- **WHEN** a developer sets the opt-in variable and runs one E2E file
- **THEN** collection SHALL proceed and E2E fixtures SHALL function

### Requirement: E2E runner script is the canonical entry point [INV-TESTPATH-004]

- **Boundary**: `contract`
- **Scope**: `scripts/run-e2e-tests.sh`

The E2E runner script SHALL be the canonical entry point, SHALL set the opt-in variable for every spawned pytest invocation, and SHALL accept group names plus serving-mode, console-level, and parallel options over both E2E suites.

#### Scenario: [Contract] Script invocation passes the guard

- **WHEN** a developer runs the E2E script for one group
- **THEN** the subprocess SHALL receive the opt-in variable and the group SHALL run in both serving modes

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
