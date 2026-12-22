# Proposal: Wave 1 (Batch 1B): Sync Internal Test Harness Specs to Direct Pyodide & Convert Execution Paths to -invariants

- **Change ID**: `docs-wave1-test-harness-sync`
- **Wave / PR**: `wave-1` (PR 1-2)
- **Affected Behavior Boundaries**: `contract`

## Why

Internal browser test harness specs (`browser-dualrun`, `browser-test-harness`, `browser-probes`, `e2e-testing`) still contain 20 obsolete PyScript / `ENVIRONMENT == "pyscript"` references after the `v0.0.20` Direct Pyodide cutover, and `test-execution-paths` is a repository structure invariant rather than a runtime behavior spec.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `e2e-testing` | 88 / 7 / 12 | 0 | 0 | 0 | 0 | Keep as lightweight `contract` spec; sync legacy ref & align with Wave 11 E2E slimming |
| `browser-test-harness` | 103 / 6 / 19 | 0 | 0 | 0 | 0 | Keep as lightweight `contract` spec; update 4 legacy PyScript refs & remove private refs |
| `browser-dualrun` | 54 / 3 / 8 | 0 | 0 | 0 | 0 | Keep as lightweight `contract` spec; update 13 legacy PyScript refs to 3-value `ENVIRONMENT` / Direct Pyodide |
| `browser-probes` | 76 / 6 / 11 | 0 | 0 | 0 | 0 | Keep as lightweight `contract` spec; update 2 legacy PyScript refs to Pyodide version-bump sweep |
| `test-execution-paths` | 125 / 7 / 16 | 0 | 0 | 0 | 0 | Convert → `test-execution-paths-invariants` (`INV-TESTPATH-*`) |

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
