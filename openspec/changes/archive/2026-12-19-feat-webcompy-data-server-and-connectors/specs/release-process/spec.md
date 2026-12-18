## MODIFIED Requirements

### Requirement: Releases shall version all published packages and internal pins in lockstep PEP 440 order

All published workspace distributions (`webcompy`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`, `webcompy-data`, `webcompy-data-server`) SHALL share one PEP 440 version across every `packages/*/pyproject.toml` `[project].version`, `packages/webcompy/src/webcompy/_version.py`, and all inter-package `==<version>` pins (`X.Y.Z` finals and `X.Y.ZaN`/`bN`/`rcN` pre-releases). Release PRs SHALL increase the version, keep `uv.lock` synced, and target an unused `v<version>` tag.

#### Scenario: Consistent bumped version and internal pins pass

- **WHEN** a release PR updates all workspace version declarations, all inter-package `==<version>` pins (including `webcompy-data` and `webcompy-data-server`), and `uv.lock` to a valid PEP 440 version strictly greater than the base branch with no existing `v<version>` tag
- **THEN** the version, lockfile, and tag-uniqueness CI checks SHALL pass

#### Scenario: Pre-release to final promotion passes strict ordering

- **WHEN** the base branch is at `0.0.14rc1` and a release PR updates all locations to `0.0.14`
- **THEN** strict PEP 440 ordering SHALL accept `0.0.14 > 0.0.14rc1`

#### Scenario: Drifted internal dependency pin fails

- **WHEN** `packages/webcompy-data-server/pyproject.toml` or `packages/webcompy-cli/pyproject.toml` pins a mismatched internal `webcompy*==...` version
- **THEN** `scripts/bump_version.py --check` SHALL exit non-zero identifying the mismatched dependency pin

#### Scenario: Out-of-sync uv.lock fails release guards

- **WHEN** a release PR bumps package versions without updating `uv.lock`
- **THEN** the `uv lock --check` step in `release-guards` SHALL fail

### Requirement: Repository scripts shall manage versions, changelog validation, and built distribution verification

`scripts/bump_version.py` SHALL rewrite and verify all workspace `packages/*/pyproject.toml` `[project].version` fields, `_version.py`, and inter-package `==<version>` pins. `scripts/changelog_section.py` SHALL validate `## [<version>]` sections, and `scripts/verify_built_distributions.py` SHALL verify wheel/sdist metadata, `py.typed`, assets, and clean-venv imports across all published workspace distributions (including `webcompy-data` and `webcompy-data-server`).

#### Scenario: Scoped pyproject rewriting ignores tool tables

- **WHEN** a `packages/*/pyproject.toml` contains a `version = "..."` entry under a `[tool.*]` table in addition to `[project].version`
- **THEN** `scripts/bump_version.py` SHALL update only `[project].version` and inter-package dependency pins without failing

#### Scenario: Changelog validator rejects duplicate or heading-only sections

- **WHEN** `CHANGELOG.md` contains two `## [0.0.14]` headings, or a single `## [0.0.14] - 2026-12-03` heading whose body has only `### Added` with no entries
- **THEN** `scripts/changelog_section.py 0.0.14 --strict` SHALL exit non-zero

#### Scenario: Built distribution smoke check validates all workspace distributions

- **WHEN** `scripts/verify_built_distributions.py --version <v> --dist-dir <dir>` runs against built artifacts for all workspace distributions (`webcompy`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`, `webcompy-data`, and `webcompy-data-server`)
- **THEN** it SHALL verify wheel and sdist metadata, required non-Python assets, and clean-venv imports and CLI invocation, exiting non-zero on any defect

### Requirement: Merging a release PR shall publish automatically with least-privilege jobs and manual GitHub Releases

`.github/workflows/release.yml` SHALL use `permissions: {}` and serialized concurrency across `prepare-and-build`, per-package OIDC `publish-testpypi-<package>` / `publish-pypi-<package>` jobs ordered by dependency DAG (`webcompy` → `webcompy-server`, `webcompy-data` → `webcompy-data-server`, `webcompy-cli`, `webcompy-testing`) with `uv publish --check-url` and PEP 740 attestations, and `finalize-release` pushing `v<VERSION>` and advancing `refs/heads/release` without `gh release create`.

#### Scenario: Release PR merge publishes all workspace distributions and tags without creating a GitHub Release

- **WHEN** a `chore/release-*` PR with a valid `CHANGELOG.md` section merges into `main`
- **THEN** `release.yml` SHALL build, smoke-test, and publish all workspace distributions (including `webcompy-data` and `webcompy-data-server`) in dependency order via OIDC, push `v<VERSION>`, advance `refs/heads/release`, and NOT call `gh release create`

#### Scenario: Post-release feature merge to main is inert

- **WHEN** a normal feature PR merges into `main` while the current version tag already exists on `origin`
- **THEN** `release.yml` SHALL run no build, publish, tag, or `release`-branch update steps

#### Scenario: Partial upload failure recovers at file granularity

- **WHEN** a wheel uploads to PyPI and its companion sdist fails transiently, and the workflow is re-run (or `mode=recover-release` is dispatched)
- **THEN** `uv publish --check-url` SHALL skip the already-uploaded wheel, upload the missing sdist, and proceed to tagging and pointer update without error

#### Scenario: Repeated TestPyPI dry runs succeed without version collision

- **WHEN** `workflow_dispatch` runs with `mode=testpypi-dry-run` multiple times on the same repository version
- **THEN** each run SHALL build and publish a distinct `X.Y.Z.dev<run_number>` version to TestPyPI under per-package `testpypi-<package>` environments without tagging or moving `release`
