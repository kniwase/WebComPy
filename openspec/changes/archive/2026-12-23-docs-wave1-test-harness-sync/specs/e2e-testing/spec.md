# Spec Delta

## ADDED Requirements

### Requirement: E2E tests shall run against both serving modes [REQ-E2ETEST-001]

- **Boundary**: `contract`

E2E browser tests SHALL run the same assertions against the production server and the static site. Test authors SHALL write test functions once using a unified app-page fixture. Serving mode SHALL be selectable by CLI option or environment variable so CI matrix jobs each run one mode; with no mode specified the suite SHALL run both modes.

#### Scenario: [Contract] Bootstrap test runs against both modes

- **WHEN** a bootstrap E2E test is executed without a mode selection
- **THEN** it SHALL run once against the production server and once against the static site with mode identifiers in the output

#### Scenario: [Contract] Mode-specific failure is isolated

- **WHEN** a regression affects only the static serving mode
- **THEN** the static variant SHALL show as failing and the production variant SHALL still pass

#### Scenario: [Contract] CI matrix separates modes

- **WHEN** CI defines separate jobs per serving mode
- **THEN** each job SHALL invoke the suite with its mode and SHALL run only that mode

### Requirement: E2E test app package name shall contain an underscore [REQ-E2ETEST-002]

- **Boundary**: `contract`

The E2E test application package SHALL be named with an underscore so wheel filename normalization is exercised during E2E tests.

#### Scenario: [Contract] Underscore package name survives wheel naming

- **WHEN** static generation builds the E2E test application package
- **THEN** the generated wheel filename SHALL retain the underscore
- **AND** the browser package installer SHALL parse and install the package

### Requirement: E2E tests shall detect Python exceptions in the browser console [REQ-E2ETEST-003]

- **Boundary**: `contract`

After host-runtime initialization completes, tests SHALL be able to assert that no Python tracebacks or exceptions appear in the browser console, catching package-installation failures, import errors, and runtime exceptions that prevent rendering.

#### Scenario: [Contract] Console traceback fails the E2E test

- **WHEN** the browser console shows a Python traceback during loading
- **THEN** the E2E test SHALL fail with a message identifying the Python exception

#### Scenario: [Contract] Clean console passes

- **WHEN** the application loads and renders without Python errors
- **THEN** the console error assertion SHALL pass

### Requirement: Static site generation tests shall remain mode-specific [REQ-E2ETEST-004]

- **Boundary**: `contract`

Tests validating static generation output such as wheel integrity, HTML content, and file structure SHALL NOT be parametrized by serving mode and SHALL remain in a dedicated static-generation test file.

#### Scenario: [Contract] Static-only assertion runs once

- **WHEN** the static site is generated
- **THEN** the wheel filename assertion SHALL verify the filename matches the generated HTML reference exactly once

### Requirement: E2E tests shall support standalone mode selection via CLI [REQ-E2ETEST-005]

- **Boundary**: `contract`

E2E configuration SHALL accept a serving-mode CLI option with production or static values. When provided, the serving-mode fixture SHALL yield only the requested mode without parametrize duplication.

#### Scenario: [Contract] Single-mode run executes each test once

- **WHEN** pytest is invoked with the static serving-mode option
- **THEN** each E2E test SHALL execute exactly once against the static site without a mode suffix

### Requirement: Docs app E2E tests shall support the same serving mode configuration as the framework E2E tests [REQ-E2ETEST-006]

- **Boundary**: `contract`

The docs E2E suite SHALL support the same serving-mode option and parametrization as the core E2E suite, running both modes by default and a single mode when selected.

#### Scenario: [Contract] Docs tests run against both modes by default

- **WHEN** a developer runs a docs E2E group through the canonical script without a mode
- **THEN** each test SHALL run against the production server and the static site with mode identifiers

#### Scenario: [Contract] Docs single-mode run in CI

- **WHEN** CI runs a docs E2E group with the production serving-mode option
- **THEN** each test SHALL execute exactly once against the production server

### Requirement: Data-layer E2E suite SHALL verify WCPB binary sync, P2P SqliteWorkerConnection, and seed resets [REQ-E2ETEST-007]

- **Boundary**: `contract`

The data-layer E2E group SHALL execute across both serving modes, verifying binary sync into the SQLite worker connection, pooled peer access with flush persistence across reloads, and harness seed resets between stateful tests.

#### Scenario: [Contract] Binary sync and persistence verified in both modes

- **WHEN** the data-layer group runs in production and static modes
- **THEN** binary sync batches SHALL reach the SQLite worker connection without server baking in production mode
- **AND** peer writes followed by a flush SHALL persist across reloads in both modes
- **AND** harness resets SHALL restore clean SQL state between stateful tests

## REMOVED Requirements

### Requirement: E2E tests shall run against both serving modes
**Reason**: Refreshed in place with requirement ID, boundary, and compressed body.
**Migration**: See the ADDED requirement with the same title (`REQ-E2ETEST-001`).

### Requirement: E2E test app package name shall contain an underscore
**Reason**: Refreshed in place with requirement ID, boundary, and compressed body.
**Migration**: See the ADDED requirement with the same title (`REQ-E2ETEST-002`).

### Requirement: E2E tests shall detect Python exceptions in the browser console
**Reason**: Refreshed in place with requirement ID, boundary, and legacy runtime wording removed.
**Migration**: See the ADDED requirement with the same title (`REQ-E2ETEST-003`).

### Requirement: Static site generation tests shall remain mode-specific
**Reason**: Refreshed in place with requirement ID and boundary.
**Migration**: See the ADDED requirement with the same title (`REQ-E2ETEST-004`).

### Requirement: E2E tests shall support standalone mode selection via CLI
**Reason**: Refreshed in place with requirement ID and boundary.
**Migration**: See the ADDED requirement with the same title (`REQ-E2ETEST-005`).

### Requirement: Docs_app E2E tests shall support the same serving mode configuration as the framework E2E tests
**Reason**: Title normalized to docs-app public naming with requirement ID and boundary.
**Migration**: See the ADDED requirement `Docs app E2E tests shall support the same serving mode configuration as the framework E2E tests` (`REQ-E2ETEST-006`).

### Requirement: Data-layer E2E suite SHALL verify WCPB binary sync, P2P SqliteWorkerConnection, and seed resets
**Reason**: Refreshed in place with requirement ID and boundary; file paths removed from the contract body.
**Migration**: See the ADDED requirement with the same title (`REQ-E2ETEST-007`).
