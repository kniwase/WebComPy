# Tasks: Wave 14-4 — Remediate Server, RPC, Realtime, Hydration, TS Runtime, and Testing Specs

- [x] **T1. Update stale `## Purpose` blocks directly in `openspec/specs/` (`payload-compression`, `transfer-codec`, `signal-value-transfer`) and `openspec/SPEC_INDEX.md`** (<= 0.5h)
  - Verification: `python3 scripts/audit_specs.py --strict --checks 10 --check-legacy --only payload-compression transfer-codec signal-value-transfer`
- [x] **T2. Author delta specs for `testing-module`, `ts-runtime`, `web-workers`, and paired `-testing` specs** (<= 1.5h)
  - Verification: `npx --no-install openspec validate docs-wave14-server-rpc-ts-fixes --type change --strict`
- [x] **T3. Author delta specs for `typed-response`, `server-fetch-asgi`, `asgi-embed`, `ssg-via-ssr`, `hydration-data-transfer`, `signal-value-transfer`, `json-rpc`, `rpc-contracts`, `rpc-streaming`, `websocket-composable`, `sse-parser`, and paired `-testing` specs** (<= 1.5h)
  - Verification: Virtual-merge `audit_specs.py --strict --check-legacy --checks 1 2 3 4 5 6 7 8 9 10 12 13` passes at 0 issues and `python3 scripts/check_protected_tests.py --trace` passes
- [ ] **T4. Sync deltas in place to `openspec/specs/`, verify cross-refs, and archive** (<= 0.5h)
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --check-legacy && python3 scripts/check-doc-spec-refs.py && git diff --stat -- packages/ runtime/src/ docs_app/`
