# Delta for test-execution-paths-invariants

## REMOVED Requirements

### Requirement: Unit tests are the default pytest discovery target [INV-TESTPATH-001]
**Reason**: Contradicted `INV-TESTPATH-008` by claiming bare `pytest` discovers only unit test files rather than all non-browser layers under `tests/`.
**Migration**: Replaced by `Non-browser test layers are the default pytest discovery target [INV-TESTPATH-001]`.

## ADDED Requirements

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

### Requirement: Async test suite uses pytest-asyncio strict mode [INV-TESTPATH-010]

- **Boundary**: `contract`
- **Scope**: `pyproject.toml` (`[tool.pytest.ini_options]`, `asyncio_mode` unset), `webcompy_testing` (`run_sync`, `TestRenderer`)

Async Python tests SHALL use `pytest-asyncio` in strict mode: async test functions SHALL be `async def` carrying explicit `pytest.mark.asyncio` markers, and `asyncio_mode` SHALL NOT be enabled globally. Synchronous test helpers SHALL drive coroutines through a running-loop-aware helper rather than calling `asyncio.run()` inside an active loop.

#### Scenario: [Contract] Async and sync test execution coexist without event-loop conflict

- **WHEN** the test suite executes both `async def` tests marked with `pytest.mark.asyncio` and synchronous `TestRenderer` / `run_sync` calls
- **THEN** all async and sync tests SHALL execute without `asyncio.run()` nested-loop errors

### Requirement: Protected test layers enforce public-API isolation and spec tagging [INV-TESTPATH-011]

- **Boundary**: `contract`
- **Scope**: `tests/acceptance/`, `tests/invariants/`, `runtime/tests/`, `pyproject.toml` (`markers = ["spec:..."]`, `[tool.pyright] include/exclude`)

Acceptance and invariant Python test layers and TypeScript runtime tests SHALL act as protected contract suites: Python acceptance tests SHALL import only public framework APIs, SHALL avoid `.assert_called*`, `sleep(`, skips, xfails, and `# type: ignore`, SHALL carry registered `@pytest.mark.spec` markers, and SHALL remain inside pyright type-checking scope alongside invariants. TypeScript runtime tests SHALL carry `[TEST-TSRT-*]` tags and forbid `.skip`, `.todo`, `.only`, `@ts-ignore`, and `@ts-expect-error`.

#### Scenario: [Contract] Protected test layers pass type checking and marker resolution

- **WHEN** pyright and protected-test validation run over the test layers
- **THEN** acceptance and invariant files SHALL type-check with zero errors and every acceptance and runtime test SHALL resolve to a valid registered spec ID

### Requirement: Property, oracle, and scoped mutation suites verify core invariants [INV-TESTPATH-012]

- **Boundary**: `contract`
- **Scope**: `tests/invariants/`, `pyproject.toml` (`[tool.mutmut]`, `hypothesis`, `mutmut`), `runtime/stryker.config.mjs`, `.github/workflows/mutation-nightly.yml`

Invariant verification SHALL include Hypothesis property and oracle suites in the invariants layer. Scoped mutation testing SHALL configure `mutmut` (pure-Python core targets against acceptance tests) and StrykerJS (TypeScript host runtime targets against Vitest), executed on a scheduled and manually dispatchable nightly workflow emitting survived-mutant artifacts without blocking standard pull requests.

#### Scenario: [Contract] Scoped mutation configuration targets protected acceptance and runtime suites

- **WHEN** mutation runners or the nightly mutation workflow invoke `mutmut` and StrykerJS
- **THEN** mutations SHALL run against configured core modules using `tests/acceptance/` and `runtime/tests/` and upload survived-mutant summaries

### Requirement: Protected-test anti-tampering, traceability, and diff-guard CI gates [INV-TESTPATH-013]

- **Boundary**: `contract`
- **Scope**: `scripts/check_protected_tests.py`, `.github/workflows/ci.yml` (`detect-scope`, `openspec`, `review`)

CI SHALL execute `scripts/check_protected_tests.py` unconditionally on pull requests to block anti-tampering violations in protected layers, `--trace` to block orphan, malformed, or missing protected-layer spec markers while reporting uncovered spec IDs by tier, and `--guard` to block pull-request edits to protected layers lacking either a co-modified `openspec/specs/` file or the `approved-protected-test-edit` label. Scope detection SHALL expose protected-test and testing-spec change outputs, and the AI review job SHALL compute diffs locally via `git diff` first with `gh pr diff` fallback.

#### Scenario: [Contract] Unapproved protected-layer edit fails the CI guard

- **WHEN** a pull request modifies files under `tests/acceptance/`, `tests/invariants/`, or `runtime/tests/` without any co-modified `openspec/specs/` file and without the `approved-protected-test-edit` label
- **THEN** the guard check SHALL exit non-zero and block the pull request

#### Scenario: [Contract] Approved or spec-backed protected-layer edit passes the CI guard

- **WHEN** a pull request modifying protected tests also modifies a file under `openspec/specs/` or carries the `approved-protected-test-edit` label
- **THEN** the guard check SHALL pass with zero exit status
