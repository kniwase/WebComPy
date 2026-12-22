# Proposal: Wave 4 (Batch 4A): Refresh Reactivity, Signals, Effects, and Signal Transfer Specs

- **Change ID**: `docs-wave4-reactivity-signals`
- **Wave / PR**: `wave-4` (PR 4-1)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

The reactive signal graph (`reactive`, `readonly-signal`, `effect`, `signal-stream`, `signal-value-transfer`) is a `tier-3` deterministic core slated for Hypothesis property testing and `mutmut` mutation testing; its specs currently contain 56 private symbol leaks and 19 `>500`-char requirements and need strict error/edge-case closure and 1-to-1 `-testing` contracts.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `reactive` | 353 / 19 / 54 | 8 | 45 | 0 | 0 | Refresh (`REQ-REACT-*`, `api`/`contract`, `tier-3`) + `reactive-testing` (optional `reactive-invariants` if needed) |
| `readonly-signal` | 152 / 6 / 19 | 4 | 0 | 0 | 0 | Refresh (`REQ-ROSIG-*`, `api`) + `readonly-signal-testing` |
| `effect` | 62 / 4 / 8 | 0 | 0 | 0 | 0 | Refresh (`REQ-EFFECT-*`, `api`/`contract`, `tier-3`) + `effect-testing` |
| `signal-stream` | 108 / 6 / 15 | 4 | 0 | 0 | 0 | Refresh (`REQ-SIGSTR-*`, `api`/`contract`) + `signal-stream-testing` |
| `signal-value-transfer` | 189 / 5 / 26 | 3 | 11 | 1 | 0 | Refresh (`REQ-SIGXFER-*`, `contract`) + `signal-value-transfer-testing` |

## Known Issues Addressed

`signal-value-transfer` relies on `webcompy-cid-<md5(name)>` component IDs (`packages/webcompy/src/webcompy/components/_libs.py:480`) tracked in `openspec/config.yaml` Known Issues; this change documents verified current behavior only without modifying code.

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only reactive reactive-testing readonly-signal readonly-signal-testing effect effect-testing signal-stream signal-stream-testing signal-value-transfer signal-value-transfer-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized and verify via `python3 scripts/check-doc-spec-refs.py`.
