# Proposal: Wave 4 (Batch 4C): Refresh i18n, Forms, Theme System, and Design Tokens Specs

- **Change ID**: `docs-wave4-i18n-forms-theming`
- **Wave / PR**: `wave-4` (PR 4-3)
- **Affected Behavior Boundaries**: `api`, `end-user`, `contract`

## Why

Application-level state utilities (`i18n`, `forms`, `theme-system`, `design-tokens`) need clear `api`, `end-user`, and `contract` (SSR/cookie/pre-paint/token parity) boundary separation, error/fallback edge-case closure, legacy PyScript cleanup, and 1-to-1 `-testing` specs.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `i18n` | 101 / 7 / 13 | 1 | 0 | 0 | 0 | Refresh (`REQ-I18N-*`, `api`/`end-user`/`contract`) + `i18n-testing` |
| `forms` | 77 / 4 / 11 | 3 | 0 | 0 | 0 | Refresh (`REQ-FORMS-*`, `api`/`end-user`) + `forms-testing` |
| `theme-system` | 143 / 8 / 19 | 3 | 3 | 0 | 5 | Refresh (`REQ-THEME-*`, `api`/`end-user`/`contract`) + `theme-system-testing` |
| `design-tokens` | 79 / 5 / 8 | 4 | 1 | 0 | 0 | Refresh (`REQ-TOKENS-*`, `api`/`contract`) + `design-tokens-testing` |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only i18n i18n-testing forms forms-testing theme-system theme-system-testing design-tokens design-tokens-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized and verify via `python3 scripts/check-doc-spec-refs.py`.
