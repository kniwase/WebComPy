# Proposal: Remediate Review Gate Blind Spots, Traceability Gaps, and Hygiene Findings

- **Change ID**: `chore-review-gate-remediation`
- **Affected Behavior Boundaries**: `contract`

## Why

An external review of the OpenSpec and test-suite refresh found five Must Fix items and four Should Improve items: an `INV-TESTPATH-012` layout contradiction with the Hypothesis suites placed in `tests/acceptance/`, 916 uncovered `TEST-*` IDs with mis-tagged `runtime/tests/loading.test.ts` and untagged `TEST-TSRT-001/002/009`, an overly permissive `--guard` that also fails pre-archive OpenSpec PRs, CI `detect-scope` missing root `package*.json` runtime triggers and conditional `--trace`, committed root `src/` symlinks, AST private-attribute bypasses, missing `INV-*` traceability, pyright scope regressions, and nightly mutation scores below target without enforced floors.

## What Changes

- Update `test-execution-paths-invariants` (`INV-TESTPATH-011`, `INV-TESTPATH-012`, `INV-TESTPATH-013`) to match the accepted acceptance-layer Hypothesis placement, registered-domain runtime tags, unconditional `--trace` with a non-increasing uncovered-ID baseline, capability-matched `--guard` (including active change deltas), and root package manifest runtime triggers.
- Extend `scripts/check_protected_tests.py` with module-marker coverage counting, `INV-*` scanning and traceability, uncovered-ID ratchet (`tests/.trace-baseline.json`), capability-correlated `--guard`, assignment-variable private-attribute blocking, acceptance-only `unittest.mock`/`getattr`/`setattr`/`sleep(` bans.
- Re-tag `runtime/tests/loading.test.ts` to matching `TEST-LOADING-*` IDs, add public-API acceptance coverage for `TEST-TSRT-001/002`, and tag the existing plain-PyScript E2E test with `TEST-TSRT-009`.
- Fix `.github/workflows/ci.yml` runtime scope triggers and make `--trace` unconditional; add mutation score summaries and Wave 12 floor enforcement to `.github/workflows/mutation-nightly.yml` via `scripts/check_mutation_floors.py`.
- Remove committed root `src/` symlinks, protect ephemeral `src/` symlinks via a temporary `src/.gitignore` created by `scripts/run-mutmut.sh` (avoiding root `.gitignore` `/src/` because Hatchling applies it to workspace `packages/*/src/` directories), add `scripts/run-mutmut.sh`, drop deprecated `paths_to_mutate`, include `tests/conformance` and `tests/conftest.py` in pyright, refresh pytest marker descriptions, and replace stale PyScript wording in agent prompts and test docstrings/comments where safe.

## Known Issues Addressed

- Follow-up candidates from the Wave 14 review are recorded in `.tmp/discovered-bugs.md` (not part of Git).

## Non-goals

- No changes under `packages/`, `runtime/src/`, or `docs_app/`.
- No entity/documentation table expansion or `-invariants` metadata audit check (deferred follow-up).
- No live `git push` or PR creation.

## Verification Strategy

- `npx --no-install openspec validate chore-review-gate-remediation --type change --strict` and virtual-merge `audit_specs.py --strict --check-legacy` at 0 issues.
- `python3 scripts/check_protected_tests.py`, `--trace`, `--guard` patterns, `uv run python -m pytest tests/`, `uv run pyright`, `uv run ruff check .`, `npm -w runtime run lint/typecheck/test`, and `git diff --stat -- packages/ runtime/src/ docs_app/`.
