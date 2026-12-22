# Proposal: Wave 2 (Batch 2A): Refresh App, Config, Lifecycle, and Error Handling Specs and Retire config-separation

- **Change ID**: `docs-wave2-app-config-lifecycle`
- **Wave / PR**: `wave-2` (PR 2-1)
- **Affected Behavior Boundaries**: `api`, `contract`, `end-user`

## Why

Core application configuration, lifecycle, and error-handling specs overlap with `config-separation` rules (`WorkerBuildConfig`, `allow_secret_like_files`, `WebComPyServerConfig.plugins`), contain private symbols and long prose blocks, and lack `[REQ-*]` IDs, Boundary declarations, and 1-to-1 `-testing` specs. Consolidating `config-separation` into `app-config` / `project-config` / `app` here avoids leaving those contracts unprotected.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `app` | 126 / 9 / 17 | 3 | 15 | 1 | 9 | Refresh (`REQ-APP-*`, `api`/`contract`) + `app-testing` |
| `app-config` | 460 / 30 / 74 | 5 | 21 | 1 | 7 | Refresh (`REQ-CONFIG-*`, `api`/`contract`) + `app-config-testing` (absorb `WorkerBuildConfig`, `allow_secret_like_files`, `WebComPyServerConfig.plugins` & browser/server config separation from `config-separation`) |
| `project-config` | 43 / 3 / 6 | 0 | 2 | 0 | 0 | Refresh (`REQ-PROJCFG-*`, `api`) + `project-config-testing` (absorb `webcompy_config.py` build/server config discovery rules) |
| `app-lifecycle` | 264 / 11 / 43 | 6 | 46 | 0 | 7 | Refresh (`REQ-LIFECYCLE-*`, `api`/`contract`) + `app-lifecycle-testing` (verify dynamic `is_live_client()` hydration gating) |
| `error-handling` | 111 / 8 / 16 | 2 | 1 | 0 | 0 | Refresh (`REQ-ERR-*`, `api`/`end-user`) + `error-handling-testing` |
| `config-separation` | 196 / 9 / 31 | 2 | 2 | 1 | 3 | Absorb observable contracts into `app-config`, `project-config`, and `app` (with invariant pointers to `package-topology-invariants` / `architecture-invariants`) & Retire |

## Known Issues Addressed

Documents current `WebComPyApp` lifecycle and error handling without altering behavior; multi-app module-level fallback isolation remains tracked as a Known Issue for a future feature change.

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only app app-testing app-config app-config-testing project-config project-config-testing app-lifecycle app-lifecycle-testing error-handling error-handling-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Run `python3 scripts/check-doc-spec-refs.py` after retiring `config-separation` and updating universal docs/skills/indexes.
