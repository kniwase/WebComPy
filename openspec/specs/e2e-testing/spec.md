# E2E Testing

## Purpose

End-to-end browser testing validates that WebComPy applications load and render correctly in a real browser environment, across both serving modes (production server and static site). This ensures that the full pipeline — from wheel packaging to PyScript initialization to component rendering — works correctly for end users, catching integration bugs that unit tests cannot detect.

## Requirements

### Requirement: E2E tests shall run against both serving modes
E2E browser tests SHALL run the same assertions against both the production server (`webcompy start`, without `--dev`) and the static site (`webcompy generate` served via HTTP). Test authors SHALL write test functions once using a unified `app_page` fixture. The serving mode SHALL be selectable via a pytest CLI option (`--serving-mode`) or environment variable so that CI can execute each mode in a separate matrix job. When no mode is specified, the test suite SHALL default to running both modes for backward compatibility.

#### Scenario: Running a bootstrap test against both modes
- **WHEN** the `test_app_loads` test is executed
- **THEN** it SHALL run twice: once against the production server and once against the static site
- **AND** both runs SHALL appear in the pytest output with mode identifiers (e.g., `test_app_loads[prod]` and `test_app_loads[static]`)

#### Scenario: A test fails on static site but passes on production server
- **WHEN** a regression affects only the static site serving mode
- **THEN** the pytest output SHALL show the failing parametrized variant clearly (e.g., `test_app_loads[static] FAILED`)
- **AND** the production-server variant SHALL still pass

#### Scenario: CI matrix runs prod and static in parallel
- **WHEN** the CI workflow defines a matrix with `serving_mode: [prod, static]`
- **THEN** each matrix job SHALL invoke pytest with `--serving-mode=${{ matrix.serving_mode }}`
- **AND** each job SHALL run only the tests for the specified mode

#### Scenario: Local run with default behavior
- **WHEN** a developer runs `scripts/run-e2e-tests.sh` without `--serving-mode` (or `WEBCOMPY_RUN_E2E=1 pytest e2e/core/`)
- **THEN** pytest SHALL run each test twice: once for `prod` and once for `static`
- **AND** both runs SHALL appear in the pytest output with mode identifiers

### Requirement: E2E test app package name shall contain an underscore
The e2e test application package directory SHALL be named `my_app` (containing an underscore), not `app`. This ensures that the wheel filename normalization code path (which converts underscores to underscores per PEP 427) is exercised during e2e tests.

#### Scenario: Generating a static site with an underscore-named app package
- **WHEN** `webcompy generate` is run with `app_package=Path(__file__).parent / "my_app"`
- **THEN** the generated wheel filename SHALL contain `my_app` (not `my-app`)
- **AND** micropip SHALL successfully parse the wheel filename and install the package in the browser

### Requirement: E2E tests shall detect Python exceptions in the browser console
After PyScript initialization completes (indicated by `#webcompy-loading` becoming hidden), tests SHALL be able to assert that no Python tracebacks or exceptions appear in the browser console. This catches errors like micropip package installation failures, import errors, and runtime Python exceptions that would prevent the application from rendering.

#### Scenario: Micropip fails to parse a wheel filename
- **WHEN** a wheel filename violates PEP 427 and micropip raises `InvalidVersion` during installation
- **THEN** the e2e test SHALL detect the Python traceback in the browser console
- **AND** the test SHALL fail with a message identifying the Python exception

#### Scenario: No Python exceptions during normal operation
- **WHEN** the application loads and renders correctly without any Python errors
- **THEN** the console error assertion SHALL pass (no Python tracebacks detected)

### Requirement: Static site generation tests shall remain mode-specific
Tests that validate the static site build output (wheel file integrity, HTML content, file structure) SHALL NOT be parametrized by serving mode, because these properties are specific to the `webcompy generate` output and do not apply to the production server. These tests SHALL remain in a dedicated test file for static site generation concerns.

#### Scenario: Wheel filename matches HTML URL (static-site-only)
- **WHEN** the static site is generated
- **THEN** the wheel filename assertion SHALL verify that the wheel file name matches the URL referenced in `index.html`
- **AND** this test SHALL appear only once (not parametrized by mode)

### Requirement: E2E tests shall support standalone mode selection via CLI
The E2E test configuration SHALL accept a `--serving-mode` pytest CLI option with values `prod` or `static`. When provided, the `serving_mode` fixture SHALL yield only the requested mode, bypassing parametrize.

#### Scenario: Running only static mode tests
- **WHEN** pytest is invoked with `--serving-mode=static`
- **THEN** each E2E test SHALL execute exactly once against the static site
- **AND** the test output SHALL show `test_app_loads` (not `[static]` suffix) because parametrize is disabled

### Requirement: Docs_app E2E tests shall support the same serving mode configuration as the framework E2E tests
The `e2e/docs/` test suite SHALL support the same `--serving-mode` CLI option and parametrize pattern as the `e2e/core/` suite (as defined in the existing `e2e-testing` spec Requirement "E2E tests shall run against both serving modes"), allowing developers to run tests against the production server, the static site, or both. When no mode is specified, tests SHALL run against both modes. When `--serving-mode=prod` or `--serving-mode=static` is provided, tests SHALL run only against the specified mode.

#### Scenario: Running docs_app E2E tests with both modes
- **WHEN** a developer runs `scripts/run-e2e-tests.sh docs-home` without `--serving-mode` (or `WEBCOMPY_RUN_E2E=1 pytest e2e/docs/`)
- **THEN** each test SHALL run twice: once against the docs_app production server and once against the static site
- **AND** both runs SHALL appear in the pytest output with mode identifiers

#### Scenario: Running docs_app E2E tests in CI with a single mode
- **WHEN** the CI workflow runs `scripts/run-e2e-tests.sh docs-home --serving-mode=prod`
- **THEN** each test SHALL execute exactly once against the production server

### Requirement: E2E suite shall support dual runtime_mode execution across prod and static serving modes

The `e2e/core/` test configuration and `scripts/run-e2e-tests.sh` SHALL accept `--runtime-mode` (`"pyodide"` or `"micropython-worker"`, defaulting to `os.environ.get("WEBCOMPY_E2E_RUNTIME_MODE", "pyodide")`) and forward `--runtime-mode <mode>` to `webcompy start` (production server fixture) and `webcompy generate` (bundled and split static-site fixtures). A dedicated E2E verification module (`e2e/core/test_hybrid_runtime.py`) SHALL exercise SSR initial render (Phase 0), Phase 1 declarative local UI and Event Replay, Phase 2 hydration (`#webcompy-loading` dismissal with zero hydration mismatches), reactive `Signal`/`RepeatElement` updates, `RouterLink` navigation, browser `popstate` Back/Forward history restoration, `use_worker` P2P RPC, and zero console/Python traceback errors across both `prod` and `static` serving modes under `runtime_mode="micropython-worker"`.

#### Scenario: Running E2E tests in micropython-worker mode across prod and static servers
- **WHEN** `scripts/run-e2e-tests.sh --file e2e/core/test_hybrid_runtime.py --runtime-mode=micropython-worker` runs
- **THEN** `prod_server` and `static_site` SHALL launch and generate with `--runtime-mode micropython-worker`
- **AND** every E2E scenario (SSR, Phase 1 local UI + Event Replay, Phase 2 hydration, reactive updates, routing, `popstate`, and `use_worker` RPC) SHALL pass in both `prod` and `static` modes with zero console or Python errors

#### Scenario: Default E2E invocation preserves pyodide runtime mode
- **WHEN** `scripts/run-e2e-tests.sh` runs without `--runtime-mode` and `WEBCOMPY_E2E_RUNTIME_MODE` is unset
- **THEN** `e2e/core/` SHALL execute against `runtime_mode="pyodide"` unchanged

### Requirement: Dual-mode E2E suite SHALL verify WCPB binary sync, P2P SqliteWorkerConnection, and sub-millisecond seed resets

`e2e/core/test_data_layer_dual_mode.py` (in a `data-layer` E2E group in `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml`) SHALL execute across both `--runtime-mode=pyodide` and `--runtime-mode=micropython-worker` (`prod` and `static`), verifying `DataServerPlugin` `WCPB` binary sync into `SqliteWorkerConnection`, `WorkerPoolExecutor` P2P access with root Pinning and `flush()` reload persistence, and `SqliteTestHarness` `deserialize()` resets.

#### Scenario: Dual-mode E2E verifies zero MicroPython main-thread binary relay and stateful SQLite E2E resets

- **WHEN** `scripts/run-e2e-tests.sh data-layer` runs with `--runtime-mode=pyodide` and `--runtime-mode=micropython-worker`
- **THEN** in `prod` mode, `WCPB` v1 binary `ArrowTableBytes` and sync batches SHALL exclude SSR `boot_app` baking and flow directly from the Pyodide App Worker to `SqliteWorkerConnection` over P2P `MessageChannel` with zero MicroPython main-thread binary relay in `micropython-worker` mode
- **AND** in both `prod` and `static` modes, concurrent `WorkerPoolExecutor` P2P writes followed by `await source.flush()` SHALL persist across page reloads without collateral worker termination on pool shutdown, while `SqliteTestHarness.reset()` resets SQL state cleanly between stateful `create -> filter -> mutate -> re-aggregate` tests and `dump_to()` produces a valid `.db` file