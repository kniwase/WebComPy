# Proposal: Wave 3 (Batch 3B): Refresh Template Engine, Components, Composables, and Custom Elements

- **Change ID**: `docs-wave3-template-components`
- **Wave / PR**: `wave-3` (PR 3-2)
- **Affected Behavior Boundaries**: `api`, `contract`, `end-user`

## Why

`template-engine` (1,300+ lines) and `components` are foundational before the upcoming DOM Template DSL redesign, but currently mix internal AST/rendering implementation details with public contracts and lack 1-to-1 `-testing` specs.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `template-engine` | 1305 / 59 / 231 | 0 | 0 | 0 | 0 | Refresh (`REQ-TMPL-*`, `api`/`contract`, `tier-3`) + `template-engine-testing` (compress >500-char reqs with decision tables) |
| `components` | 631 / 33 / 80 | 0 | 0 | 0 | 0 | Refresh (`REQ-COMP-*`, `api`/`contract`) + `components-testing` |
| `composables` | 597 / 25 / 84 | 0 | 0 | 0 | 0 | Refresh (`REQ-COMPOSABLE-*`, `api`) + `composables-testing` |
| `custom-element-components` | 198 / 8 / 31 | 0 | 0 | 0 | 0 | Refresh (`REQ-CE-*`, `api`/`end-user`) + `custom-element-components-testing` |

## Known Issues Addressed

Component ID hashing via `hashlib.md5(component_name)` in `components/_libs.py:480` remains a tracked Known Issue; this change documents verified current behavior only.

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
