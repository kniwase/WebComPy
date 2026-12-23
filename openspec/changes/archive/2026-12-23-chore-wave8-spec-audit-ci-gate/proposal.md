# Proposal: Wave 8: Enable Full 9-Check OpenSpec Audit CI Gate

- **Change ID**: `chore-wave8-spec-audit-ci-gate`
- **Wave / PR**: `wave-8` (PR 8-1)
- **Affected Behavior Boundaries**: `contract (CI governance)`

## Why

After Waves 1-7 refresh all post-Wave-7 specs, CI still enforces only Check 1 (Delta headers). Enabling all 9 checks of `scripts/audit_specs.py --strict --check-legacy` and `openspec validate --specs --strict` / `--all --strict` prevents regression into private leaks, vague wording, >500-char prose, unregistered domain prefixes, or missing `-testing` specs.

## What Changes

_No existing behavior specs directly refactored in this change (see tasks below)._

## Known Issues Addressed

None directly addressed.

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Run `python3 scripts/audit_specs.py --strict --check-legacy` across all post-Wave-7 specs (Target: `0` issues across Checks 1–9).
- Run `npx --no-install openspec validate --specs --strict` and `npx --no-install openspec validate --changes --strict` (and verify `--all --strict` against any unarchived Wave 9–13 changes).
- Run `python3 scripts/check-doc-spec-refs.py`, `python3 scripts/check_llms_docs.py`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, and `git diff --stat -- packages/ runtime/src/`.
