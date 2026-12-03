# Contributing to WebComPy

## Welcome

WebComPy is a Python frontend framework that runs in the browser via PyScript.
This project assumes AI-assisted development — all contributors (human and AI agents)
collaborate through the same workflows.

**For AI agents**: Read [AGENTS.md](AGENTS.md) for the detailed technical reference
including commands, framework invariants, file-to-spec mapping, and git conventions.

---

## Development Setup

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) package manager

### Install

```bash
git clone https://github.com/kniwase/WebComPy.git
cd WebComPy
uv sync
```

The project is a [uv workspace](https://docs.astral.sh/uv/concepts/projects/workspaces/)
with four packages under `packages/`:
- `packages/webcompy/` — Core browser runtime (zero external deps)
- `packages/webcompy-server/` — Server-side rendering
- `packages/webcompy-cli/` — CLI tools (dev server, SSG, project init)
- `packages/webcompy-testing/` — Testing utilities

To build a wheel for an individual package (e.g., for PyScript):

```bash
uv build --package webcompy
uv build --package webcompy-server
```

Install Playwright for E2E tests (if needed):

```bash
uv sync --group dev
uv run playwright install chromium
```

### Quick Commands

```bash
uv run python -m webcompy start --dev --app docs_app.bootstrap:app     # Dev server
uv run python -m webcompy generate --app docs_app.bootstrap:app         # Static site
uv run ruff check .                                                   # Lint
uv run ruff format .                                                   # Format
uv run pyright                                                         # Type check
uv run python -m pytest tests/ --tb=short                             # Unit tests only
scripts/run-e2e-tests.sh                                               # E2E tests (core + docs, prod + static)
```

See [AGENTS.md](AGENTS.md#commands-reference) for the full command reference.

---

## The Development Workflow

WebComPy uses [OpenSpec](https://github.com/fission-ai/openspec) for spec-driven
development. All non-trivial changes go through a structured lifecycle:

```
Explore → Propose → Apply Changes → Sync Specs → Archive
```

### Explore

Investigate problems, compare approaches, clarify requirements.

- Ask questions in [Discussions](https://github.com/kniwase/WebComPy/discussions)
- Search existing specs under `openspec/specs/`
- Review related discussions and PRs
- Run `/opsx-explore` (OpenCode / Claude Code) or `/openspec-explore` (Antigravity / Claude Code)

### Propose

Create a change proposal with design, specs, tasks.

1. **Name the change**: `<type>-<short-description>` (e.g., `feat-list-reconciliation`).
   Type must be one of: `feat`, `fix`, `refactor`, `docs`, `chore`, `test`, `perf`.
2. **Create artifacts** under `openspec/changes/<name>/` using the OpenSpec skills:
   - `openspec-new-change` to scaffold the change directory
   - `openspec-propose` to walk through artifact creation (or `openspec-ff-change`
     for a single-shot flow that fills every artifact at once)
   - `proposal.md` — Motivation, scope, non-goals, known issues addressed
   - `design.md` — Technical approach and design decisions
   - `specs/` — Behavior specifications from the developer's perspective
   - `tasks.md` — Implementation tasks (each ≤2 hours)
3. **Commit the artifacts** with `git add` and `git commit` following the
   commit message convention (`<type>: <description>`).

### Apply Changes

Implement tasks from the proposal using the `openspec-apply-change` skill.

- Work through `tasks.md` in order, producing one commit per task
- The change's status becomes `complete` when all tasks are done
- For combined PRs (proposal + implementation in one PR), Apply Changes
  happens before Sync Specs on the same branch
- For proposal-only PRs, Apply Changes starts after the proposal PR is merged

### Sync Specs

Required before submitting any implementation PR (when the change status is `complete`):

1. Run `openspec-sync-specs` to merge delta specs from `openspec/changes/<name>/specs/`
   into the main specs at `openspec/specs/<capability>/spec.md`.
2. Commit the resulting changes to `openspec/specs/` following the commit message
   convention.

Not applicable for proposal-only PRs (status remains `in-progress`).

### Archive

Required before submitting any implementation PR (when the change status is `complete`):

1. Run `openspec-archive-change` to move the change from `openspec/changes/<name>/`
   to `openspec/changes/archive/YYYY-MM-DD-<name>/`.
2. Commit the move following the commit message convention.

CI's `openspec-check` job blocks merge when a `complete` change is not archived,
so this step must complete before PR submission.

Not applicable for proposal-only PRs (status remains `in-progress`).

For PR submission mechanics, see the **Pull Request Process** section.

### Spec Writing Guidelines

- Write from the **developer's or end-user's perspective**, not the implementation's
- Use `## Purpose` to explain why and what problem it solves
- Use `## Requirements` with `### Requirement:` and `#### Scenario:` blocks
  using `WHEN/THEN/AND` format
- Describe **observable behavior**, not class hierarchies or method signatures
- Internal refactoring (no user-facing change) doesn't need a spec change

---

## Using AI Agents and Skills

Reusable domain knowledge lives in Agent Skills under `.agents/skills/` and slash commands under `.agents/commands/` as the single source of truth (SSOT). Two thin permission-sandboxed agents (`webcompy-reviewer`, `webcompy-inspector`) wrap the review and inspect skills where supported; prefer loading a skill directly unless an agent's sandbox is required.

### Supported Coding Harnesses

| Harness | Project Rules | Skills Discovery | Slash Commands | Sandboxed Agents |
|---|---|---|---|---|
| **OpenCode** | `AGENTS.md` | `.agents/skills/` (native) | `.opencode/commands/` → `.agents/commands/` (`/opsx-*`) | `.opencode/agents/*.md` (also used by CI) |
| **Antigravity** | `AGENTS.md` | `.agents/skills/` (native) | `/<skill-name>` (e.g., `/openspec-propose`, `/webcompy-review`) | Built-in subagents + skills |
| **Claude Code** | `CLAUDE.md` → `AGENTS.md` | `.claude/skills/` → `.agents/skills/` | `.claude/commands/` → `.agents/commands/` (`/opsx-*`, `/<skill-name>`) | `.claude/agents/*.md` |
| **Codex CLI / Cursor / Gemini CLI** | `AGENTS.md` | `.agents/skills/` (native) | Harness-specific or skill invocation | Harness-specific |

### Available Skills and Agents

Skills (auto-loaded by compatible harnesses when their description matches the task, or invoked directly):

| Skill | Use for |
|---|---|
| `webcompy-review` | Spec-driven code review of WebComPy changes |
| `webcompy-inspect` | Browser verification via the `webcompy inspect` CLI |
| `webcompy-browser-development` | Browser-side runtime (reactive, elements, router, browser API) |
| `webcompy-server-development` | Server-side code (CLI, dev server, SSG) |
| `webcompy-component-development` | UI components and docs_app |
| `webcompy-docs-development` | Documentation site under `docs_app/` |
| `webcompy-local-ci` | Runs lint, typecheck, and unit tests locally |

Agents (provide permission sandboxes; load their companion skill):

| Agent | Responsibility |
|---|---|
| `webcompy-reviewer` | Automated pull request review against OpenSpec specs (OpenCode used by CI; Claude Code `.claude/agents/` locally) |
| `webcompy-inspector` | Browser verification via `webcompy inspect` (subagent-only) |

### Delegating Tasks

```text
"Implement the reactive list reconciliation"
→ webcompy-browser-development skill

"Update the CLI help text"
→ webcompy-server-development skill

"Run CI checks before pushing"
→ webcompy-local-ci skill

"Review this diff against specs"
→ webcompy-review skill (or webcompy-reviewer subagent for sandboxed invocation)
```

### How Reviews Work

Every PR is reviewed in CI by the `webcompy-reviewer` OpenCode agent after checks pass. The reviewer:

1. Classifies changed files by subsystem
2. Reads corresponding OpenSpec specs
3. Checks for spec violations, logic bugs, and design issues
4. Posts a structured review in the PR

The review verdict is either `approved` or `changes_requested`.
If `changes_requested`, the PR is blocked until addressed.

Review results are visible as a PR comment with the history of all review rounds.

---

## Making Changes

### Branch Model

The repository uses a single permanent development branch paired with a
workflow-managed release pointer (see `openspec/specs/release-process/spec.md`):

- `main` — the default integration branch. All feature, fix, documentation, and
  release preparation PRs (`chore/release-<version>`) merge into `main` (squash
  merges are safe; no back-merge PRs are required). Cloudflare Pages builds
  `dev.webcompy.net` and PR previews from `main`.
- `release` — a workflow-managed pointer branch always pointing to the latest
  **stable** released commit of the repository. Never open PRs into `release`;
  the Release workflow updates it automatically after PyPI publication succeeds
  for a stable version, triggering Cloudflare Pages to build `webcompy.net`.
- `support/<major>.<minor>.x` (optional) — created on demand from a release tag
  only when an urgent patch must ship while `main` already carries unreleased
  breaking changes; accepts `hotfix/*` PRs only.

### Branch Naming

```
<type>/<description>        # e.g., feat/add-di-system, fix/reactive-update-order
chore/release-<version>     # release preparation PR targeting main (e.g., chore/release-0.0.14)
hotfix/<description>        # urgent patch PR targeting support/<major>.<minor>.x
```

### Commit Messages

```
<type>: <description>

Co-Authored-By: <harness-name> <noreply@...>
```

Where `<type>` is one of: `feat`, `fix`, `refactor`, `docs`, `chore`, `test`, `style`, `perf`.

Include a `Co-Authored-By:` trailer for AI-assisted commits using the coding harness or tool's standard trailer (e.g., `opencode <noreply@opencode.ai>`, `Claude <noreply@anthropic.com>`, `Antigravity <noreply@google.com>`). Omit the trailer on human-only commits.

### Code Conventions

- Python 3.12+ with type annotations throughout
- Package management with `uv` — use `uv add` and `uv lock`
- No comments in code unless explicitly requested
- Component classes use `@component_template`, `@on_before_rendering`
- Reactive state primitives are specified in `openspec/specs/reactive/spec.md` and `openspec/specs/composables/spec.md`
See [openspec/SPEC_INDEX.md](openspec/SPEC_INDEX.md#framework-invariants) for critical invariants
(dual-environment architecture, DI scope rules, reactive contracts, etc.).

### Testing

Unit tests, browser tests, and E2E tests live in physically separate directories
and use distinct invocation paths:

- Unit tests: `uv run python -m pytest tests/ --tb=short` (runs only tests under `tests/`)
- Browser tests: `scripts/run-browser-tests.sh` (canonical entry point; auto-sets `WEBCOMPY_RUN_BROWSER=1`)
  - Executes `tests/browser/**` inside a real PyScript runtime in headless Chromium
  - Source-mount dev loop: `WEBCOMPY_BROWSER_SOURCE=1 scripts/run-browser-tests.sh`
  - Direct invocation (`uv run pytest tests/browser/`) fails with `pytest.UsageError`
    unless the `WEBCOMPY_RUN_BROWSER=1` environment variable is set
  - Browser tests are excluded from default discovery even when
    `WEBCOMPY_RUN_BROWSER=1` is set, unless a path argument explicitly selects
    `tests/browser/**` (a gated bare `uv run pytest` stays on the unit tier)
  - Browser test functions are plain module-level functions in pilots;
    class-based tests are technically supported via `::` qualname resolution
    but not exercised, while stacked `@pytest.mark.parametrize` marks and
    duplicate parameter values within a single mark are rejected by both the
    driver and the in-page runner (ambiguous payload dispatch)
  - Top-level imports in browser test modules must be CPython-importable;
    `import js` / `from pyscript import ...` belong inside function bodies
    and `Fake*` symbol imports from `webcompy_testing` are forbidden at top
    level (`webcompy_testing.browser_runner` is allowed as the tier API)
    (enforced by `scripts/check-browser-imports.py`)
- E2E tests: `scripts/run-e2e-tests.sh` (canonical entry point; auto-sets `WEBCOMPY_RUN_E2E=1`)
- E2E for a single group: `scripts/run-e2e-tests.sh <group-name>`
- Direct invocation of E2E tests (`uv run pytest e2e/`) fails with `pytest.UsageError`
  unless the `WEBCOMPY_RUN_E2E=1` environment variable is set.
- When adding E2E test files, update both `scripts/run-e2e-tests.sh` groups
  and `.github/workflows/ci.yml`

### Browser Dual-Run, Probes, and PyScript Version Bumps

Three extensions build on the browser test tier: the dual-run sweep
(`browser-dualrun`), the environment probe battery and version-bump sweep
(`browser-probes`), and ad-hoc in-interpreter evaluation
(`inspect-pyexec`). Their requirements live in the owning OpenSpec specs.

**Dual-run sweep** (informational) re-executes dual-run-eligible modules from
`tests/` inside the harness PyScript interpreter and diffs the outcomes with
the CPython run:

```bash
scripts/run-browser-tests.sh --dual          # writes artifacts/browser-dualrun.json
```

Eligibility is decided by a read-only AST pass in
`webcompy_cli/_browser_probes.py`. A module is ineligible when its top level
imports `js` / `pyscript` / `pyodide`, `e2e.*`, or `Fake*` symbols from
`webcompy_testing`, or when it contains module-scope side-effecting calls
(`pytest.mark.*` / `pytest.fixture(...)` call chains are allowed). Function-local
browser-only imports do not disqualify a module. A standalone comment line
overrides the judgment:

```python
# browser-dualrun: eligible   # force an ineligible module into the sweep
# browser-dualrun: skip       # keep an eligible module out of the sweep
```

The reviewed baseline lives at `tests/.dualrun/` (`eligible.txt`,
`ineligible.json`). Regenerate it after changing eligibility-relevant code or
pragmas:

```bash
python -c "from pathlib import Path; from webcompy_cli._browser_probes import classify_tests, write_baseline; write_baseline(classify_tests(Path.cwd()), Path('tests/.dualrun'))"
```

Divergence buckets are informational by default — they never fail CI.
Promote a bucket to a hard gate only after triage, via a future change.

**Environment probes** codify PyScript-runtime contracts as ordinary browser-tier
tests under `tests/browser/probes/test_probe_*.py`; the module docstring is the
human-readable contract statement. New probe files are auto-discovered by the
harness manifest with no registration. Probes are a hard gate:

```bash
scripts/run-browser-tests.sh --probes
```

Probe assertions must reflect *observed* runtime behavior: run a new probe,
then freeze the observed contract into its assertions and docstring.

**PyScript version bump procedure**:

1. Add the candidate release to `PYSCRIPT_TO_PYODIDE` in
   `packages/webcompy-cli/src/webcompy_cli/_pyodide_lock.py` (one mapping line;
   the sweep resolves candidate assets through it).
2. Run the sweep locally:
   `scripts/run-browser-version-sweep.sh <candidate>` — this executes the probe
   battery at the pinned version and at the candidate, then writes
   `artifacts/browser-version-sweep.json`. Exit code is nonzero when any probe
   regressed (passed at the pinned version but failed at the candidate).
3. Optionally dispatch the manual GitHub Actions workflow **browser-version-sweep**
   with input `pyscript_candidate_version`.
4. Only after a clean sweep, change the pin by updating `PYSCRIPT_VERSION`
   in `packages/webcompy-server/src/webcompy_server/_html.py` (plus the
   mapping entry, which step 1 already added). Candidate assets are never
   promoted automatically.

**`webcompy inspect pyexec`** evaluates ad-hoc Python inside the harness
interpreter (never on a production server process):

```bash
uv run python -m webcompy inspect pyexec "print(2+2)"        # single-shot JSON
uv run python -m webcompy inspect pyexec --file snippet.py   # evaluate a file
uv run python -m webcompy inspect pyexec --repl              # REPL over stdin lines
```

---

## Pull Request Process

### Submit

- **Template**: `.github/PULL_REQUEST_TEMPLATE.md` (the only template used for all PRs)
- **PR title and body language**: the PR title and the PR body (Description,
  Related Resources, checklist explanations, etc.) MUST be written in English
  per the Language Rules in `AGENTS.md`. AI agents that draft PRs (e.g.,
  during PR preparation steps) must produce English output regardless of the
  user's preferred chat language.
- **PR title prefix** determines CI behavior:
  - `chore:` — skips code checks (lint, typecheck, test, E2E); CI runs OpenSpec
    validation and AI review only. Suitable for proposal-only PRs.
  - `feat:`, `fix:`, `refactor:`, `docs:`, `chore:`, `test:`, `style:`, `perf:` —
    runs all checks. Suitable for implementation PRs.
- **PR shape** (proposal-only vs combined with implementation) is decided at
  PR creation time:
  - Large or contentious changes → `chore:` proposal-only PR for early review,
    then implementation PR(s) after the proposal PR merges
  - Small or self-contained changes → combined PR containing proposal artifacts
    and implementation together
- **On the proposal side of the PR Lifecycle**, CI runs only OpenSpec
  validation and AI review when the PR title starts with `chore:` — lint,
  typecheck, and tests are skipped because no code has changed.

### Pre-Push Verification (before pushing a branch)

1. **Local CI checks** — use the `webcompy-local-ci` skill (lint, typecheck, unit tests); for browser-runtime changes also run `scripts/run-browser-tests.sh` (probes are hard gate); when changing public APIs, core concepts, or `docs_app/`, update `docs_app/llms_preamble.md` as needed and run `python3 scripts/check_llms_docs.py`
2. **Code review** — use the `webcompy-review` skill (or the `webcompy-reviewer` agent for sandboxed invocation)

### PR Lifecycle

1. Open PR using `.github/PULL_REQUEST_TEMPLATE.md`
2. CI runs validation + code checks (`chore:` PRs skip code checks)
3. AI review posts results as a PR comment
4. Address review feedback
5. Merge when all checks pass

### Merge Conditions

- All CI checks pass
- AI review approves (or issues are addressed)
- No completed-but-unarchived OpenSpec changes exist (enforced by CI)

---

## Releases

### Versioning

All four published distributions (`webcompy`, `webcompy-server`, `webcompy-cli`,
`webcompy-testing`) share one lockstep PEP 440 version across five declarations
(the `[project].version` field in each `packages/*/pyproject.toml` and
`packages/webcompy/src/webcompy/_version.py`) plus every inter-package
`==<version>` dependency and optional-dependency pin. Supported release versions
are strict `X.Y.Z` finals and `X.Y.ZaN` / `X.Y.ZbN` / `X.Y.ZrcN` pre-releases;
while the major version is `0`, breaking changes increment the minor version.

`scripts/bump_version.py` maintains all version fields and internal lockstep
pins in one operation:

```bash
python3 scripts/bump_version.py 0.0.14                         # explicit set (final or pre-release, e.g. 0.0.14rc1)
python3 scripts/bump_version.py --next patch                   # increment major|minor|patch|a|b|rc
python3 scripts/bump_version.py --check --base-ref origin/main # validate versions, pins, and increase
python3 scripts/bump_version.py --list-changes                 # categorized changes since latest v* tag
```

Always run `uv lock` after bumping and include any updated `uv.lock` in the
release PR (`uv lock --check` is enforced by CI).

### Changelog policy

`CHANGELOG.md` follows Keep a Changelog with one dated section
(`## [X.Y.Z] - YYYY-MM-DD`, newest first) per released version. Sections are
compiled at release time (with `bump_version.py --list-changes` as a drafting
aid) and added in the release PR itself rather than per feature PR. Combined
with tag absence on `origin`, a valid dated section is the Release Intent Gate
that authorizes publication.

### Making a release

1. Branch `chore/release-<version>` from `main` (for example,
   `chore/release-0.0.14` or `chore/release-0.0.14rc1`).
2. Run `python3 scripts/bump_version.py <version>` (then `uv lock`) and add the
   dated `## [<version>] - YYYY-MM-DD` section to `CHANGELOG.md`.
3. Open a pull request into `main`. CI runs `release-guards`, verifying branch
   naming, lockstep versions and internal pins, `uv lock --check`, tag
   uniqueness, strict `CHANGELOG.md` formatting, and a full four-package
   `uv build` + clean-venv smoke test (`scripts/verify_built_distributions.py`)
   before merge.
4. Merging into `main` triggers `.github/workflows/release.yml` automatically
   through four least-privilege jobs:
   - `prepare-and-build` (`contents: read`): verifies the Release Intent Gate,
     builds all four wheels and sdists, runs `verify_built_distributions.py`,
     and uploads the distribution artifact.
   - `publish-pypi` (`environment: release`, `id-token: write`): publishes in
     dependency order (`webcompy` → `webcompy-server` → `webcompy-cli`,
     `webcompy-testing`) via OIDC Trusted Publishing with per-file `--check-url`
     idempotence and PEP 740 digital attestations.
   - `finalize-release` (`contents: write`): pushes annotated tag `v<version>`,
     advances the `release` pointer branch **for stable releases only** (which
     notifies Cloudflare Pages to rebuild `webcompy.net`), and prints the
     extracted changelog body, tag name, and artifact name to the workflow Job
     Summary.
5. Author the GitHub Release page manually from tag `v<version>` using the
   Job Summary excerpt (and optional wheel/sdist artifact download).

A `workflow_dispatch` run of `.github/workflows/release.yml` supports two modes:
- `testpypi-dry-run`: stamps an ephemeral `<version>.dev<run_number>` inside CI
  (never committed), smoke-tests, and publishes to TestPyPI under the `testpypi`
  environment — repeatable without version collisions, never tagging or touching
  PyPI or `release`.
- `recover-release`: safely re-runs idempotent publication/tagging/pointer
  update on `main` or `support/*.x` after a transient failure.

### First release transition (runbook)

One-time external maintainer setup after merging the release-process change
(no Cloudflare config files or tokens are stored in this repository):

1. Create two GitHub deployment environments: `release` (production PyPI) and
   `testpypi` (TestPyPI dry runs).
2. On PyPI, create draft projects for `webcompy-server`, `webcompy-cli`, and
   `webcompy-testing`, and register OIDC Trusted Publishers for all four
   distributions (`kniwase/WebComPy`, workflow `release.yml`, environment
   `release`). Mirror the four Trusted Publishers on TestPyPI with environment
   `testpypi`.
3. Create the initial `release` branch from `main`
   (`git push origin main:refs/heads/release`) and add a GitHub Ruleset for
   `release` with **Restrict deletions** enabled (CI's `release-guards` already
   rejects any PR targeting `release`; note that enabling push or force-push
   restrictions on `release` blocks `release.yml`'s built-in `GITHUB_TOKEN`
   unless a dedicated GitHub App bypass actor is configured).
4. On Cloudflare Pages (keeping existing Cloudflare-side build scripts):
   - Create a second project bound to `main` with domain `dev.webcompy.net`,
     **Preview deployments enabled** (preserving PR preview detection), and
     build environment variable `WEBCOMPY_DOCS_VARIANT=dev` for both Production
     and Preview.
   - Switch the existing `webcompy.net` project's Production branch from `main`
     to `release` and disable its Preview deployments (no env var).
   - Verify the development banner and `<meta name="robots" content="noindex, nofollow">`
     appear on `dev.webcompy.net` and are absent on `webcompy.net`.
5. Run `workflow_dispatch` on `.github/workflows/release.yml` with
   `mode=testpypi-dry-run` to confirm build, smoke test, and TestPyPI OIDC
   upload end-to-end.
6. Optionally verify real PyPI + PyScript resolution with a pre-release PR
   (`chore/release-0.0.14rc1` → `main`, which does not advance `release` or
   `webcompy.net`), then cut the first automated release **`v0.0.14`** via
   `chore/release-0.0.14` → `main` and create the `v0.0.14` GitHub Release page
   manually from the pushed tag.

---

## Bug Reports, Feature Requests & Questions

GitHub Issues is disabled on this repository. Please submit bug reports,
feature ideas, and questions through
[GitHub Discussions](https://github.com/kniwase/WebComPy/discussions)
(see [Discussion Templates](.github/DISCUSSION_TEMPLATE/)):

- **Bug report** ([`Bug Reports`](https://github.com/kniwase/WebComPy/discussions/new?category=bug-reports)):
  Specify the environment (browser/server), versions, and reproduction steps.
- **Feature request / Idea** ([`Ideas`](https://github.com/kniwase/WebComPy/discussions/new?category=ideas)):
  Describe the problem and proposed solution. Major features are expected to go
  through the OpenSpec workflow.
- **Question** ([`Q&A`](https://github.com/kniwase/WebComPy/discussions/new?category=q-a)):
  Ask usage, setup, or architecture questions.

---

## Getting Help

- [Discussions](https://github.com/kniwase/WebComPy/discussions) — Bug reports, feature ideas, Q&A, announcements, and showcase
- [WebComPy Docs](https://webcompy.net/) — Framework documentation and demos
