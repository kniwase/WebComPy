# Delta for ts-runtime-testing

## MODIFIED Requirements

### Requirement: Three-pass single-file runtime bundle build verification [TEST-TSRT-001]
- **Traces**: `REQ-TSRT-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: running `npm -w runtime run build` emits `pre-paint.<hash8>.js`, `main.<hash8>.js`, and `worker-entry.<hash8>.js` with `manifest.json` mapping `"pre-paint.js"`, `"main.js"`, and `"worker-entry.js"` to those hashed names, zero extra chunk files, zero source-map files, and `npm -w runtime run test` passes.

#### Scenario: Traced requirement 001 holds
- **WHEN** the runtime workspace build command runs and its output bundle set and manifest are inspected
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Parallel asset loader abstraction for archives and VFS files verification [TEST-TSRT-003]
- **Traces**: `REQ-TSRT-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `loadAsset` fetches and URI-scheme `resolvers`/`decodeInlineAsset` run concurrently with Pyodide loading before a pending fetch completes; `unpackArchive()`/`FS.writeFile()` populate VFS; `micropip` loads only for packages unresolved by `loadPackage()`; loader cases in `npm -w runtime run test` pass.

#### Scenario: Traced requirement 003 holds
- **WHEN** declared archive files, single files, and lockfile packages are loaded through fake fetch and fake Pyodide instances
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Worker host entry module and Phase B runtime extension hook verification [TEST-TSRT-006]
- **Traces**: `REQ-TSRT-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: missing startup `wc_worker_alive` handshake rejects after `aliveTimeoutMs` and terminates; boot resolves on `__webcompy_ready__` for `pyodide` and `js` runtimes and rejects on `wc_error`; `mergeWorkerConfig` unions packages and honors `reset_fields` and null clearing; blob URLs revoke on terminate; worker-host cases in `npm -w runtime run test` pass.

#### Scenario: Traced requirement 006 holds
- **WHEN** workers are spawned through fake worker and channel factories across alive, ready, error, config-merge, and inline-entry cases
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Plain PyScript standalone fallback and Cold TTI ship gate verification [TEST-TSRT-009]
- **Traces**: `REQ-TSRT-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: end-user
- **Pass-Criteria**: The traced behavior SHALL hold exactly: standalone `import webcompy` plus `app.run()` without `globalThis.__webcompy_host__` renders main-thread without hosted bundles, and worker spawning without `globalThis.__webcompy_host__.workerHost` raises; `npm -w runtime run test` passes.

#### Scenario: Traced requirement 009 holds
- **WHEN** a standalone `<script type="py">` page imports `webcompy` and runs without `__webcompy_host__`, and worker spawning runs without `workerHost`
- **THEN** every stated pass criterion SHALL hold with exact value equality
