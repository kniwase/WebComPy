# Proposal: Wave 5 (Batch 5B-1): Refresh ASGI Embed, Server Fetch ASGI, and Fetch Middleware Specs

- **Change ID**: `docs-wave5-asgi-fetch`
- **Wave / PR**: `wave-5` (PR 5-2)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

Server ASGI embedding and fetch middleware specs need clean Boundary B/C separation, HTTP error/timeout edge-case closure, and 1-to-1 `-testing` specs while keeping PR size within the 3-6 spec guideline.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `asgi-embed` | 66 / 4 / 10 | 0 | 0 | 0 | 0 | Refresh (`REQ-ASGI-*`, `api`/`contract`) + `asgi-embed-testing` |
| `server-fetch-asgi` | 182 / 10 / 26 | 0 | 0 | 0 | 0 | Refresh (`REQ-SFETCH-*`, `contract`) + `server-fetch-asgi-testing` |
| `fetch-middleware` | 90 / 7 / 11 | 0 | 0 | 0 | 0 | Refresh (`REQ-FETCHMW-*`, `api`/`contract`) + `fetch-middleware-testing` |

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
