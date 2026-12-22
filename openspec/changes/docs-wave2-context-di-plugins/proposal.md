# Proposal: Wave 2 (Batch 2B): Consolidate RenderContext & DI Specs and Refresh Plugin System

- **Change ID**: `docs-wave2-context-di-plugins`
- **Wave / PR**: `wave-2` (PR 2-2)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

`render-context` / `render-context-abc` and `di-injection` / `di-scope` split tightly coupled contracts across duplicate specs with heavy private-symbol leaks. Consolidating them and refreshing `plugin-system` / `plugin-script` establishes clean Boundary B/C contracts.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `render-context` | 191 / 10 / 26 | 0 | 0 | 0 | 0 | Refresh (`REQ-CTX-*`, `contract`/`api`) + `render-context-testing` (absorb `render-context-abc`) |
| `render-context-abc` | 87 / 5 / 9 | 0 | 0 | 0 | 0 | Merge into `render-context` & Retire |
| `di-injection` | 111 / 8 / 18 | 0 | 0 | 0 | 0 | Refresh (`REQ-DI-*`, `api`/`contract`) + `di-injection-testing` (absorb `di-scope`) |
| `di-scope` | 124 / 8 / 18 | 0 | 0 | 0 | 0 | Merge into `di-injection` & Retire |
| `plugin-system` | 146 / 8 / 20 | 0 | 0 | 0 | 0 | Refresh (`REQ-PLUGIN-*`, `api`/`contract`) + `plugin-system-testing` |
| `plugin-script` | 101 / 5 / 15 | 0 | 0 | 0 | 0 | Refresh (`REQ-PLGSCR-*`, `contract`) + `plugin-script-testing` |

## Known Issues Addressed

Module-level fallbacks (`_app_di_scope`, `_app_instance`) in `app/_render_context.py` are documented as current behavior only; removing them remains a future feature change.

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
