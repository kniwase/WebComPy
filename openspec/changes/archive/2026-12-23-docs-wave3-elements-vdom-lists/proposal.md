# Proposal: Wave 3 (Batch 3A): Refresh Elements, Virtual DOM, and List Reconciliation & Consolidate Fragmented DOM Specs

- **Change ID**: `docs-wave3-elements-vdom-lists`
- **Wave / PR**: `wave-3` (PR 3-1)
- **Affected Behavior Boundaries**: `api`, `contract`, `end-user`

## Why

The DOM/elements subsystem holds the highest concentration of private symbol leaks (355 leaks across `_render`, `_refresh`, `_hydrate_node`, `_node_idx`, etc.) and three small single-change specs (`element-preserve-children`, `nested-dynamic-element`, `dict-repeat-overload`) that belong inside `elements` and `list-reconciliation`.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `elements` | 989 / 42 / 153 | 28 | 293 | 3 | 5 | Refresh (`REQ-ELEM-*`, `api`/`contract`/`end-user`) + `elements-testing` (strip 293 private `_render`/`_refresh` call chains; absorb `element-preserve-children` & `nested-dynamic-element`) |
| `virtual-dom` | 287 / 13 / 41 | 4 | 19 | 0 | 0 | Refresh (`REQ-VDOM-*`, `contract`) + `virtual-dom-testing` |
| `element-preserve-children` | 83 / 4 / 10 | 1 | 26 | 0 | 0 | Merge into `elements` & Retire |
| `nested-dynamic-element` | 53 / 4 / 6 | 0 | 3 | 0 | 0 | Merge into `elements` & Retire |
| `list-reconciliation` | 75 / 5 / 10 | 1 | 0 | 0 | 0 | Refresh (`REQ-LIST-*`, `api`/`contract`/`end-user`, `tier-3`) + `list-reconciliation-testing` (absorb `dict-repeat-overload`) |
| `dict-repeat-overload` | 117 / 6 / 15 | 1 | 14 | 0 | 0 | Merge into `list-reconciliation` & Retire |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only elements elements-testing virtual-dom virtual-dom-testing list-reconciliation list-reconciliation-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Run `python3 scripts/check-doc-spec-refs.py` after retiring `element-preserve-children`, `nested-dynamic-element`, and `dict-repeat-overload`.
