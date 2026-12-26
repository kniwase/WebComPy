# release-process-invariants Specification

## Purpose

Permanent release-process invariants: merged code becomes released distributions through one permanent main branch, lockstep PEP 440 versioning across four packages, checked release scripts, least-privilege automated publishing, manual GitHub Releases, dual-variant documentation builds, and verified committed runtime artifacts.

## Requirements

### Requirement: Single permanent main branch and workflow-managed release pointer [INV-RELEASE-001]

- **Boundary**: `contract`
- **Scope**: `.github/workflows/ci.yml`, `.github/workflows/release.yml`

The repository SHALL maintain `main` as its single permanent integration branch. Release pull requests into `main` SHALL use `chore/release-<version>` branches; support branches SHALL accept only `hotfix/*` pull requests. Humans SHALL NOT open pull requests into the managed `release` pointer or back-merge from it.

#### Scenario: [Contract] Release preparation branch is accepted

- **WHEN** a release pull request targets `main` from a `chore/release-<version>` branch
- **THEN** the branch prefix check SHALL pass

#### Scenario: [Contract] Version bump on a feature branch is rejected

- **WHEN** a feature branch targeting `main` modifies package versions
- **THEN** the release guards SHALL fail and require a release branch

#### Scenario: [Contract] Pointer advances only for stable releases

- **WHEN** a pre-release finishes publishing
- **THEN** the workflow SHALL tag that version and SHALL NOT update the release pointer
- **AND** a strictly newer stable release SHALL advance the pointer to the released commit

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

### Requirement: Documentation variants without in-repo hosting config [INV-RELEASE-006]

- **Boundary**: `contract`
- **Scope**: `docs_app/app.py` (`WEBCOMPY_DOCS_VARIANT`), `docs_app/layout/__init__.py` (`DocsRoot`), `docs_app/_llms.py`

Documentation hosting SHALL use external platform Git integration with no in-repository hosting configuration or tokens. The development variant SHALL render a banner and noindex metadata; the release variant SHALL omit both and retain verification metadata. The canonical site URL SHALL remain the release origin.

#### Scenario: [Contract] Development variant renders banner and noindex

- **WHEN** documentation builds with the development variant environment variable
- **THEN** every page SHALL render the development banner after the skip link, linking to the release site, with a note role
- **AND** `<head>` SHALL contain noindex metadata and SHALL NOT contain verification metadata

#### Scenario: [Contract] Release variant omits development traces

- **WHEN** documentation builds without the development variant variable
- **THEN** no page SHALL contain banner markup or noindex metadata and verification metadata SHALL remain

### Requirement: Committed runtime artifacts stay synchronized [INV-RELEASE-007]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-server/src/webcompy_server/_runtime/`, `runtime/scripts/build.mjs`

CI runtime checks and release packaging checks SHALL verify committed TypeScript runtime bundles and the manifest match a fresh build and wheel checksums, so wheels ship current runtime assets without requiring Node.js at wheel-build time.

#### Scenario: [Contract] Stale runtime artifacts fail verification

- **WHEN** runtime source changes without regenerating committed bundles
- **THEN** verification SHALL fail before packaging or release proceeds
