# Proposal: chore-release-process

## Why

WebComPy is ready to begin repeatable, automated PyPI releases starting with `v0.0.14` across all four workspace distributions (`webcompy`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`). Today the repository has no automated release workflow, no changelog convention, no lockstep version bumping or verification utility across package versions and internal dependency pins, no pre-publish wheel/sdist smoke verification, and only a single documentation deployment serving unreleased `main` directly at `webcompy.net`. Establishing a clean, low-friction release pipeline now turns every release into a single reviewed pull request merge without disrupting day-to-day development or adding hosting configuration to the repository.

## What Changes

- Maintain a single permanent development branch (`main`, default branch; squash-merge friendly, zero back-merge PRs) paired with a workflow-managed `release` pointer branch that tracks the latest **stable** released commit of the repository. Release preparation pull requests use `chore/release-<version>` into `main`; optional out-of-band patch maintenance branches (`support/<major>.<minor>.x` branched from a release tag) accept `hotfix/*` pull requests when `main` already carries unreleased breaking changes.
- Adopt lockstep PEP 440 versioning (semantic `X.Y.Z` plus pre-releases `X.Y.ZaN`, `X.Y.ZbN`, `X.Y.ZrcN`) across the five version declarations (the four `packages/*/pyproject.toml` `[project].version` fields and `packages/webcompy/src/webcompy/_version.py`) and all lockstep inter-package dependency/extra pins (`==<version>`).
- Add stdlib-only repository utilities:
  - `scripts/bump_version.py` to update and validate all five version fields and inter-package lockstep pins (scoped to `[project]` / `[project.optional-dependencies]`), compute increments (including pre-releases), stamp ephemeral `.dev<N>` versions for repeatable TestPyPI dry runs, list categorized changes since the last release tag, and compare/classify PEP 440 versions.
  - `scripts/changelog_section.py` to validate unique, dated (`## [X.Y.Z] - YYYY-MM-DD`), non-empty `CHANGELOG.md` sections and extract their body text.
  - `scripts/verify_built_distributions.py` to inspect built `.whl` and `.tar.gz` artifacts (`METADATA`/`PKG-INFO`, lockstep `Requires-Dist` pins, `LICENSE`, `py.typed`, `.pyi` stubs, `ui/_styles/*.css`, `webcompy/template/__init__.py`) and run a clean isolated virtual-environment import and CLI smoke test.
- Introduce `CHANGELOG.md` (Keep a Changelog format) containing only header prose and an empty `## [Unreleased]` section so merging this change itself triggers no publication.
- Extend `.github/workflows/ci.yml`:
  - Widen pull-request branch triggers to `[main, 'support/*.x']`.
  - Extend `detect-scope` to cover `scripts/` and `tests/` (so script/test changes always run `lint`, `typecheck`, and `test`) and detect release PRs (`is-release-pr`).
  - Run an always-on fast `bump_version.py --check` in the `openspec` job.
  - Add a `release-guards` job (wired into `review.needs`) for release/hotfix PRs enforcing branch prefix rules, version increase and lockstep pin consistency, `uv lock --check`, tag uniqueness, strict `CHANGELOG.md` section presence, and full four-package build + smoke verification before merge.
- Add `.github/workflows/release.yml` with strict least-privilege job separation (`permissions: {}` at workflow level):
  1. `prepare-and-build` (`contents: read`): Release Intent Gate (`v<VERSION>` tag absent AND valid `CHANGELOG.md` section on push; `testpypi-dry-run` and `recover-release` modes via `workflow_dispatch`), version + `uv.lock` checks, ephemeral `.dev<run_number>` stamping on dry runs, `uv build` + `verify_built_distributions.py`, and artifact upload.
  2. `publish-testpypi` (`environment: testpypi`, `id-token: write`): OIDC Trusted Publishing with per-file `--check-url` idempotence for dry runs.
  3. `publish-pypi` (`environment: release`, `id-token: write`): OIDC Trusted Publishing in dependency order (`webcompy` → `webcompy-server` → `webcompy-cli`, `webcompy-testing`) with per-file `--check-url` idempotence and PEP 740 digital attestations.
  4. `finalize-release` (`contents: write`): automatic annotated `v<VERSION>` tag creation/push (skip if exists), advancing the `release` pointer branch **only for stable releases strictly newer than `origin/release`**, and emitting the extracted changelog section, tag name, and artifact name to `$GITHUB_STEP_SUMMARY`. GitHub Release pages are authored manually from the pushed tags (`gh release create` is intentionally not invoked).
- Support dual Cloudflare Pages documentation hosting without storing any Cloudflare configuration, `wrangler` setup, or API tokens in this repository: Cloudflare's existing Git integration builds `dev.webcompy.net` (and PR previews) from `main` with `WEBCOMPY_DOCS_VARIANT=dev`, and builds `webcompy.net` from `release` with the variable unset. When `WEBCOMPY_DOCS_VARIANT=dev` is set, `docs_app` renders an inline development banner (placed after `.skip-link` and before `DocsNavbar`, inheriting `--color-link` for WCAG 2.1 AA contrast across light/dark themes, leaving zero banner traces in release builds) and emits `<meta name="robots" content="noindex, nofollow">` while omitting `google-site-verification`.
- Update repository governance and contributor docs (`openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `AGENTS.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`), including a maintainer transition runbook targeting `v0.0.14` as the first automated release.

## Capabilities

### New Capabilities

- `release-process`: Branch and release-pointer model, lockstep PEP 440 versioning and internal pin governance, release utility scripts, changelog policy and Release Intent Gate, least-privilege automated PyPI/tag/pointer-branch pipeline, and dual-variant documentation builds (`WEBCOMPY_DOCS_VARIANT=dev`).

### Modified Capabilities

- None. (CI workflow, `docs_app` layout/head variant behavior, and repository docs are implementation surfaces of `release-process`; existing `docs-llms-txt`, `docs-site-home`, `docs-site-documents`, and `design-tokens` invariants are preserved.)

## Known Issues Addressed

- "The latest releases are not yet published to PyPI — the docs install guides resolve `webcompy`, `webcompy-server`, `webcompy-cli`, and `webcompy-testing` from GitHub via `#subdirectory=packages/<name>` git URLs." → Establishing automated OIDC PyPI publication for all four distributions provides the prerequisite for switching install guides and `docs_app/llms_preamble.md` to PyPI commands after `v0.0.14` is live (see Non-goals).
- "PyScript does not yet support installing packages from a GitHub repository — ... Until the latest release is published to PyPI, the version loaded in PyScript is the last published one." → Automated PyPI releases (including pre-releases such as `0.0.14rc1`) allow PyScript `packages` entries to resolve current releases directly from PyPI.

## Impact

- New files: `.github/workflows/release.yml`, `scripts/bump_version.py`, `scripts/changelog_section.py`, `scripts/verify_built_distributions.py`, `CHANGELOG.md`, `tests/test_release_scripts.py`, and `openspec/specs/release-process/spec.md` (synced at archive time).
- Modified files: `.github/workflows/ci.yml`, `docs_app/layout/__init__.py`, `docs_app/app.py`, `tests/test_docs_page.py`, `tests/.dualrun/ineligible.json`, `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `AGENTS.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`.
- External (manual) setup outside the repository: GitHub `release` and `testpypi` environments; PyPI and TestPyPI Trusted Publishers for all four distributions; initial `release` branch creation; Cloudflare Pages project split (`main` → `dev.webcompy.net` with previews enabled and `WEBCOMPY_DOCS_VARIANT=dev`, `release` → `webcompy.net` with previews disabled) continuing to use Cloudflare's Git integration and Cloudflare-side build scripts.
- Prerequisite completed separately: PR #329 (`chore/package-distribution-readiness`) already added lockstep internal dependency pins (`==0.0.13`), per-package `README.md` / `LICENSE` (PEP 639), and satellite `py.typed` markers.

## Non-goals

- No automatic GitHub Release page creation (`gh release create` or drafts): GitHub Releases are created and curated manually from the automatically pushed `v<VERSION>` tags.
- No Cloudflare Pages configuration files (`wrangler.toml`), Wrangler CLI steps, or Cloudflare API tokens inside this repository: builds and PR previews continue to be triggered and executed by Cloudflare Pages' Git integration.
- No permanent `development` branch or mandatory back-merge PR workflow.
- No change to `docs_app/_llms.py` `SITE_BASE_URL`: `llms.txt` remains canonical at `https://webcompy.net` even on dev previews.
- No rewrite of `docs_app/documents/installation.md`, `README*.md`, or `docs_app/llms_preamble.md` to PyPI-based install commands yet (follow-up change once `v0.0.14` is live on PyPI).
- No release of `v0.0.14` itself in this PR: this change ships the release machinery inert (`CHANGELOG.md` holds only `## [Unreleased]`), and `v0.0.14` is cut via a subsequent `chore/release-0.0.14` PR after external setup and a TestPyPI dry run succeed.
