# Proposal: Wave 1 (Batch 1B): Refresh Public webcompy-testing Spec and Add 1-to-1 testing-module-testing

- **Change ID**: `docs-wave1-testing-module-spec`
- **Wave / PR**: `wave-1` (PR 1-3)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

`testing-module` specifies the published `webcompy-testing` user-facing package (`FakeDOMNode`, fake ports, `TestRenderer`, `create_test_asgi_app`), not an internal harness. It currently carries 23 private symbol leaks and 7 prose bodies exceeding 500 characters, and lacks a 1-to-1 `testing-module-testing` verification spec.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `testing-module` | 457 / 21 / 71 | 0 | 0 | 0 | 0 | Refresh as full `api`/`contract` spec (`REQ-TESTMOD-*`) + create `testing-module-testing` (`TEST-TESTMOD-*`) |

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
