# Proposal: Wave 4 (Batch 4A): Refresh Reactivity, Signals, Effects, and Signal Transfer Specs

- **Change ID**: `docs-wave4-reactivity-signals`
- **Wave / PR**: `wave-4` (PR 4-1)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

The reactive signal graph (`reactive`, `readonly-signal`, `effect`, `signal-stream`, `signal-value-transfer`) is a `tier-3` deterministic core slated for Hypothesis property testing and `mutmut` mutation testing; its specs need strict error/edge-case closure and 1-to-1 `-testing` contracts.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `reactive` | 353 / 19 / 54 | 0 | 0 | 0 | 0 | Refresh (`REQ-REACT-*`, `api`/`contract`, `tier-3`) + `reactive-testing` |
| `readonly-signal` | 152 / 6 / 19 | 0 | 0 | 0 | 0 | Refresh (`REQ-ROSIG-*`, `api`) + `readonly-signal-testing` |
| `effect` | 62 / 4 / 8 | 0 | 0 | 0 | 0 | Refresh (`REQ-EFFECT-*`, `api`/`contract`, `tier-3`) + `effect-testing` |
| `signal-stream` | 108 / 6 / 15 | 0 | 0 | 0 | 0 | Refresh (`REQ-SIGSTR-*`, `api`/`contract`) + `signal-stream-testing` |
| `signal-value-transfer` | 189 / 5 / 26 | 0 | 0 | 0 | 0 | Refresh (`REQ-SIGXFER-*`, `contract`) + `signal-value-transfer-testing` |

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
