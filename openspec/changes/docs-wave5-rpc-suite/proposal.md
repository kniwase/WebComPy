# Proposal: Wave 5 (Batch 5B-2): Refresh JSON-RPC, RPC Contracts, Middleware, Streaming, and WebSocket Specs

- **Change ID**: `docs-wave5-rpc-suite`
- **Wave / PR**: `wave-5` (PR 5-3)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

The 5 RPC specs share wire-protocol error codes, auth/middleware failure paths, and streaming disconnect semantics; refreshing them together ensures consistent Boundary C wire contracts and 1-to-1 `-testing` coverage.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `json-rpc` | 363 / 17 / 58 | 0 | 0 | 0 | 0 | Refresh (`REQ-JRPC-*`, `api`/`contract`) + `json-rpc-testing` |
| `rpc-contracts` | 273 / 11 / 42 | 0 | 0 | 0 | 0 | Refresh (`REQ-RPCCON-*`, `contract`) + `rpc-contracts-testing` |
| `rpc-middleware` | 86 / 7 / 10 | 0 | 0 | 0 | 0 | Refresh (`REQ-RPCMW-*`, `api`/`contract`) + `rpc-middleware-testing` |
| `rpc-streaming` | 105 / 6 / 16 | 0 | 0 | 0 | 0 | Refresh (`REQ-RPCSTR-*`, `api`/`contract`) + `rpc-streaming-testing` |
| `rpc-websocket` | 243 / 14 / 37 | 0 | 0 | 0 | 0 | Refresh (`REQ-RPCWS-*`, `api`/`contract`) + `rpc-websocket-testing` |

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
