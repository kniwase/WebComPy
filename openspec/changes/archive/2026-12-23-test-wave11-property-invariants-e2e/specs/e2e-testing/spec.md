# Spec Delta

## MODIFIED Requirements

### Requirement: E2E tests shall run against both serving modes [REQ-E2ETEST-001]

- **Boundary**: `contract`

E2E browser tests SHALL run the same assertions against the production server and the static site. Test authors SHALL write test functions once using a unified app-page fixture. Serving mode SHALL be selectable so CI jobs each run one mode; with no mode specified the suite SHALL run both. Mode-specific tests SHALL use collection filtering instead of runtime skips.

#### Scenario: [Contract] Bootstrap test runs against both modes

- **WHEN** a bootstrap E2E test is executed without a mode selection
- **THEN** it SHALL run once against the production server and once against the static site with mode identifiers in the output

#### Scenario: [Contract] Mode-specific failure is isolated

- **WHEN** a regression affects only the static serving mode
- **THEN** the static variant SHALL show as failing and the production variant SHALL still pass

#### Scenario: [Contract] CI matrix separates modes

- **WHEN** CI defines separate jobs per serving mode
- **THEN** each job SHALL invoke the suite with its mode and SHALL run only that mode

### Requirement: Static site generation tests shall remain mode-specific [REQ-E2ETEST-004]

- **Boundary**: `contract`

Tests validating static generation output such as wheel integrity, HTML content, and file structure SHALL NOT be parametrized by serving mode. Checks replaceable by `webcompy-testing` SHALL live in the acceptance suite; browser-required checks SHALL be scoped to their mode by collection filtering, never runtime skip.

#### Scenario: [Contract] Static-only assertion runs once

- **WHEN** the static site is generated
- **THEN** the wheel filename assertion SHALL verify the filename matches the generated HTML reference exactly once

### Requirement: E2E tests shall support standalone mode selection via CLI [REQ-E2ETEST-005]

- **Boundary**: `contract`

E2E configuration SHALL accept a serving-mode CLI option with production or static values. When provided, the fixture SHALL yield only the requested mode, and tests scoped to the other mode SHALL be deselected during collection.

#### Scenario: [Contract] Single-mode run executes each test once

- **WHEN** pytest is invoked with the static serving-mode option
- **THEN** each E2E test SHALL execute exactly once against the static site without a mode suffix

### Requirement: Docs app E2E tests shall support the same serving mode configuration as the framework E2E tests [REQ-E2ETEST-006]

- **Boundary**: `contract`

The docs E2E suite SHALL support the same serving-mode option, parametrization, and collection filtering as the core E2E suite, running both modes by default and a single mode when selected.

#### Scenario: [Contract] Docs tests run against both modes by default

- **WHEN** a developer runs a docs E2E group through the canonical script without a mode
- **THEN** each test SHALL run against the production server and the static site with mode identifiers

#### Scenario: [Contract] Docs single-mode run in CI

- **WHEN** CI runs a docs E2E group with the production serving-mode option
- **THEN** each test SHALL execute exactly once against the production server
