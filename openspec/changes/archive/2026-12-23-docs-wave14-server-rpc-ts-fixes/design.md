# Design: Server / RPC / TS Runtime / Testing Spec Remediation (PR 14-4)

## Authoring Rules Applied

1. **ID Preservation**: All existing `REQ-*` and `TEST-*` IDs stay invariant; new trailing contracts (`REQ-TESTMOD-024`, `REQ-WORKER-019`) and paired `TEST-*` entries append at the end of their specs.
2. **Delta Style**: Requirements keeping existing scenario headings use `## MODIFIED Requirements`; requirements updating or restoring scenarios use `## REMOVED Requirements` + `## ADDED Requirements` with refreshed requirement prose titles under the same `[REQ-*]` / `[TEST-*]` IDs.
3. **Protected Marker Integrity**: Every `TEST-TSRT-*`, `TEST-TESTMOD-*`, `TEST-JRPC-*`, `TEST-RPCCON-*`, `TEST-HYDRATE-*`, `TEST-CODEC-*`, `TEST-SIGXFER-*`, `TEST-SFETCH-*`, `TEST-SSG-*`, `TEST-TRESP-*`, and `TEST-WORKER-*` tag referenced in `tests/acceptance/` and `runtime/tests/` remains valid and faithfully traced.
4. **Testing Module Concrete Restoration**: To satisfy the 500-char requirement body limit while restoring every concrete public symbol, signature, and attribute from `v0.0.20` `webcompy_testing`, long member lists are placed in compact markdown tables or concrete Scenario assertions.
