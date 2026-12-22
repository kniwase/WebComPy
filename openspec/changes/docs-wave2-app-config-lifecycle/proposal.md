# Proposal: Wave 2 (Batch 2A): Refresh App, Config, Lifecycle, and Error Handling Specs

- **Change ID**: `docs-wave2-app-config-lifecycle`
- **Wave / PR**: `wave-2` (PR 2-1)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

Core application configuration, lifecycle, and error-handling specs overlap with retired `config-separation` rules, contain private symbols and long prose blocks, and lack `[REQ-*]` IDs, Boundary declarations, and 1-to-1 `-testing` specs.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `app` | 126 / 9 / 17 | 0 | 0 | 0 | 0 | Refresh (`REQ-APP-*`, `api`/`contract`) + `app-testing` |
| `app-config` | 460 / 30 / 74 | 0 | 0 | 0 | 0 | Refresh (`REQ-CONFIG-*`, `api`) + `app-config-testing` (absorb browser config rules from `config-separation`) |
| `project-config` | 43 / 3 / 6 | 0 | 0 | 0 | 0 | Refresh (`REQ-PROJCFG-*`, `api`) + `project-config-testing` (absorb build/server config rules) |
| `app-lifecycle` | 264 / 11 / 43 | 0 | 0 | 0 | 0 | Refresh (`REQ-LIFECYCLE-*`, `api`/`contract`) + `app-lifecycle-testing` |
| `error-handling` | 111 / 8 / 16 | 0 | 0 | 0 | 0 | Refresh (`REQ-ERR-*`, `api`/`end-user`) + `error-handling-testing` |

## Known Issues Addressed

Documents current `WebComPyApp` lifecycle and error handling without altering behavior; multi-app module-level fallback isolation remains tracked as a Known Issue for a future feature change.

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
