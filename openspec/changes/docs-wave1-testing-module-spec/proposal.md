# Proposal: Wave 1 (Batch 1B): Refresh Public webcompy-testing Spec and Add 1-to-1 testing-module-testing

- **Change ID**: `docs-wave1-testing-module-spec`
- **Wave / PR**: `wave-1` (PR 1-3)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

`testing-module` specifies the published `webcompy-testing` user-facing package (`FakeDOMNode`, fake ports, `TestRenderer`, `create_test_asgi_app`), not an internal harness. It currently carries 21 private symbol/path leaks, 14 prose bodies exceeding 500 characters, and 2 vague words, and lacks a 1-to-1 `testing-module-testing` verification spec.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `testing-module` | 447 / 20 / 70 | 14 | 21 | 2 | 0 | Refresh as full `api`/`contract` spec (`REQ-TESTMOD-*`) + create `testing-module-testing` (`TEST-TESTMOD-*`); fold non-normative `## Notes` into `Purpose` / `design.md` |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only testing-module testing-module-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with `testing-module` and `testing-module-testing`.
