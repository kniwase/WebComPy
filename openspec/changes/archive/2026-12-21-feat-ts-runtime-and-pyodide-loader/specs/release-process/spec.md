# Delta Specification: release-process

## ADDED Requirements

### Requirement: Committed TypeScript runtime artifacts stay in sync with source
CI (`runtime-check` job) and release packaging checks (`scripts/verify_built_distributions.py`) SHALL verify that the committed bundles and `manifest.json` under `packages/webcompy-server/src/webcompy_server/_runtime/` match a fresh run of `node runtime/scripts/build.mjs` and wheel SHA-256 checksums so Python wheel releases always ship up-to-date runtime assets without requiring Node.js during wheel builds.

#### Scenario: Release check detects stale runtime artifacts
- **WHEN** `runtime/src/**/*.ts` is modified without regenerating `_runtime/` artifacts
- **THEN** the verification check fails before packaging or release proceeds
