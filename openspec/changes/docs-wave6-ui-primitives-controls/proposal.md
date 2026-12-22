# Proposal: Wave 6 (Batch 6A): Refresh UI Primitives, Composables, Controls, Overlay, and Reactive Dropdown Specs

- **Change ID**: `docs-wave6-ui-primitives-controls`
- **Wave / PR**: `wave-6` (PR 6-1)
- **Affected Behavior Boundaries**: `end-user`, `api`

## Why

UI component specs currently have a high missing-edge-case rate and blend `end-user` accessibility/keyboard interaction with `api` props contracts. Splitting Boundaries cleanly and adding 1-to-1 `-testing` specs eliminates ambiguity.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `ui-primitives` | 86 / 7 / 10 | 0 | 0 | 0 | 0 | Refresh (`REQ-UIPRIM-*`, `end-user`/`api`) + `ui-primitives-testing` |
| `ui-composables` | 49 / 4 / 5 | 0 | 0 | 0 | 0 | Refresh (`REQ-UICOMP-*`, `api`) + `ui-composables-testing` |
| `ui-disclosure` | 99 / 9 / 11 | 0 | 0 | 0 | 0 | Refresh (`REQ-UIDISC-*`, `end-user`/`api`) + `ui-disclosure-testing` |
| `ui-form-controls` | 127 / 8 / 17 | 0 | 0 | 0 | 0 | Refresh (`REQ-UIFORM-*`, `end-user`/`api`) + `ui-form-controls-testing` |
| `ui-file-controls` | 39 / 3 / 5 | 0 | 0 | 0 | 0 | Refresh (`REQ-UIFILE-*`, `end-user`/`api`) + `ui-file-controls-testing` |
| `ui-overlay` | 155 / 11 / 19 | 0 | 0 | 0 | 0 | Refresh (`REQ-UIOVERLAY-*`, `end-user`/`api`) + `ui-overlay-testing` |
| `reactive-dropdown` | 64 / 5 / 6 | 0 | 0 | 0 | 0 | Refresh (`REQ-RDROP-*`, `end-user`/`api`) + `reactive-dropdown-testing` |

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
