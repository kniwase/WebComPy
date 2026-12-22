# Proposal: Wave 8: Enable Full 9-Check OpenSpec Audit CI Gate

- **Change ID**: `chore-wave8-spec-audit-ci-gate`
- **Wave / PR**: `wave-8` (PR 8-1)
- **Affected Behavior Boundaries**: `contract (CI governance)`

## Why

After Waves 1-7 refresh all 122 specs, CI still enforces only Check 1 (Delta headers). Enabling all 9 checks of `scripts/audit_specs.py --strict --check-legacy` and `openspec validate --all --strict` prevents regression into private leaks, vague wording, >500-char prose, or missing `-testing` specs.

## What Changes

_No existing behavior specs directly refactored in this change (see tasks below)._

## Known Issues Addressed

None directly addressed.

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
