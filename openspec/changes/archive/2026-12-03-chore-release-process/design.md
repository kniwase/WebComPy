# Design: chore-release-process

## Context

WebComPy ships four lockstep workspace distributions (`webcompy`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`) currently at `0.0.13`, with lockstep internal dependency pins, per-package `README.md` / `LICENSE` (PEP 639), and `py.typed` markers already established by PR #329. `webcompy` 0.0.13 exists on PyPI; the three satellite packages have not been published yet.

Constraints shaping this architecture:

- The repository uses a high-frequency PR workflow (human maintainer + AI agents) with squash-merges into `main` and an AI code review job (`webcompy-reviewer`) on every PR.
- Cloudflare Pages builds and deploys documentation via GitHub Git integration (detecting PR creation for previews and branch pushes for deployments) using build scripts configured on Cloudflare's side. No Cloudflare configuration or credentials should live in this repository.
- GitHub Actions pushes made with `GITHUB_TOKEN` suppress downstream GitHub Actions workflows (preventing loops) while still emitting standard GitHub push webhooks to external integrations such as Cloudflare Pages.
- PyPI and TestPyPI forbid re-uploading an existing file for a given distribution-version pair, even after deletion.
- Dependency DAG among published distributions: `webcompy` → `webcompy-server` → (`webcompy-cli`, `webcompy-testing`).

## Goals / Non-Goals

**Goals:**

- Keep daily development on a single permanent `main` branch with zero back-merge ceremony and full squash-merge safety.
- Make merging a small, reviewed `chore/release-<version>` PR the sole human trigger for building, smoke-testing, publishing to PyPI, tagging `v<VERSION>`, and advancing the stable `release` pointer branch.
- Enforce least privilege in CI/release workflows: never run `uv sync` or third-party dev code inside a job holding PyPI OIDC publish permissions.
- Catch packaging, lockfile, metadata, or import defects on the release PR *before* merge, not after merge.
- Support PEP 440 pre-releases (`aN`, `bN`, `rcN`) for real PyPI/PyScript verification without prematurely updating `webcompy.net`.
- Keep GitHub Releases manually curated from the automatically pushed `v<VERSION>` tags.
- Ensure `dev.webcompy.net` clearly warns readers, avoids search-engine duplicate indexing (`noindex`), maintains WCAG 2.1 AA contrast in both light and dark modes, and leaks zero banner/noindex artifacts into `webcompy.net`.

**Non-Goals:**

- Automated `gh release create` (published or draft) in GitHub Actions.
- Hosting Cloudflare build configuration, `wrangler.toml`, or Cloudflare API tokens inside the repository.
- Automated release PR bots (e.g., `release-please`); release PRs remain lightweight explicit PRs authored with `scripts/bump_version.py`.

## Decisions

### Branch model: single permanent `main` + bot-managed `release` pointer branch

A two-permanent-branch Gitflow model (`development` + `main` with mandatory back-merges) was evaluated and rejected because:
1. Squash-merging a `development` → `main` release PR breaks merge-base ancestry and causes cascading false conflicts on every subsequent back-merge.
2. Cumulative multi-PR release diffs overload the AI review job and require freezing `development` while a release PR is open.
3. Merging to `main` triggers Cloudflare Pages and PyPI in parallel, allowing docs to go live even if PyPI publishing fails.

Instead:
- **`main`** remains the single permanent default integration branch. Normal PRs (`feat/*`, `fix/*`, etc.) and release preparation PRs (`chore/release-<version>`, touching only version fields, `uv.lock`, and `CHANGELOG.md`) merge into `main` cleanly with squash-merge.
- **`release`** is a workflow-managed pointer branch always pointing to the latest **stable** released commit of the entire repository. Humans never open PRs to `release` or back-merge from it. `release.yml` updates `refs/heads/release` (`--force-with-lease`) **only after PyPI publication succeeds** and **only when the published version is non-prerelease and strictly greater than the version currently on `origin/release`**.
- **Out-of-band maintenance (`support/<major>.<minor>.x`)**: If an urgent patch is ever required while `main` contains unreleased breaking work, a maintainer creates `support/<major>.<minor>.x` from the target release tag and merges a `hotfix/*` PR into it. Both `ci.yml` and `release.yml` support `support/*.x`, and `finalize-release` advances `release` only if the patch version exceeds `origin/release`.
- **Naming compatibility**: Using `release` as the pointer branch, `chore/release-<version>` for release PRs, and `support/<major>.<minor>.x` for maintenance branches avoids Git's `refs/heads/release` vs `refs/heads/release/*` ref collision and complies with the repository's existing `<type>/<description>` branch prefix convention and PR checklist.

### Release Intent Gate on a single `main` branch

Because post-release feature commits continue to land on `main` while `pyproject.toml` and `CHANGELOG.md` retain the last released version, a changelog-only gate would re-fire on every subsequent push. The gate is therefore a two-part predicate:
- On `push` to `main` or `support/*.x` (filtered by `paths` on `packages/*/pyproject.toml`, `packages/webcompy/src/webcompy/_version.py`, and `CHANGELOG.md` to keep Actions history quiet on ordinary feature merges), release proceeds if and only if **`v<VERSION>` does NOT exist on `origin` AND `scripts/changelog_section.py "$VERSION" --strict` succeeds**.
- Partial-failure recovery works naturally: because tag `v<VERSION>` is pushed *after* `publish-pypi` succeeds, a failed publish leaves the tag absent, so re-running failed jobs or dispatching `mode=recover-release` safely completes remaining uploads. For post-tag failures (e.g., transient error updating `release` branch), `mode=recover-release` on `main` or `support/*.x` bypasses the tag-absent early exit and relies on per-step idempotence.

### Least-privilege 4-job release workflow and file-level idempotence

`release.yml` declares `permissions: {}` at workflow level and separates responsibilities into four jobs:
1. `prepare-and-build` (`permissions: contents: read`): uses `astral-sh/setup-uv@v7` directly (no Node.js, no `uv sync`), evaluates the Release Intent Gate, runs `bump_version.py --check` and `uv lock --check`, builds all four distributions via `uv build`, runs `scripts/verify_built_distributions.py` (wheel/sdist metadata inspection + isolated clean-venv import & CLI smoke test), and uploads `dist/*/*.whl` and `dist/*/*.tar.gz`.
2. `publish-testpypi` (`environment: testpypi`, `permissions: id-token: write`): downloads artifacts only (no repo checkout) and publishes to TestPyPI.
3. `publish-pypi` (`environment: release`, `permissions: id-token: write`): downloads artifacts only and publishes to PyPI in dependency order (`webcompy` → `webcompy-server` → `webcompy-cli`, `webcompy-testing`) with PEP 740 digital attestations.
4. `finalize-release` (`permissions: contents: write`, `needs: [prepare-and-build, publish-pypi]`): creates/pushes annotated tag `v<VERSION>` (skip if exists), advances `release` pointer branch if stable and newer than `origin/release`, and writes the extracted `CHANGELOG.md` section, tag name, and artifact name into `$GITHUB_STEP_SUMMARY` for manual GitHub Release curation.

File-level idempotence uses `uv publish`'s native `--check-url` (`https://pypi.org/simple/` / `https://test.pypi.org/simple/`) instead of querying PyPI's JSON API: if a wheel uploads and its companion sdist fails transiently, `--check-url` checks each file individually on re-run instead of seeing HTTP 200 for the release and skipping the missing sdist forever.

Repeatable TestPyPI dry runs: because TestPyPI rejects re-uploading the same version, `mode=testpypi-dry-run` invokes `scripts/bump_version.py --ephemeral-dev "$GITHUB_RUN_NUMBER"` inside the CI workspace (never committed) to stamp a unique PEP 440 version `X.Y.Z.dev<run_number>` across all five version fields and lockstep internal dependency pins, guaranteeing every dry run exercises the full build, smoke test, and OIDC upload path.

### Versioning and lockstep internal pins (`bump_version.py`)

`scripts/bump_version.py` stays stdlib-only and parses PEP 440 final and pre-release versions (`X.Y.Z`, `X.Y.ZaN`, `X.Y.ZbN`, `X.Y.ZrcN`) using an exact ordering tuple `(major, minor, patch, stage_rank, pre_num)`. Rewriting is scoped strictly to `[project]` and `[project.optional-dependencies]` tables in `packages/*/pyproject.toml` (preventing collisions with any `[tool.*]` `version` keys) and maintains both the five version declarations and every lockstep inter-package dependency pin (`webcompy==<v>`, `webcompy-server==<v>`, `webcompy-cli==<v>`, `webcompy-testing==<v>`). `--list-changes` discovers the latest `v*` tag (via `git describe --tags --abbrev=0`, overridable with `--since-tag`) so changelog drafting lists only changes since the previous release, grouped by Conventional Commit type.

### CI scope coverage and pre-merge release verification (`ci.yml`)

- `detect-scope` adds `has-script-test-changes` (`^(scripts/|tests/)`) wired into `lint`, `typecheck`, `test`, and `review` scope context so release-script and unit-test PRs always run full lint/typecheck/pytest without triggering unrelated browser/E2E matrices.
- `openspec` runs `python3 scripts/bump_version.py --check` on every PR for fast drift detection.
- `release-guards` triggers when `is-release-pr == 'true'` (`chore/release-*`, `hotfix/*`, `support/*.x` target, or any change to package version vs base), verifying branch prefix rules, `--check --base-ref`, `uv lock --check`, tag absence, `changelog_section.py --strict`, and building + running `verify_built_distributions.py` before merge.

### Development docs variant (`docs_app/`) and Cloudflare Pages integration

Cloudflare Pages keeps its existing external Git integration and build scripts:
- `dev.webcompy.net` tracks `main` with PR previews enabled and `WEBCOMPY_DOCS_VARIANT=dev` set for both Production and Preview deployments.
- `webcompy.net` tracks `release` with PR previews disabled and `WEBCOMPY_DOCS_VARIANT` unset.

Inside `docs_app/`:
- **Banner (`docs_app/layout/__init__.py`)**: `DocsRoot` derives `is_dev_docs = use_state(lambda: os.environ.get("WEBCOMPY_DOCS_VARIANT", "") == "dev")` so SSR signal-value transfer preserves hydration parity. `_dev_banner()` is placed **after `.skip-link` and before `DocsNavbar(pages)`** so the first `Tab` key press continues to focus "Skip to main content". The banner stays an inline plain render (not added to `DocsRoot.scoped_style`) so release builds contain zero `.dev-banner` DOM or CSS traces; its link sets only `font-weight: 600` and inherits global `@layer components` `a` (`var(--color-link)` / `var(--color-link-hover)`), satisfying WCAG 2.1 AA contrast (`>= 4.5:1`) in both light (`#0969da` on `#f6f8fa`, ~5.1:1) and dark (`#4493f8` on `#161b22`, ~5.5:1) themes.
- **Crawler protection (`docs_app/app.py`)**: A factory `create_docs_app(*, is_dev: bool | None = None)` sets `<meta name="robots" content="noindex, nofollow">` and omits `google-site-verification` when `WEBCOMPY_DOCS_VARIANT=dev`, preventing duplicate SEO indexing of `dev.webcompy.net` and PR previews while leaving `webcompy.net` unchanged.
- **`llms.txt` (`docs_app/_llms.py`)**: Keeps `SITE_BASE_URL = "https://webcompy.net"` canonical across builds.

## Risks / Trade-offs

- [Cloudflare Pages `push` webhook behavior on `GITHUB_TOKEN` pushes to `release`] → GitHub emits external app webhooks on `GITHUB_TOKEN` pushes (only Actions-to-Actions triggers are suppressed); explicitly verified in the transition runbook when cutting `v0.0.14`.
- [Pre-release followed by final release on `main` (e.g., `0.0.14rc1` → `0.0.14`)] → `v0.0.14rc1` publishes to PyPI and tags `v0.0.14rc1` without moving `release` (so `webcompy.net` remains untouched); the subsequent `chore/release-0.0.14` PR passes strict comparison (`0.0.14 > 0.0.14rc1`), publishes `0.0.14`, tags `v0.0.14`, and advances `release`.
- [`verify_built_distributions.py` isolated venv install needs network access to install third-party deps in CI] → Runs on GitHub-hosted runners (which have PyPI access) and supports a `--no-deps` / local wheel fallback flag for offline unit tests.
- [Manual GitHub Release curation could be forgotten after tag push] → `finalize-release` prints the tag name, extracted changelog body, and artifact download name prominently in `$GITHUB_STEP_SUMMARY` as a ready-to-copy checklist.

## Open Questions

- None. All branch naming, Cloudflare integration, PEP 440 pre-release, manual GitHub Release, and initial `v0.0.14` target decisions are confirmed.
