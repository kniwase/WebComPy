# Tasks: chore-release-process

## 1. Release utility scripts and changelog scaffold

- [x] 1.1 Create `scripts/bump_version.py` (stdlib-only): PEP 440 parsing & ordering (`X.Y.Z` + `aN`/`bN`/`rcN`), `[project]`-scoped rewriting of all four `packages/*/pyproject.toml` version fields, `packages/webcompy/src/webcompy/_version.py`, and all lockstep inter-package `==<version>` dependency/extra pins; support explicit set, `--next major|minor|patch|a|b|rc`, `--check [--base-ref]`, `--ephemeral-dev <run_number>`, `--list-changes [--since-tag <tag>]`, `--is-prerelease`, and `--is-greater`.
- [x] 1.2 Create `scripts/changelog_section.py` (stdlib-only): extract `## [<version>]` section body, reject absent sections, duplicate version sections, empty or subheading/comment-only bodies, enforce ` - YYYY-MM-DD` date format under `--strict`, and support `--output`.
- [x] 1.3 Create `scripts/verify_built_distributions.py` (stdlib-only): inspect built `.whl` and `.tar.gz` artifacts for all four packages (version, non-empty README description, `License-Expression: MIT`, `LICENSE`, exact internal `Requires-Dist` pins, `py.typed`, core `.pyi` stubs, `ui/_styles/*.css`, `webcompy/template/__init__.py`) and run an isolated clean-venv wheel install, import, `__version__`, CSS, and `python -m webcompy --help` smoke check.
- [x] 1.4 Create root `CHANGELOG.md` scaffold in Keep a Changelog format with only header prose and an empty `## [Unreleased]` section.

## 2. CI workflow guards and scope expansion

- [x] 2.1 Update `.github/workflows/ci.yml`: widen pull-request branches to `[main, 'support/*.x']`, extend `detect-scope` with `has-script-test-changes` (`scripts/` and `tests/`) and `is-release-pr` detection, wire `has-script-test-changes` into `lint`, `typecheck`, `test`, and `review` scope context, and add an always-on fast `bump_version.py --check` step in `openspec`.
- [x] 2.2 Add the `release-guards` job in `.github/workflows/ci.yml` (wired into `review.needs`): enforce branch prefix (`chore/release-<version>` matching `^chore/release-[0-9]` for `main`, `hotfix/*` for `support/*.x`), `bump_version.py --check --base-ref`, `uv lock --check`, tag uniqueness on `origin`, `changelog_section.py --strict`, and pre-merge four-package `uv build` + `verify_built_distributions.py`.

## 3. Automated release workflow

- [x] 3.1 Create `.github/workflows/release.yml` with `permissions: {}` at top level, `concurrency: { group: release, cancel-in-progress: false }`, `push` triggers (`[main, 'support/*.x']` with version/changelog `paths`), and `workflow_dispatch` (`mode`: `testpypi-dry-run` | `recover-release`).
- [x] 3.2 Implement the four least-privilege jobs: `prepare-and-build` (`contents: read`, Release Intent Gate = tag absent AND strict changelog section, ephemeral `X.Y.Z.dev<run_number>` stamping on dry runs, `uv build` + `verify_built_distributions.py`, artifact upload), `publish-testpypi` (`environment: testpypi`, `id-token: write`, `--check-url`), `publish-pypi` (`environment: release`, `id-token: write`, dependency order, `--check-url`, PEP 740 attestations), and `finalize-release` (`contents: write`, annotated `v<VERSION>` tag push, stable-only `release` pointer branch update, `$GITHUB_STEP_SUMMARY` with changelog excerpt and artifact info; no `gh release create`).

## 4. Development docs variant and tests

- [x] 4.1 Update `docs_app/layout/__init__.py` to render an inline development banner when `WEBCOMPY_DOCS_VARIANT=dev` (placed after `.skip-link` and before `DocsNavbar`, SSR/hydration parity via `use_state`, inheriting `--color-link` for WCAG 2.1 AA contrast, zero traces in release builds).
- [x] 4.2 Update `docs_app/app.py` with a `create_docs_app` factory emitting `<meta name="robots" content="noindex, nofollow">` and omitting `google-site-verification` when `WEBCOMPY_DOCS_VARIANT=dev`.
- [x] 4.3 Add `TestDocsRootDevBanner` unit tests to `tests/test_docs_page.py` verifying dev banner presence/absence, `.skip-link` precedence, absence of `--color-accent`, and `noindex` / `google-site-verification` head parity.
- [x] 4.4 Create `tests/test_release_scripts.py` (with `# browser-dualrun: skip` and `tests/.dualrun/ineligible.json` entry) thoroughly covering `bump_version.py`, `changelog_section.py`, and `verify_built_distributions.py`.
- [x] 4.5 Review `docs_app/llms_preamble.md` (confirm canonical `https://webcompy.net` URLs and pre-PyPI note remain accurate until post-`v0.0.14` follow-up) and verify `python3 scripts/check_llms_docs.py` passes.

## 5. Governance, documentation, and verification

- [x] 5.1 Update `openspec/SPEC_INDEX.md` (`Framework Invariants`, `File → Spec Mapping`, `Current Specs`), `.agents/skills/webcompy-review/SKILL.md` (`Release Intent Gate`), and `AGENTS.md` (`CI Pipeline` and `Git Conventions`, staying well below 24,000 bytes).
- [x] 5.2 Update `CONTRIBUTING.md` and `CONTRIBUTING.ja.md` with the `main` + `release` pointer branch model, `chore/release-<version>` and `support/*.x` / `hotfix/*` procedures, PEP 440 pre-release handling, changelog policy, manual GitHub Release curation, and the First Release Transition Runbook targeting `v0.0.14` (keeping all Cloudflare config external).
- [x] 5.3 Run full local verification: `check-doc-spec-refs.py`, `check-docstrings.py`, `generate_api_reference.py --check`, `check_llms_docs.py`, `uv lock --check`, `ruff check`, `ruff format --check`, `pydoclint`, `pyright`, `pytest tests/`, YAML parsing, four-package `uv build` + `verify_built_distributions.py`, `webcompy generate` (release & dev variants), and `scripts/run-e2e-tests.sh docs-home --serving-mode=static`.
- [x] 5.4 Sync delta spec to `openspec/specs/release-process/spec.md`, archive `chore-release-process` to `openspec/changes/archive/2026-12-03-chore-release-process/`, and verify OpenSpec validation passes.

## 6. External maintainer transition setup (manual, after PR merge)

- [ ] 6.1 (manual) Create GitHub `release` and `testpypi` deployment environments.
- [ ] 6.2 (manual) Create PyPI draft projects for `webcompy-server`, `webcompy-cli`, `webcompy-testing` and register OIDC Trusted Publishers on PyPI (`environment: release`) and TestPyPI (`environment: testpypi`) for all four distributions (`kniwase/WebComPy`, workflow `release.yml`).
- [ ] 6.3 (manual) Create the initial `release` branch from `main`; configure Cloudflare Pages `dev.webcompy.net` (`main`, previews enabled, `WEBCOMPY_DOCS_VARIANT=dev`, existing CF build script) and switch existing `webcompy.net` project to branch `release` (previews disabled, no env var, existing CF build script).
- [ ] 6.4 (manual) Run `workflow_dispatch` with `mode=testpypi-dry-run` to confirm end-to-end build, smoke test, and OIDC upload, then optionally test `0.0.14rc1` before cutting `v0.0.14` (`chore/release-0.0.14` → `main`).
