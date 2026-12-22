# Proposal: Wave 1 (Batch 1B): Sync Internal Test Harness Specs to Direct Pyodide & Convert Execution Paths to -invariants

- **Change ID**: `docs-wave1-test-harness-sync`
- **Wave / PR**: `wave-1` (PR 1-2)
- **Affected Behavior Boundaries**: `contract`

## Why

Internal browser test harness specs (`e2e-testing`, `browser-test-harness`, `browser-dualrun`, `browser-probes`) still contain 20 obsolete PyScript / `ENVIRONMENT == "pyscript"` references after the `v0.0.20` Direct Pyodide cutover (plus inconsistent area counts in `browser-probes`), and `test-execution-paths` is a repository structure invariant rather than a runtime behavior spec.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `e2e-testing` | 88 / 7 / 12 | 2 | 0 | 1 | 1 | Keep as lightweight `contract` spec (`REQ-E2ETEST-*`); compress >500-char reqs, strip vague/legacy refs & align with Wave 11 |
| `browser-test-harness` | 103 / 6 / 19 | 1 | 7 | 0 | 4 | Keep as lightweight `contract` spec (`REQ-BHARNESS-*`); update 4 legacy PyScript refs & remove private/path leaks |
| `browser-dualrun` | 54 / 3 / 8 | 3 | 4 | 0 | 13 | Keep as lightweight `contract` spec (`REQ-BDUALRUN-*`); update 13 legacy PyScript refs to 3-value `ENVIRONMENT` / Direct Pyodide |
| `browser-probes` | 76 / 6 / 11 | 4 | 7 | 2 | 2 | Keep as lightweight `contract` spec (`REQ-BPROBES-*`); reconcile `"seven contract areas"` → 9 areas, strip leaks/vague/legacy terms |
| `test-execution-paths` | 125 / 7 / 16 | 3 | 4 | 0 | 0 | Convert → `test-execution-paths-invariants` (`INV-TESTPATH-*`) |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only e2e-testing browser-test-harness browser-dualrun browser-probes test-execution-paths-invariants --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Run `python3 scripts/check-doc-spec-refs.py` after updating `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` for `test-execution-paths-invariants`.
