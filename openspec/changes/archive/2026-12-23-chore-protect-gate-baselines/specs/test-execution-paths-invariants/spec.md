# Delta for test-execution-paths-invariants

## MODIFIED Requirements

### Requirement: Protected-test anti-tampering, traceability, and diff-guard CI gates [INV-TESTPATH-013]

- **Boundary**: `contract`
- **Scope**: `scripts/check_protected_tests.py`, `tests/.trace-baseline.json`, `scripts/mutation_floors.json`, `.github/workflows/ci.yml` (`detect-scope`, `openspec`, `review`)

CI SHALL run `scripts/check_protected_tests.py` unconditionally, `--trace` unconditionally to fail orphan or untagged markers and uncovered `TEST-*` or `INV-*` IDs absent from the non-increasing baseline, and `--guard` on protected edits. The guard SHALL require each modified protected file's marker capability family to match a co-modified spec under `openspec/specs/<cap>/` or `openspec/changes/<id>/specs/<cap>/`, or the `approved-protected-test-edit` label; deleted or untagged files SHALL require the label. The guard SHALL compare `tests/.trace-baseline.json` and `scripts/mutation_floors.json` with the base revision and require the label when uncovered IDs are added or recorded floors are lowered or removed, regardless of co-modified specs.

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

- **WHEN** a pull request adds uncovered IDs to `tests/.trace-baseline.json` or lowers or removes recorded floor values in `scripts/mutation_floors.json` compared with the base revision, even alongside a co-modified matching capability spec
- **THEN** the guard check SHALL exit non-zero unless the `approved-protected-test-edit` label is present

#### Scenario: [Contract] Baseline tightening or floor raising passes the CI guard

- **WHEN** a pull request only removes uncovered IDs from `tests/.trace-baseline.json` or raises recorded floor values in `scripts/mutation_floors.json` compared with the base revision
- **THEN** the guard check SHALL pass without requiring the approval label

#### Scenario: [Contract] Guarded baseline and floor edits trigger the guard check

- **WHEN** a pull request modifies `tests/.trace-baseline.json` or `scripts/mutation_floors.json`
- **THEN** CI SHALL evaluate protected-test changes as true and run the `--guard` check

#### Scenario: [Contract] Root workspace manifest changes trigger runtime checks

- **WHEN** a pull request changes root `package.json` or `package-lock.json`
- **THEN** CI SHALL evaluate runtime changes as true and run the TypeScript runtime lint, typecheck, test, and build checks
