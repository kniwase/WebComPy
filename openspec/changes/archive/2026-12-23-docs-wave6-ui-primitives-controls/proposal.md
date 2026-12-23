# Proposal: Wave 6 (Batch 6A): Refresh UI Primitives, Composables, Controls, Overlay, and Reactive Dropdown Specs

- **Change ID**: `docs-wave6-ui-primitives-controls`
- **Wave / PR**: `wave-6` (PR 6-1)
- **Affected Behavior Boundaries**: `end-user`, `api`

## Why

UI component specs currently carry 20 `>500`-char requirements, blend `end-user` accessibility/keyboard interaction with `api` props contracts, leave placeholder `Purpose: TBD` sections in `ui-primitives` and `ui-composables`, and contain an active contradiction in `ui-composables` (falsely claiming `<html data-theme>` mutation contrary to `theme-system/spec.md` and `ThemeManager`). Splitting Boundaries cleanly and adding 1-to-1 `-testing` specs eliminates ambiguity.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `ui-primitives` | 86 / 7 / 10 | 3 | 0 | 0 | 0 | Refresh (`REQ-UIPRIM-*`, `end-user`/`api`) + `ui-primitives-testing` + fix placeholder `## Purpose` in main spec |
| `ui-composables` | 49 / 4 / 5 | 0 | 0 | 0 | 0 | Refresh (`REQ-UICOMP-*`, `api`) + `ui-composables-testing` + fix `## Purpose` & align with `theme-system` (`ThemeManager` CSS/cookie behavior, removing `<html data-theme>`) |
| `ui-disclosure` | 99 / 9 / 11 | 2 | 0 | 0 | 0 | Refresh (`REQ-UIDISC-*`, `end-user`/`api`) + `ui-disclosure-testing` |
| `ui-form-controls` | 127 / 8 / 17 | 5 | 0 | 0 | 0 | Refresh (`REQ-UIFORM-*`, `end-user`/`api`) + `ui-form-controls-testing` |
| `ui-file-controls` | 39 / 3 / 5 | 3 | 0 | 0 | 0 | Refresh (`REQ-UIFILE-*`, `end-user`/`api`) + `ui-file-controls-testing` |
| `ui-overlay` | 155 / 11 / 19 | 7 | 0 | 1 | 0 | Refresh (`REQ-UIOVERLAY-*`, `end-user`/`api`) + `ui-overlay-testing` (move misplaced `Dropdown` slots sentence out of `Toast` req) |
| `reactive-dropdown` | 64 / 5 / 6 | 0 | 0 | 0 | 0 | Refresh (`REQ-RDROP-*`, `end-user`/`api`) + `reactive-dropdown-testing` (clarify navbar Signal demo pattern vs `ui-overlay` `Dropdown`) |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only ui-primitives ui-primitives-testing ui-composables ui-composables-testing ui-disclosure ui-disclosure-testing ui-form-controls ui-form-controls-testing ui-file-controls ui-file-controls-testing ui-overlay ui-overlay-testing reactive-dropdown reactive-dropdown-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Verify `npx --no-install openspec validate --all --strict` reports zero placeholder `Purpose` warnings on `ui-primitives` and `ui-composables`, and run `python3 scripts/check-doc-spec-refs.py`.
