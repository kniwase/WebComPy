# Proposal: Protect Trace Baseline and Mutation Floor Files from Unapproved Weakening

- **Change ID**: `chore-protect-gate-baselines`
- **Affected Behavior Boundaries**: `contract`

## Why

The Cycle 2 review approved the branch but noted one Should Improve governance gap: `scripts/check_protected_tests.py --guard` only inspects `tests/acceptance/`, `tests/invariants/`, and `runtime/tests/`. A pull request could regenerate `tests/.trace-baseline.json` to add newly uncovered IDs or lower recorded floors in `scripts/mutation_floors.json` without touching a protected test or spec, bypassing the guard.

## What Changes

- Update `test-execution-paths-invariants` (`INV-TESTPATH-013`) so the guard compares `tests/.trace-baseline.json` and `scripts/mutation_floors.json` with the PR base revision and requires the `approved-protected-test-edit` label when uncovered IDs are added or recorded floors are lowered or removed.
- Extend `scripts/check_protected_tests.py --guard` to detect those guarded configuration changes, allow tightening or raising without a label, and keep capability co-modification from waiving weakening checks.
- Include both files in `.github/workflows/ci.yml` `detect-scope` `has-protected-test-changes` so the guard step runs for config-only pull requests.
- Add unit tests for baseline additions/tightening, floor lowering/removal/raising, label approval, capability co-editing, and missing `BASE_SHA`.

## Known Issues Addressed

- None.

## Non-goals

- No changes under `packages/`, `runtime/src/`, or `docs_app/`.
- No change to the file-level capability-family intersection granularity of the existing guard.
- No PR creation or remote side effects during implementation.

## Verification Strategy

- `npx --no-install openspec validate chore-protect-gate-baselines --type change --strict` and virtual-merge `audit_specs.py --strict --check-legacy` at 0 issues.
- `python3 scripts/check_protected_tests.py`, `--trace`, `--guard` patterns with `BASE_SHA`, `uv run python -m pytest tests/`, `uv run pyright`, `uv run ruff check .`, YAML validation, and an empty diff under `packages/`, `runtime/src/`, and `docs_app/`.
