# Spec Delta

## ADDED Requirements

### Requirement: Supply mode for framework code under test [REQ-BHARNESS-001]

- **Boundary**: `contract`

The harness SHALL support wheel mode by default and source-mount mode when the source environment variable is set to `1`. Test files SHALL be source-mounted in both modes, and source-mount mode SHALL exclude committed runtime bundles from the mounted files.

#### Scenario: [Contract] Default supply mode uses wheels

- **WHEN** the source-mode environment variable is not set to `1`
- **THEN** the harness manifest SHALL declare framework packages through wheel or archive URLs

#### Scenario: [Contract] Source-mount supply mode maps sources

- **WHEN** source-mount mode is enabled
- **THEN** framework source files SHALL be mapped into the browser filesystem and prepended to the module search path

#### Scenario: [Contract] Test files are always source-mounted

- **WHEN** any harness run executes
- **THEN** every browser test file SHALL be exposed through the manifest file list regardless of supply mode

### Requirement: In-page runner discovery, fixture registry, and isolated execution [REQ-BHARNESS-002]

- **Boundary**: `contract`

The in-page runner SHALL execute inside Direct Pyodide, discover tests by node id, resolve registered fixtures, fail explicitly on unknown fixtures, await async tests, and execute each test in an isolated browser render context on the browser main thread.

#### Scenario: [Contract] Sync test passes in-page

- **WHEN** a sync browser test function is dispatched by node id
- **THEN** the runner SHALL execute it in the browser runtime and return a passed status

#### Scenario: [Contract] Async test is awaited

- **WHEN** an async browser test function is dispatched
- **THEN** the runner SHALL await it before returning the result

#### Scenario: [Contract] Unknown fixture fails explicitly

- **WHEN** a browser test declares a fixture absent from the registry
- **THEN** the test SHALL return a failed status naming the unknown fixture

#### Scenario: [Contract] Per-test isolation uses real browser ports

- **WHEN** a test on the browser main thread creates an application through the fixture and a render context
- **THEN** the context SHALL provision real browser ports

### Requirement: Pytest integration collects normally and dispatches each test id to the page [REQ-BHARNESS-003]

- **Boundary**: `contract`

Browser test modules SHALL be collected by standard CPython pytest with function-local browser imports only; top-level browser-runtime and fake-port imports SHALL be forbidden. Each test id SHALL dispatch to the in-page runner, remote tracebacks SHALL be rewritten to repository-relative paths, and JSON outcomes SHALL map to pytest results.

#### Scenario: [Contract] Top-level browser import fails the guard

- **WHEN** a browser test module imports browser globals at top level
- **THEN** the import guard SHALL fail locally and in CI requiring function-local imports

#### Scenario: [Contract] Parametrize is round-tripped

- **WHEN** a browser test carries a parametrize mark
- **THEN** the dispatch SHALL include the parametrization suffix and the runner SHALL resolve the payload

#### Scenario: [Contract] Remote failure maps to pytest failure

- **WHEN** the runner returns a failed status with a traceback
- **THEN** the pytest item SHALL fail with the traceback rewritten to repository-relative paths

### Requirement: Session boot amortization and browser parity [REQ-BHARNESS-004]

- **Boundary**: `contract`

The browser-test session SHALL boot a single browser page, wait for the ready marker, capture console errors across the session, and reuse one interpreter sequentially. The opt-in environment variable SHALL gate collection and execution.

#### Scenario: [Contract] Single boot per session

- **WHEN** a browser-test session contains many items
- **THEN** the harness SHALL perform exactly one boot unless a page crash forces a restart

#### Scenario: [Contract] Opt-in guard blocks execution

- **WHEN** the browser opt-in variable is not set
- **THEN** pytest SHALL skip browser items without launching a browser or harness server

### Requirement: Crash containment and console-error capture [REQ-BHARNESS-005]

- **Boundary**: `contract`

The driver SHALL capture browser console errors after page load and include a per-test console-error delta in the JSON result. A page crash SHALL be reported as a single error with the console tail attached, followed by browser restart and resumption with the next item.

#### Scenario: [Contract] Console-error delta is included

- **WHEN** a browser test triggers a console error
- **THEN** the JSON result SHALL contain a non-empty console-error delta surfaced in the pytest report

#### Scenario: [Contract] Page crash is contained

- **WHEN** the page crashes during a test
- **THEN** that test SHALL be reported as an error with the console tail and the harness SHALL restart and continue

### Requirement: Harness server shall serve local Direct Pyodide runtime and harness endpoints [REQ-BHARNESS-006]

- **Boundary**: `contract`

The harness server SHALL run on an ephemeral port serving local Pyodide assets, hashed runtime bundles, the test manifest, and the harness page with a host manifest and per-test mount container. Manifest runtime URLs SHALL match the production serving shape at the same Pyodide version.

#### Scenario: [Contract] Harness routes respond successfully

- **WHEN** a browser-test session starts
- **THEN** the runtime bundle, Pyodide module, test manifest, and harness page routes SHALL all respond successfully

#### Scenario: [Contract] Runtime version parity with production serving

- **WHEN** the harness manifest payload is generated
- **THEN** its Pyodide index and lockfile URLs SHALL match the production local-serving shape at the same version

## REMOVED Requirements

### Requirement: Supply mode for framework code under test
**Reason**: Refreshed in place with requirement ID, boundary, and private-path leaks removed.
**Migration**: See the ADDED requirement with the same title (`REQ-BHARNESS-001`).

### Requirement: In-page runner discovery, fixture registry, and isolated execution
**Reason**: Refreshed in place with requirement ID and boundary; internal module paths removed from the body.
**Migration**: See the ADDED requirement with the same title (`REQ-BHARNESS-002`).

### Requirement: Pytest integration collects normally and dispatches each test id to the page
**Reason**: Refreshed in place with requirement ID, boundary, and legacy module wording removed.
**Migration**: See the ADDED requirement with the same title (`REQ-BHARNESS-003`).

### Requirement: Session boot amortization and browser parity
**Reason**: Refreshed in place with requirement ID and boundary.
**Migration**: See the ADDED requirement with the same title (`REQ-BHARNESS-004`).

### Requirement: Crash containment and console-error capture
**Reason**: Refreshed in place with requirement ID and boundary.
**Migration**: See the ADDED requirement with the same title (`REQ-BHARNESS-005`).

### Requirement: Harness server shall serve local direct-Pyodide runtime and harness endpoints
**Reason**: Title casing normalized with requirement ID and boundary; internal paths removed from the body.
**Migration**: See the ADDED requirement `Harness server shall serve local Direct Pyodide runtime and harness endpoints` (`REQ-BHARNESS-006`).
