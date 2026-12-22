# Proposal: Wave 2 (Batch 2B): Consolidate RenderContext & DI Specs and Refresh Plugin System

- **Change ID**: `docs-wave2-context-di-plugins`
- **Wave / PR**: `wave-2` (PR 2-2)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

`render-context` / `render-context-abc` and `di-injection` / `di-scope` split tightly coupled contracts across duplicate specs with heavy private-symbol leaks (76 leaks across the four specs). Consolidating them, extracting permanent ContextVar/fallback invariants into `render-context-invariants`, and refreshing `plugin-system` / `plugin-script` establishes clean Boundary B/C contracts.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `render-context` | 191 / 10 / 26 | 4 | 33 | 2 | 8 | Refresh (`REQ-CTX-*`, `contract`/`api`) + `render-context-testing` + `render-context-invariants` (`INV-CTX-*`) (absorb `render-context-abc`) |
| `render-context-abc` | 87 / 5 / 9 | 0 | 16 | 0 | 1 | Merge into `render-context` & Retire |
| `di-injection` | 111 / 8 / 18 | 1 | 0 | 0 | 0 | Refresh (`REQ-DI-*`, `api`/`contract`) + `di-injection-testing` (absorb `di-scope`) |
| `di-scope` | 124 / 8 / 18 | 1 | 27 | 0 | 0 | Merge into `di-injection` & Retire |
| `plugin-system` | 146 / 8 / 20 | 0 | 0 | 1 | 0 | Refresh (`REQ-PLUGIN-*`, `api`/`contract`) + `plugin-system-testing` |
| `plugin-script` | 101 / 5 / 15 | 1 | 1 | 0 | 0 | Refresh (`REQ-PLGSCR-*`, `api`/`contract`) + `plugin-script-testing` |

## Known Issues Addressed

Module-level fallbacks (`_app_di_scope` defined in `di/_scope.py:13` and `_app_instance` defined in `components/_component.py:36`, saved and restored across disposal by `app/_render_context.py`) are documented as current behavior only; removing them remains a future feature change.

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only render-context render-context-testing render-context-invariants di-injection di-injection-testing plugin-system plugin-system-testing plugin-script plugin-script-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Run `python3 scripts/check-doc-spec-refs.py` after retiring `render-context-abc` and `di-scope` and updating universal docs/skills/indexes.
