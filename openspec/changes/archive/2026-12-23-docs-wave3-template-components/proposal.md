# Proposal: Wave 3 (Batch 3B): Refresh Template Engine, Components, Composables, and Custom Elements

- **Change ID**: `docs-wave3-template-components`
- **Wave / PR**: `wave-3` (PR 3-2)
- **Affected Behavior Boundaries**: `api`, `contract`, `end-user`

## Why

`template-engine` (1,305 lines, 22 `>500`-char requirements) and `components` are foundational before the upcoming DOM Template DSL redesign, but currently mix internal AST/rendering implementation details (64 leaks across the four specs) with public contracts and lack 1-to-1 `-testing` specs.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `template-engine` | 1305 / 59 / 231 | 22 | 31 | 0 | 0 | Refresh (`REQ-TMPL-*`, `api`/`contract`, `tier-3`) + `template-engine-testing` (compress 22 >500-char reqs with decision tables) |
| `components` | 631 / 33 / 80 | 9 | 19 | 0 | 0 | Refresh (`REQ-COMP-*`, `api`/`contract`) + `components-testing` |
| `composables` | 597 / 25 / 84 | 11 | 10 | 1 | 3 | Refresh (`REQ-COMPOSABLE-*`, `api`) + `composables-testing` |
| `custom-element-components` | 198 / 8 / 31 | 4 | 4 | 0 | 1 | Refresh (`REQ-CE-*`, `api`/`end-user`/`contract`) + `custom-element-components-testing` |

## Known Issues Addressed

Component ID hashing via `hashlib.md5(component_name)` in `packages/webcompy/src/webcompy/components/_libs.py:480` remains a tracked Known Issue; this change documents verified current behavior only.

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only template-engine template-engine-testing components components-testing composables composables-testing custom-element-components custom-element-components-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized and verify via `python3 scripts/check-doc-spec-refs.py`.
