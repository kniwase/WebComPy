# Delta for test-execution-paths-invariants

## MODIFIED Requirements

### Requirement: Protected test layers enforce public-API isolation and spec tagging [INV-TESTPATH-011]

- **Boundary**: `contract`
- **Scope**: `tests/acceptance/`, `tests/invariants/`, `tests/conformance/`, `tests/conftest.py`, `runtime/tests/`, `pyproject.toml` (`markers = ["spec:..."]`, `[tool.pyright] include/exclude`)

Protected Python (`tests/acceptance/`, `tests/invariants/`) and TypeScript (`runtime/tests/`) suites SHALL forbid skips, xfails, `.todo`, `.only`, `# type: ignore`, `@ts-ignore`, and `@ts-expect-error`. Acceptance tests SHALL use public APIs only, avoid `.assert_called*`, `unittest.mock`, `sleep(`, and `_`-prefixed literal `getattr`/`setattr` names, carry `@pytest.mark.spec`, and pass pyright; TypeScript tests SHALL carry registered `TEST-<DOMAIN>-<NNN>` tags.

#### Scenario: [Contract] Protected test layers pass type checking and marker resolution

- **WHEN** pyright and protected-test validation run over the test layers
- **THEN** acceptance, invariant, conformance, and root conftest files SHALL type-check with zero errors and every acceptance, invariant, and runtime test SHALL resolve to a valid registered spec ID

### Requirement: Property, oracle, and scoped mutation suites verify core invariants [INV-TESTPATH-012]

- **Boundary**: `contract`
- **Scope**: `tests/acceptance/`, `pyproject.toml` (`[tool.mutmut]`, `hypothesis`, `mutmut`), `scripts/run-mutmut.sh`, `scripts/check_mutation_floors.py`, `scripts/mutation_floors.json`, `runtime/stryker.config.mjs`, `.github/workflows/mutation-nightly.yml`

Invariant verification SHALL include Hypothesis property and oracle suites in the acceptance layer, tracing properties to registered `TEST-*` requirements. Scoped mutation testing SHALL configure `mutmut` (pure-Python core targets against acceptance tests via a `src/` symlink wrapper) and StrykerJS (TypeScript runtime targets against Vitest), run weekly and on manual dispatch with published module scores and failure below recorded Wave 12 floors without blocking pull requests.

#### Scenario: [Contract] Scoped mutation configuration targets protected acceptance and runtime suites

- **WHEN** mutation runners or the nightly mutation workflow invoke `mutmut` and StrykerJS
- **THEN** mutations SHALL run against configured core modules using `tests/acceptance/` and `runtime/tests/`, publish score tables, upload survived-mutant summaries, and fail the nightly job on floor regression

### Requirement: Protected-test anti-tampering, traceability, and diff-guard CI gates [INV-TESTPATH-013]

- **Boundary**: `contract`
- **Scope**: `scripts/check_protected_tests.py`, `tests/.trace-baseline.json`, `.github/workflows/ci.yml` (`detect-scope`, `openspec`, `review`)

CI SHALL run `scripts/check_protected_tests.py` unconditionally, `--trace` unconditionally to fail orphan or untagged markers and uncovered `TEST-*` or `INV-*` IDs absent from the non-increasing baseline, and `--guard` on protected edits. The guard SHALL require each modified protected file's marker capability family to match a co-modified spec under `openspec/specs/<cap>/` or `openspec/changes/<id>/specs/<cap>/`, or the `approved-protected-test-edit` label; deleted or untagged files SHALL require the label.

#### Scenario: [Contract] Unapproved protected-layer edit fails the CI guard

- **WHEN** a pull request modifies files under `tests/acceptance/`, `tests/invariants/`, or `runtime/tests/` without a co-modified matching capability spec under `openspec/specs/` or `openspec/changes/<id>/specs/` and without the `approved-protected-test-edit` label
- **THEN** the guard check SHALL exit non-zero and block the pull request

#### Scenario: [Contract] Approved or spec-backed protected-layer edit passes the CI guard

- **WHEN** a pull request modifying protected tests also modifies a matching capability spec under `openspec/specs/` or an active change delta under `openspec/changes/<id>/specs/`, or carries the `approved-protected-test-edit` label
- **THEN** the guard check SHALL pass with zero exit status

#### Scenario: [Contract] Unrelated spec edit or new uncovered ID fails CI

- **WHEN** a pull request modifies protected tests alongside only an unrelated capability spec, or introduces an uncovered `TEST-*` or `INV-*` ID absent from the committed baseline
- **THEN** the guard or traceability check SHALL exit non-zero

#### Scenario: [Contract] Root workspace manifest changes trigger runtime checks

- **WHEN** a pull request changes root `package.json` or `package-lock.json`
- **THEN** CI SHALL evaluate runtime changes as true and run the TypeScript runtime lint, typecheck, test, and build checks
