## MODIFIED Requirements

### Requirement: Lockstep PEP 440 versioning and internal pins [INV-RELEASE-002]

- **Boundary**: `contract`
- **Scope**: `packages/*/pyproject.toml`, `packages/webcompy/src/webcompy/_version.py`, `uv.lock`

All four published distributions (`webcompy`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`) SHALL share one PEP 440 version across project tables, the version module, and every inter-package equality pin, including final and pre-release forms. Release pull requests SHALL increase the version, keep the lockfile synchronized, and target an unused version tag.

#### Scenario: [Contract] Consistent lockstep bump passes

- **WHEN** a release pull request updates every version location, pin, and the lockfile across all four packages to a strictly newer unused version
- **THEN** version, lockfile, and tag-uniqueness checks SHALL pass

#### Scenario: [Contract] Pre-release to final promotion passes ordering

- **WHEN** the base is a release candidate and the pull request promotes the same version to final
- **THEN** strict PEP 440 ordering SHALL accept the promotion

#### Scenario: [Contract] Drifted pin or stale lockfile fails

- **WHEN** an internal pin mismatches or the lockfile lags a version bump
- **THEN** the version check or lock check SHALL exit non-zero

### Requirement: Release scripts manage versions, changelog, and distributions [INV-RELEASE-003]

- **Boundary**: `contract`
- **Scope**: `scripts/bump_version.py`, `scripts/changelog_section.py`, `scripts/verify_built_distributions.py`

The version script SHALL update and verify project versions and pins while ignoring tool tables. The changelog script SHALL validate dated sections strictly. The distribution verifier SHALL verify wheels, sdists, assets, and clean imports for all four distributions.

#### Scenario: [Contract] Scoped rewriting ignores tool tables

- **WHEN** a project file carries a version entry under a tool table
- **THEN** the version script SHALL update only the project version and pins

#### Scenario: [Contract] Changelog validator rejects defective sections

- **WHEN** the changelog duplicates a version heading or carries a heading without entries
- **THEN** strict changelog validation SHALL exit non-zero

#### Scenario: [Contract] Distribution verifier checks every distribution

- **WHEN** the verifier runs against built artifacts for all four distributions
- **THEN** it SHALL verify metadata, assets, and clean-environment imports and CLI invocation

### Requirement: CI detects script and test changes and gates releases [INV-RELEASE-004]

- **Boundary**: `contract`
- **Scope**: `.github/workflows/ci.yml`

CI SHALL run on pull requests targeting `main` and support branches and SHALL fail fast on pull requests into the managed release pointer. Scope detection SHALL enable lint, typecheck, and test for script and test changes. Every pull request SHALL run a fast version-consistency check.

#### Scenario: [Contract] Script-only pull request runs core checks

- **WHEN** a pull request modifies only release scripts and their tests
- **THEN** scope detection SHALL enable lint, typecheck, and unit tests

#### Scenario: [Contract] Release pull request runs guards before merge

- **WHEN** a release pull request targets `main`
- **THEN** guards SHALL verify branch prefix, version increase, pin parity, lockfile, tag uniqueness, changelog, and four-package build verification

#### Scenario: [Contract] Defective release pull request blocks review

- **WHEN** a release pull request lacks a valid changelog section or fails distribution verification
- **THEN** release guards SHALL fail and block merge review

### Requirement: Automated least-privilege publishing with manual GitHub Releases [INV-RELEASE-005]

- **Boundary**: `contract`
- **Scope**: `.github/workflows/release.yml`

The release workflow SHALL run with empty default permissions and serialized concurrency. Per-package publishing jobs SHALL use OIDC environments ordered by dependency, check-url skips for already-uploaded files, and attestations. Finalization SHALL push the version tag and advance the release pointer without creating a GitHub Release; releases SHALL be curated manually.

#### Scenario: [Contract] Stable merge publishes and tags without a GitHub Release

- **WHEN** a valid release pull request merges into `main`
- **THEN** the workflow SHALL publish all four distributions in dependency order, push the tag, and advance the pointer
- **AND** it SHALL NOT create a GitHub Release

#### Scenario: [Contract] Partial failure recovers at file granularity

- **WHEN** a wheel uploaded but its sdist failed transiently and the workflow re-runs
- **THEN** check-url SHALL skip the uploaded wheel, upload the missing sdist, and proceed to tagging

#### Scenario: [Contract] Repeated dry runs avoid version collision

- **WHEN** a TestPyPI dry run repeats on the same repository version
- **THEN** each run SHALL publish a distinct development version without tagging or moving the pointer
