# Spec Delta

## ADDED Requirements

### Requirement: Classifier shall partition test modules into eligible and ineligible sets via a read-only AST pass [REQ-BDUALRUN-001]

- **Boundary**: `contract`

A read-only classifier SHALL walk the unit test tree without importing any test module. A module SHALL be eligible only when top-level imports exclude browser globals, the legacy runtime module, CLI and docs packages, fake-port symbols, and unmounted test helpers, and module scope has no side-effecting calls beyond registration marks. Function-body browser imports SHALL NOT disqualify. Trailing pragma comments SHALL override the judgment in either direction.

#### Scenario: [Contract] Eligible pure module is listed

- **WHEN** a test module imports only public framework symbols at top level and browser globals only inside functions
- **THEN** the classifier SHALL list its path as eligible

#### Scenario: [Contract] Ineligible top-level import is excluded with reason

- **WHEN** a test module imports a fake-port symbol at top level
- **THEN** the classifier SHALL omit it from the eligible list and record the disqualifying import as the reason

#### Scenario: [Contract] Pragma overrides the AST judgment

- **WHEN** an ineligible file carries an eligible pragma comment on its own line
- **THEN** the classifier SHALL include the file as eligible despite the AST judgment

### Requirement: Dual-run sweep shall execute the eligible subset in both interpreters and emit a bucketed diff [REQ-BDUALRUN-002]

- **Boundary**: `contract`

The sweep SHALL run the eligible subset under CPython and in the browser harness with per-test isolation, collect the same outcome shape from both sides, and diff them into both-pass, CPython-only-fail, browser-only-fail, and both-fail buckets. The artifact SHALL record counts, buckets, both maps, and duration. The sweep SHALL default to informational. Unknown in-page fixtures SHALL bucket as browser-only failures.

#### Scenario: [Contract] Both-pass bucket collects unanimous passes

- **WHEN** every eligible test passes in both interpreters
- **THEN** the both-pass bucket SHALL contain all test ids and the other buckets SHALL be empty

#### Scenario: [Contract] Browser-only failure is surfaced with evidence

- **WHEN** a test passes under CPython but fails in the browser runtime
- **THEN** the browser-only-fail bucket SHALL contain that test id with its browser traceback and CPython outcome recorded

#### Scenario: [Contract] Fixture miss buckets as browser-only failure

- **WHEN** a dual-run test requests a fixture absent from the in-page registry
- **THEN** the harness SHALL return a failure naming the fixture and the diff SHALL bucket it as browser-only-fail

### Requirement: Dual-run invocation and artifact contract for Pyodide [REQ-BDUALRUN-003]

- **Boundary**: `contract`

The canonical dual-run entry point SHALL be the browser test script in dual mode, setting both browser and dual-run environment variables, and direct environment activation SHALL also work. The artifact SHALL be written on every invocation with counts, buckets, both outcome maps, and duration, and the harness SHALL boot exactly once per session.

#### Scenario: [Contract] Canonical dual-run entry sets both gates

- **WHEN** the browser test script runs in dual mode
- **THEN** the subprocess SHALL receive both opt-in variables, execute the eligible subset in Pyodide, and write the dual-run artifact

#### Scenario: [Contract] Artifact is written despite divergences

- **WHEN** the sweep finds browser-only failures
- **THEN** the artifact SHALL still be written with both outcome maps present

## REMOVED Requirements

### Requirement: Classifier shall partition tests/ modules into eligible and ineligible sets via a read-only AST pass
**Reason**: Refreshed in place with requirement ID, boundary, legacy terms removed, and current signal example.
**Migration**: See the ADDED requirement `Classifier shall partition test modules into eligible and ineligible sets via a read-only AST pass` (`REQ-BDUALRUN-001`).

### Requirement: Dual-run sweep shall execute the eligible subset in both interpreters and emit a bucketed diff
**Reason**: Refreshed in place with requirement ID, boundary, three-value environment wording, and browser-only bucket naming.
**Migration**: See the ADDED requirement with the same title (`REQ-BDUALRUN-002`).

### Requirement: Dual-run invocation and artifact contract for Pyodide
**Reason**: Refreshed in place with requirement ID and boundary; artifact path generalized to the dual-run artifact.
**Migration**: See the ADDED requirement with the same title (`REQ-BDUALRUN-003`).
