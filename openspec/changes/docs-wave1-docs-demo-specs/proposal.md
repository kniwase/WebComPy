# Proposal: Wave 1 (Batch 1C): Refresh Docs & Demo Lightweight Specs and Consolidate Tiny Docs Specs

- **Change ID**: `docs-wave1-docs-demo-specs`
- **Wave / PR**: `wave-1` (PR 1-4)
- **Affected Behavior Boundaries**: `end-user`, `api`, `contract`

## Why

Docs site and demo isolation specs hold 32 obsolete PyScript references (18 in `demo-iframe-isolation`, 10 in `docs-e2e`, plus 4 across `docs-site-documents`, `docs-site-home`, `docs-llms-txt`), 28 prose bodies over 500 chars (18 in `docs-site-documents`), 12 vague words, and two tiny 2-requirement specs (`docs-site-home`, `docs-migration-guide`) that fragment maintenance.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `docs-site-documents` | 588 / 44 / 79 | 18 | 12 | 5 | 1 | Keep as lightweight `end-user`/`api` spec (`REQ-DOCSSITE-*`); compress 18 >500-char reqs, strip leaks/vague/legacy terms & absorb `docs-site-home` + `docs-migration-guide` |
| `docs-site-home` | 40 / 2 / 5 | 2 | 0 | 0 | 2 | Merge into `docs-site-documents` & Retire (fix 2 legacy refs) |
| `docs-api-reference` | 44 / 3 / 5 | 1 | 2 | 0 | 0 | Keep as lightweight `api`/`contract` spec (`REQ-DOCSAPI-*`); compress >500-char req, strip 2 path leaks & verify 6-package coverage |
| `docs-llms-txt` | 111 / 7 / 14 | 3 | 0 | 0 | 1 | Keep as lightweight `contract`/`end-user` spec (`REQ-DOCSLLMS-*`); strip legacy ref & sync with `check_llms_docs.py` |
| `docs-migration-guide` | 36 / 2 / 4 | 1 | 0 | 1 | 0 | Merge into `docs-site-documents` & Retire |
| `docs-e2e` | 184 / 12 / 28 | 1 | 0 | 1 | 10 | Keep as lightweight `contract` spec (`REQ-DOCSE2E-*`); refresh 10 legacy PyScript refs, vague term & stale `/sample/*` / `fizzbuzz` refs |
| `demo-iframe-isolation` | 233 / 15 / 32 | 2 | 4 | 5 | 18 | Keep as lightweight `end-user`/`contract` spec (`REQ-DEMOISO-*`); refresh 18 legacy PyScript refs, leaks, vague words & stale Bootstrap `.container` refs |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only docs-site-documents docs-api-reference docs-llms-txt docs-e2e demo-iframe-isolation --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Run `python3 scripts/check-doc-spec-refs.py` and `python3 scripts/check_llms_docs.py` after retiring `docs-site-home` and `docs-migration-guide`.
