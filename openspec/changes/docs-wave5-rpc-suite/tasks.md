# Tasks: Wave 5 (Batch 5B-2): Refresh JSON-RPC, RPC Contracts, Middleware, Streaming, and WebSocket Specs

- [ ] **T1a. Verify source & tests for `json-rpc`, `rpc-contracts`, and `rpc-middleware`** (<= 1.5h): Inspect `webcompy/rpc/`, `webcompy_server/rpc/`, and existing RPC tests so every refreshed Requirement reflects verified `v0.0.20` behavior (file a GitHub Discussion per `CONTRIBUTING.md` for any bug found; do not edit code).
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [ ] **T1b. Verify source & tests for `rpc-streaming` and `rpc-websocket`** (<= 1.5h): Inspect streaming and WebSocket RPC modules (`_stream.py`, `_ws_client.py`, `_ws_endpoint.py`, `_subscriptions.py`) and existing tests.
  - Verification: `git diff --stat -- packages/ runtime/src/` (must be empty)
- [ ] **T2a. Remove `skip_specs: true` and refresh `json-rpc`, `rpc-contracts`, and `rpc-middleware` + `-testing` specs** (<= 2h): Remove temporary `skip_specs: true` from `.openspec.yaml`; refresh `json-rpc` (`REQ-JRPC-*`, `tier-3`), `rpc-contracts` (`REQ-RPCCON-*`, `tier-3`), and `rpc-middleware` (`REQ-RPCMW-*`) alongside their 1-to-1 `-testing` specs per `openspec/config.yaml`.
  - Verification: `npx --no-install openspec validate --changes`
- [ ] **T2b. Refresh `rpc-streaming` and `rpc-websocket` + `-testing` specs and sync deltas** (<= 2h): Refresh `rpc-streaming` (`REQ-RPCSTR-*`) and `rpc-websocket` (`REQ-RPCWS-*`) alongside their 1-to-1 `-testing` specs, then sync deltas into `openspec/specs/`.
  - Verification: `python3 scripts/audit_specs.py --strict --only json-rpc json-rpc-testing rpc-contracts rpc-contracts-testing rpc-middleware rpc-middleware-testing rpc-streaming rpc-streaming-testing rpc-websocket rpc-websocket-testing --check-legacy`
- [ ] **T3. Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`** (<= 0.5h): Update File → Spec Mapping, Current Specs, Framework Invariants, and domain ID prefix registry.
  - Verification: `npx --no-install openspec validate --changes && python3 scripts/check-doc-spec-refs.py`
- [ ] **T4. Archive Change & confirm zero audit/Delta issues** (<= 0.5h): Complete `openspec-sync-specs` / `openspec-archive-change` (or `npx --no-install openspec archive docs-wave5-rpc-suite`) and confirm zero strict validation warnings on touched specs, zero audit issues, and zero production code diffs.
  - Verification: `npx --no-install openspec validate --all --strict && python3 scripts/audit_specs.py --strict --only json-rpc json-rpc-testing rpc-contracts rpc-contracts-testing rpc-middleware rpc-middleware-testing rpc-streaming rpc-streaming-testing rpc-websocket rpc-websocket-testing --check-legacy && python3 scripts/audit_specs.py --strict --checks 1 && git diff --stat -- packages/ runtime/src/`
