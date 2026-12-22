# Proposal: Wave 4 (Batch 4C): Refresh i18n, Forms, Theme System, and Design Tokens Specs

- **Change ID**: `docs-wave4-i18n-forms-theming`
- **Wave / PR**: `wave-4` (PR 4-3)
- **Affected Behavior Boundaries**: `api`, `end-user`

## Why

Application-level state utilities (`i18n`, `forms`, `theme-system`, `design-tokens`) need clear `api` vs `end-user` boundary separation, error/fallback edge-case closure, and 1-to-1 `-testing` specs.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `i18n` | 101 / 7 / 13 | 0 | 0 | 0 | 0 | Refresh (`REQ-I18N-*`, `api`/`end-user`) + `i18n-testing` |
| `forms` | 77 / 4 / 11 | 0 | 0 | 0 | 0 | Refresh (`REQ-FORMS-*`, `api`/`end-user`) + `forms-testing` |
| `theme-system` | 143 / 8 / 19 | 0 | 0 | 0 | 0 | Refresh (`REQ-THEME-*`, `api`/`end-user`) + `theme-system-testing` |
| `design-tokens` | 79 / 5 / 8 | 0 | 0 | 0 | 0 | Refresh (`REQ-TOKENS-*`, `api`/`contract`) + `design-tokens-testing` |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
