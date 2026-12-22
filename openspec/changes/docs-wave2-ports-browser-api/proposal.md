# Proposal: Wave 2 (Batch 2C): Refresh Port Abstraction, Provisioning, Resource Port, and Browser API Specs

- **Change ID**: `docs-wave2-ports-browser-api`
- **Wave / PR**: `wave-2` (PR 2-3)
- **Affected Behavior Boundaries**: `contract`, `api`

## Why

Port specs define the core Boundary C (`contract`) seam between WebComPy core, browser adapters, and `webcompy-testing` fakes, but currently leak private helper names, source file paths, and obsolete PyScript references.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `port-abstraction` | 578 / 35 / 96 | 0 | 0 | 0 | 0 | Refresh (`REQ-PORT-*`, `contract`) + `port-abstraction-testing` |
| `port-provisioning` | 236 / 19 / 34 | 0 | 0 | 0 | 0 | Refresh (`REQ-PORTPROV-*`, `contract`) + `port-provisioning-testing` |
| `resource-port` | 246 / 9 / 37 | 0 | 0 | 0 | 0 | Refresh (`REQ-RESPORT-*`, `contract`) + `resource-port-testing` |
| `browser-api` | 191 / 12 / 33 | 0 | 0 | 0 | 0 | Refresh (`REQ-BAPI-*`, `api`/`contract`) + `browser-api-testing` (sync 3-value `ENVIRONMENT` & Direct Pyodide) |

## Known Issues Addressed

`BrowserHistoryPort` reliance on `__del__` for `popstate` proxy cleanup (instead of explicit `dispose()`) is tracked as a Known Issue; this change documents verified current behavior without modifying code.

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
