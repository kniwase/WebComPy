# Proposal: Wave 5 (Batch 5C): Refresh SSE, WebSocket Composables, and Typed API Client Specs

- **Change ID**: `docs-wave5-realtime-typed-client`
- **Wave / PR**: `wave-5` (PR 5-4)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

Realtime streaming (`sse-composable`, `sse-parser`, `websocket-composable`) and typed HTTP/realtime client specs require deterministic reconnect/parse-error contracts (without wall-clock timing thresholds in `-testing`).

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `sse-composable` | 260 / 14 / 37 | 0 | 0 | 0 | 0 | Refresh (`REQ-SSE-*`, `api`/`contract`) + `sse-composable-testing` |
| `sse-parser` | 49 / 2 / 8 | 0 | 0 | 0 | 0 | Refresh (`REQ-SSEPARSE-*`, `contract`, `tier-2`) + `sse-parser-testing` |
| `websocket-composable` | 178 / 9 / 24 | 0 | 0 | 0 | 0 | Refresh (`REQ-WS-*`, `api`/`contract`) + `websocket-composable-testing` |
| `typed-api-client` | 188 / 8 / 34 | 0 | 0 | 0 | 0 | Refresh (`REQ-TAPI-*`, `api`/`contract`) + `typed-api-client-testing` |
| `typed-realtime` | 103 / 6 / 14 | 0 | 0 | 0 | 0 | Refresh (`REQ-TREAL-*`, `api`/`contract`) + `typed-realtime-testing` |
| `typed-response` | 69 / 5 / 9 | 0 | 0 | 0 | 0 | Refresh (`REQ-TRESP-*`, `api`/`contract`) + `typed-response-testing` |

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
