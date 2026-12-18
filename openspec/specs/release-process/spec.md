# Release Process Specification

## Purpose

Defines how merged code becomes a released distribution across all five WebComPy packages: branch and release-pointer roles, lockstep PEP 440 versioning and internal dependency pin governance, release utility scripts, changelog policy and Release Intent Gate, the least-privilege automated PyPI/tag/release-pointer pipeline, and dual-variant documentation builds (`WEBCOMPY_DOCS_VARIANT=dev`).

## Requirements

### Requirement: The repository shall use a single permanent main branch with a workflow-managed release pointer

The repository SHALL maintain `main` as its single permanent default integration branch. Release preparation pull requests targeting `main` SHALL use branches named `chore/release-<version>` (matching `^chore/release-[0-9]`). Optional out-of-band patch maintenance branches named `support/<major>.<minor>.x` (branched from a release tag) SHALL accept pull requests only from `hotfix/*` branches. A workflow-managed `release` pointer branch SHALL always point to the latest stable (non-prerelease) released commit of the repository; humans SHALL NOT open pull requests into `release` or back-merge from `release`, and the release workflow SHALL advance `release` only after PyPI publication succeeds for a stable version strictly greater than the version currently on `origin/release`.

#### Scenario: Release preparation PR into main is accepted

- **WHEN** a pull request targeting `main` modifies package versions from a branch named `chore/release-0.0.14`
- **THEN** the release-guards branch prefix check SHALL pass

#### Scenario: Accidental version bump on a feature branch is rejected

- **WHEN** a pull request targeting `main` from a branch named `feat/something` modifies package version fields
- **THEN** the release-guards check SHALL fail and require a `chore/release-*` branch

#### Scenario: Hotfix PR into a support branch is accepted

- **WHEN** a pull request targeting `support/0.1.x` originates from a branch named `hotfix/fix-ssr`
- **THEN** the release-guards branch prefix check SHALL pass and CI checks SHALL run

#### Scenario: Pre-release does not advance the release pointer branch

- **WHEN** a pre-release version such as `0.0.14rc1` finishes publishing to PyPI
- **THEN** the release workflow SHALL tag `v0.0.14rc1` and SHALL NOT update `refs/heads/release`

#### Scenario: Stable release advances the release pointer branch

- **WHEN** a stable version such as `0.0.14` finishes publishing to PyPI and exceeds the version currently on `origin/release` (or `origin/release` does not yet exist)
- **THEN** the release workflow SHALL update `refs/heads/release` to the released commit

### Requirement: Releases shall version all published packages and internal pins in lockstep PEP 440 order

The five published distributions (`webcompy`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`, `webcompy-data`) SHALL share one PEP 440 version across all five `packages/*/pyproject.toml` `[project].version` fields, `packages/webcompy/src/webcompy/_version.py`, and all inter-package dependency and optional-dependency pins (`==<version>`). Supported release versions SHALL be strict `X.Y.Z` finals and `X.Y.ZaN`, `X.Y.ZbN`, `X.Y.ZrcN` pre-releases (`N >= 1`), ordered strictly by PEP 440 precedence (`aN < bN < rcN < final`). Every release pull request SHALL strictly increase the version relative to its base branch, keep `uv.lock` synchronized (`uv lock --check`), and target a version with no existing `v<version>` tag on `origin`.

#### Scenario: Consistent bumped version and internal pins pass

- **WHEN** a release PR updates all six version declarations, all inter-package `==<version>` pins, and `uv.lock` to a valid PEP 440 version strictly greater than the base branch with no existing `v<version>` tag
- **THEN** the version, lockfile, and tag-uniqueness CI checks SHALL pass

#### Scenario: Pre-release to final promotion passes strict ordering

- **WHEN** the base branch is at `0.0.14rc1` and a release PR updates all locations to `0.0.14`
- **THEN** strict PEP 440 ordering SHALL accept `0.0.14 > 0.0.14rc1`

#### Scenario: Drifted internal dependency pin fails

- **WHEN** `packages/webcompy-cli/pyproject.toml` pins `webcompy==0.0.13` while the package versions are `0.0.14`
- **THEN** `scripts/bump_version.py --check` SHALL exit non-zero identifying the mismatched dependency pin

#### Scenario: Out-of-sync uv.lock fails release guards

- **WHEN** a release PR bumps package versions without updating `uv.lock`
- **THEN** the `uv lock --check` step in `release-guards` SHALL fail

### Requirement: Repository scripts shall manage versions, changelog validation, and built distribution verification

The repository SHALL provide three stdlib-only utilities:
1. `scripts/bump_version.py` SHALL rewrite and validate the six version declarations (scoped to `[project]` in each `pyproject.toml`) and all inter-package lockstep pins, support explicit versions, `--next major|minor|patch|a|b|rc`, `--check [--base-ref <ref>]`, `--ephemeral-dev <run_number>` (for CI dry runs only), `--list-changes [--since-tag <tag>]` (listing changes since the latest `v*` tag grouped by Conventional Commit type), `--is-prerelease <version>`, and `--is-greater <a> <b>`.
2. `scripts/changelog_section.py` SHALL extract the body for `## [<version>]`, rejecting missing sections, duplicate sections for the same version, empty or heading/comment-only bodies, and (under `--strict`) headings lacking the ` - YYYY-MM-DD` date format.
3. `scripts/verify_built_distributions.py` SHALL inspect all five built `.whl` and `.tar.gz` artifacts in a dist directory (version, non-empty README description, `License-Expression: MIT`, `LICENSE`, exact `==<version>` internal `Requires-Dist`, `py.typed`, core `.pyi` stubs, `ui/_styles/*.css`, and `webcompy/template/__init__.py`) and install the built wheels into a clean isolated virtual environment to verify imports, `webcompy.__version__`, CSS asset loading, and `python -m webcompy --help`.

#### Scenario: Scoped pyproject rewriting ignores tool tables

- **WHEN** a `packages/*/pyproject.toml` contains a `version = "..."` entry under a `[tool.*]` table in addition to `[project].version`
- **THEN** `scripts/bump_version.py` SHALL update only `[project].version` and inter-package dependency pins without failing

#### Scenario: Changelog validator rejects duplicate or heading-only sections

- **WHEN** `CHANGELOG.md` contains two `## [0.0.14]` headings, or a single `## [0.0.14] - 2026-12-03` heading whose body has only `### Added` with no entries
- **THEN** `scripts/changelog_section.py 0.0.14 --strict` SHALL exit non-zero

#### Scenario: Built distribution smoke check validates all workspace distributions

- **WHEN** `scripts/verify_built_distributions.py --version <v> --dist-dir <dir>` runs against built artifacts for all five workspace packages
- **THEN** it SHALL verify wheel and sdist metadata, required non-Python assets, and clean-venv imports and CLI invocation, exiting non-zero on any defect

### Requirement: CI shall cover script/test changes and gate release PRs before merge

`.github/workflows/ci.yml` SHALL run on pull requests targeting `main`, `support/*.x`, and `release` (failing fast on any PR targeting the workflow-managed `release` pointer branch). Its `detect-scope` job SHALL detect changes under `scripts/` and `tests/` so `lint`, `typecheck`, and `test` always execute for script and test PRs, and SHALL detect release PRs (`is-release-pr`). Every PR SHALL run a fast `bump_version.py --check` consistency validation. Release PRs SHALL run the `release-guards` job (wired into `review.needs`) verifying branch prefix, version increase and pin parity, `uv lock --check`, tag uniqueness, strict `CHANGELOG.md` validation, and full five-package `uv build` + `verify_built_distributions.py` smoke verification prior to merge.

#### Scenario: Script-only PR runs lint, typecheck, and unit tests

- **WHEN** a pull request modifies only `scripts/bump_version.py` and `tests/test_release_scripts.py`
- **THEN** `detect-scope` SHALL enable `lint`, `typecheck`, and `test` in CI

#### Scenario: Release PR fails before merge on missing changelog or broken wheel

- **WHEN** a `chore/release-0.0.14` PR lacks a valid dated `## [0.0.14] - YYYY-MM-DD` section or fails distribution verification
- **THEN** `release-guards` SHALL fail and block `review`

### Requirement: Merging a release PR shall publish automatically with least-privilege jobs and manual GitHub Releases

`.github/workflows/release.yml` SHALL declare `permissions: {}` at workflow level, serialize runs under a single `concurrency` group (`cancel-in-progress: false`), and separate execution into least-privilege jobs:
1. `prepare-and-build` (`permissions: contents: read`): evaluates the Release Intent Gate (on `push` to `main` or `support/*.x` filtered to version/changelog paths, proceeds only when `v<VERSION>` tag does NOT exist on `origin` AND `scripts/changelog_section.py "$VERSION" --strict` succeeds; on `workflow_dispatch`, supports `testpypi-dry-run` and `recover-release`), verifies `bump_version.py --check` and `uv lock --check`, stamps an ephemeral `X.Y.Z.dev<run_number>` version on TestPyPI dry runs without committing, builds all five distributions without installing dev dependencies, runs `verify_built_distributions.py`, and uploads built `.whl` and `.tar.gz` artifacts.
2. Per-package publish jobs `publish-testpypi-<package>` (`environment: testpypi-<package>`, `permissions: id-token: write`) and `publish-pypi-<package>` (`environment: release-<package>`, `permissions: id-token: write`): download built artifacts only and publish in dependency order (`webcompy`, then `webcompy-server` and `webcompy-data`, then `webcompy-cli` and `webcompy-testing`) via job `needs:` and OIDC Trusted Publishing with `uv publish --check-url` per-file idempotence and PEP 740 digital attestations. Per-package environments scope each OIDC token to a single distribution and satisfy PyPI's pending-publisher uniqueness constraint across monorepo packages.
3. `finalize-release` (`permissions: contents: write`, gated on all five `publish-pypi-*` jobs): creates and pushes annotated tag `v<VERSION>` (skip if exists), advances `refs/heads/release` only for stable versions strictly newer than `origin/release`, and writes the tag name, extracted changelog section, and artifact reference to `$GITHUB_STEP_SUMMARY`. The workflow SHALL NOT invoke `gh release create`; GitHub Release pages SHALL be created and maintained manually from the pushed tags.

#### Scenario: Release PR merge publishes all workspace distributions and tags without creating a GitHub Release

- **WHEN** a `chore/release-0.0.14` PR with a valid `CHANGELOG.md` section merges into `main`
- **THEN** `release.yml` SHALL build and smoke-test all five distributions, publish them to PyPI in dependency order via OIDC, push annotated tag `v0.0.14`, advance `refs/heads/release` to the released commit, write release details to `$GITHUB_STEP_SUMMARY`, and NOT call `gh release create`

#### Scenario: Post-release feature merge to main is inert

- **WHEN** a normal feature PR merges into `main` while `v0.0.14` already exists on `origin` (or while `CHANGELOG.md` has no section for the current version)
- **THEN** `release.yml` SHALL run no build, publish, tag, or `release`-branch update steps

#### Scenario: Partial upload failure recovers at file granularity

- **WHEN** a wheel uploads to PyPI and its companion sdist fails transiently, and the workflow is re-run (or `mode=recover-release` is dispatched)
- **THEN** `uv publish --check-url` SHALL skip the already-uploaded wheel, upload the missing sdist, and proceed to tagging and pointer update without error

#### Scenario: Repeated TestPyPI dry runs succeed without version collision

- **WHEN** `workflow_dispatch` runs with `mode=testpypi-dry-run` multiple times on the same repository version
- **THEN** each run SHALL build and publish a distinct `X.Y.Z.dev<run_number>` version to TestPyPI under the per-package `testpypi-<package>` environments without tagging, publishing to PyPI, or moving `release`

### Requirement: Documentation builds shall support development and release variants without in-repo hosting config

Documentation hosting SHALL continue to use Cloudflare Pages' external Git integration and Cloudflare-side build scripts with no Cloudflare configuration files, `wrangler` setup, or Cloudflare tokens in the repository: `main` builds `dev.webcompy.net` (and PR previews) with `WEBCOMPY_DOCS_VARIANT=dev`, while `release` builds `webcompy.net` with `WEBCOMPY_DOCS_VARIANT` unset. When `WEBCOMPY_DOCS_VARIANT=dev` is set, `docs_app` SHALL render a top-level development banner linking to `https://webcompy.net` placed after `.skip-link` and before `DocsNavbar` (keeping SSR/browser hydration parity via `use_state`, using inline styling so release builds emit zero `.dev-banner` DOM or CSS traces, and inheriting `--color-link` for WCAG 2.1 AA contrast in light and dark modes) and SHALL emit `<meta name="robots" content="noindex, nofollow">` while omitting `google-site-verification`. When `WEBCOMPY_DOCS_VARIANT` is unset, `docs_app` SHALL render no development banner, emit no `noindex` meta tag, and retain `google-site-verification`. `docs_app/_llms.py` SHALL keep `SITE_BASE_URL = "https://webcompy.net"` canonical.

#### Scenario: Development docs render accessible banner and noindex metadata

- **WHEN** `docs_app` is rendered or generated with `WEBCOMPY_DOCS_VARIANT=dev`
- **THEN** every page SHALL render `div.dev-banner[role="note"]` after `a.skip-link` and before `<nav>` linking to `https://webcompy.net` without inline `--color-accent`
- **AND** `<head>` SHALL contain `<meta name="robots" content="noindex, nofollow">` and SHALL NOT contain `google-site-verification`

#### Scenario: Release and local docs omit banner and noindex traces

- **WHEN** `docs_app` is rendered or generated without `WEBCOMPY_DOCS_VARIANT=dev`
- **THEN** no page SHALL contain `dev-banner` in DOM or inline/scoped CSS and no `<meta name="robots" content="noindex, nofollow">` SHALL be emitted
- **AND** `<meta name="google-site-verification" ...>` SHALL remain present
