# Proposal: Wave 3 (Batch 3A): Refresh Elements, Virtual DOM, and List Reconciliation & Consolidate Fragmented DOM Specs

- **Change ID**: `docs-wave3-elements-vdom-lists`
- **Wave / PR**: `wave-3` (PR 3-1)
- **Affected Behavior Boundaries**: `api`, `contract`, `end-user`

## Why

The DOM/elements subsystem holds the highest concentration of private symbol leaks (e.g., `_render`, `_refresh`, `_hydrate_node`) and three small single-change specs (`element-preserve-children`, `nested-dynamic-element`, `dict-repeat-overload`) that belong inside `elements` and `list-reconciliation`.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `elements` | 989 / 42 / 153 | 0 | 0 | 0 | 0 | Refresh (`REQ-ELEM-*`, `api`/`contract`) + `elements-testing` (strip private `_render`/`_refresh` call chains) |
| `virtual-dom` | 287 / 13 / 41 | 0 | 0 | 0 | 0 | Refresh (`REQ-VDOM-*`, `contract`) + `virtual-dom-testing` |
| `element-preserve-children` | 83 / 4 / 10 | 0 | 0 | 0 | 0 | Merge into `elements` & Retire |
| `nested-dynamic-element` | 53 / 4 / 6 | 0 | 0 | 0 | 0 | Merge into `elements` & Retire |
| `list-reconciliation` | 75 / 5 / 10 | 0 | 0 | 0 | 0 | Refresh (`REQ-LIST-*`, `api`/`contract`, `tier-3`) + `list-reconciliation-testing` |
| `dict-repeat-overload` | 117 / 6 / 15 | 0 | 0 | 0 | 0 | Merge into `list-reconciliation` & Retire |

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
