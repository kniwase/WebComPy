# Proposal: Wave 2 (Batch 2C): Refresh Port Abstraction, Provisioning, Resource Port, and Browser API Specs

- **Change ID**: `docs-wave2-ports-browser-api`
- **Wave / PR**: `wave-2` (PR 2-3)
- **Affected Behavior Boundaries**: `contract`, `api`

## Why

Port specs define the core Boundary C (`contract`) seam between WebComPy core, browser adapters, and `webcompy-testing` fakes, but currently carry 106 private symbol/path leaks, 25 `>500`-character requirements, 9 vague words, and 25 obsolete PyScript references.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `port-abstraction` | 578 / 35 / 96 | 15 | 24 | 4 | 17 | Refresh (`REQ-PORT-*`, `contract`) + `port-abstraction-testing` |
| `port-provisioning` | 236 / 19 / 34 | 4 | 47 | 1 | 4 | Refresh (`REQ-PORTPROV-*`, `contract`) + `port-provisioning-testing` |
| `resource-port` | 246 / 9 / 37 | 6 | 12 | 1 | 0 | Refresh (`REQ-RESPORT-*`, `contract`/`api`) + `resource-port-testing` |
| `browser-api` | 191 / 12 / 33 | 0 | 23 | 3 | 4 | Refresh (`REQ-BAPI-*`, `api`/`contract`) + `browser-api-testing` (sync 3-value `ENVIRONMENT` & Direct Pyodide) |

## Known Issues Addressed

`BrowserHistoryPort` reliance on `__del__` for `popstate` proxy cleanup (`packages/webcompy/src/webcompy/ports/_browser/_history.py:124-127`, instead of explicit `dispose()`) is tracked as a Known Issue; this change documents verified current behavior without modifying code.

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only port-abstraction port-abstraction-testing port-provisioning port-provisioning-testing resource-port resource-port-testing browser-api browser-api-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all updated capabilities and verify via `python3 scripts/check-doc-spec-refs.py`.
