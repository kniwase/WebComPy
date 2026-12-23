# ts-runtime-testing Specification

## Purpose

Verification specification for `ts-runtime`: each requirement traces exactly one `REQ-TSRT-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with the TypeScript runtime test suite (`npm -w runtime run test`) using fake Pyodide instances, fake workers, and constructed manifests, plus build-output and HTTP assertions for packaging and serving, without a browser or network access where the traced requirement permits.

## Requirements

### Requirement: Three-pass single-file runtime bundle build verification [TEST-TSRT-001]
- **Traces**: `REQ-TSRT-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; sequential pre-paint/main/worker-entry bundle build, manifest hash8 mapping, zero extra chunks and zero source maps
- **Pass-Criteria**: The traced behavior SHALL hold exactly: running `npm -w runtime run build` emits `pre-paint.js`, `main.js`, and `worker-entry.js` with `manifest.json` mapping `"pre-paint.js"`, `"main.js"`, and `"worker-entry.js"` to `<name>.<hash8>.js` serving names, zero extra chunk files, zero source-map files, and `npm -w runtime run test` passes.

#### Scenario: Traced requirement 001 holds
- **WHEN** the runtime workspace build command runs and its output bundle set and manifest are inspected
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Immutable hashed static runtime serving route verification [TEST-TSRT-002]
- **Traces**: `REQ-TSRT-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; hashed /_webcompy-runtime/ route byte parity and immutable Cache-Control across dev, prod, prebuilt, and SSG serving
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each hashed serving URL under `/_webcompy-runtime/<entry>.<hash>.js` returns bytes equal to its logical bundle with header `Cache-Control: public, max-age=31536000, immutable` in dev, production, prebuilt, and static-generation serving, and the TypeScript runtime test suite (`npm -w runtime run test`) passes.

#### Scenario: Traced requirement 002 holds
- **WHEN** each hashed runtime URL is requested from dev, production, and prebuilt serving and read from static-generation output
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Parallel asset loader abstraction for archives and VFS files verification [TEST-TSRT-003]
- **Traces**: `REQ-TSRT-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; concurrent loadAsset/URI resolvers/decodeInlineAsset with Pyodide load, archive/VFS population, conditional micropip fallback
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `loadAsset` fetches and URI-scheme `resolvers`/`decodeInlineAsset` run concurrently with Pyodide loading before a pending fetch completes; `unpackArchive()`/`FS.writeFile()` populate VFS; `micropip` loads only for packages unresolved by `loadPackage()`; loader cases in `npm -w runtime run test` pass.

#### Scenario: Traced requirement 003 holds
- **WHEN** declared archive files, single files, and lockfile packages are loaded through fake fetch and fake Pyodide instances
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Pre-paint manifest application verification [TEST-TSRT-004]
- **Traces**: `REQ-TSRT-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; cookie/local_storage/session_storage pre-paint variant matching (case sensitivity and first-cookie precedence), unchanged/malformed input no-op without throwing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: cookie, `local_storage`, and `session_storage` variants select matching CSS (case-insensitive where configured; first cookie occurrence wins); unchanged or malformed inputs leave style text untouched without throwing; the pre-paint cases in the TypeScript runtime test suite (`npm -w runtime run test`) pass.

#### Scenario: Traced requirement 004 holds
- **WHEN** `#wc-pre-paint` entries are applied against constructed cookie and storage values, including malformed inputs
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Eval-free custom element host bridge verification [TEST-TSRT-005]
- **Traces**: `REQ-TSRT-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; idempotent same-key vs throwing key conflict registration, integer connect/attribute/disconnect dispatch codes, binding notify precedence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: same-key registration returns the existing constructor and conflicting keys throw; connect, attribute-change, and disconnect dispatch codes `1`, `3` (with attribute values), and `2`; a present binding `notify` wins over the callback; the custom-element cases in the TypeScript runtime test suite (`npm -w runtime run test`) pass.

#### Scenario: Traced requirement 005 holds
- **WHEN** elements are registered repeatedly and through connect, attribute-change, and disconnect lifecycles
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Worker host entry module and Phase B runtime extension hook verification [TEST-TSRT-006]
- **Traces**: `REQ-TSRT-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; wc_worker_alive watchdog timeout termination, pyodide/js __webcompy_ready__ vs wc_error boot, mergeWorkerConfig reset_fields, blob URL revoke on terminate
- **Pass-Criteria**: The traced behavior SHALL hold exactly: missing startup `wc_worker_alive` handshake rejects after `aliveTimeoutMs` and terminates; boot resolves on `__webcompy_ready__` for `pyodide` and `js` runtimes and rejects on `wc_error`; `mergeWorkerConfig` unions packages and honors `reset_fields` and null clearing; blob URLs revoke on terminate; worker-host cases in `npm -w runtime run test` pass.

#### Scenario: Traced requirement 006 holds
- **WHEN** workers are spawned through fake worker and channel factories across alive, ready, error, config-merge, and inline-entry cases
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Direct Pyodide HTML boot contract and ordered head emission verification [TEST-TSRT-007]
- **Traces**: `REQ-TSRT-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; #wc-manifest parse and __webcompy_host__ install with runtime_ready, load-error display, Strict CSP ordered head and modulepreload
- **Pass-Criteria**: The traced behavior SHALL hold exactly: bootstrap parses `#wc-manifest`, sets `globalThis.__webcompy_host__`, runs the app, and records `runtime_ready`; load failure shows loading errors; standard HTML follows the traced head order and Strict CSP header with sync pre-paint script and `modulepreload`; the TypeScript runtime test suite (`npm -w runtime run test`) passes.

#### Scenario: Traced requirement 007 holds
- **WHEN** bootstrap runs against constructed manifests and generated standard HTML is inspected under the Strict CSP header
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Worker isolated dependency sys.path injection verification [TEST-TSRT-008]
- **Traces**: `REQ-TSRT-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; wc_worker_alive post and __webcompy_worker_host__ install, conditional ./_wc_worker_deps sys.path prepend, script/entrypoint/executor dispatch, missing-port/boot wc_error
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the worker posts `wc_worker_alive`, installs `globalThis.__webcompy_worker_host__`, prepends `./_wc_worker_deps` to `sys.path` when present, and executes script, entrypoint, and executor targets; missing port and boot failure report `wc_error`; the worker-entry cases in the TypeScript runtime test suite (`npm -w runtime run test`) pass.

#### Scenario: Traced requirement 008 holds
- **WHEN** the worker entry runs against a fake scope and fake Pyodide instance with and without the isolated dependencies directory
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Plain PyScript standalone fallback and Cold TTI ship gate verification [TEST-TSRT-009]
- **Traces**: `REQ-TSRT-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; standalone script-type-py main-thread run without __webcompy_host__, worker spawn failure without workerHost
- **Pass-Criteria**: The traced behavior SHALL hold exactly: standalone `import webcompy` plus `app.run()` without `globalThis.__webcompy_host__` renders main-thread without hosted bundles, and worker spawning without `globalThis.__webcompy_host__.workerHost` raises; `npm -w runtime run test` passes.

#### Scenario: Traced requirement 009 holds
- **WHEN** a standalone `<script type="py">` page imports `webcompy` and runs without `__webcompy_host__`, and worker spawning runs without `workerHost`
- **THEN** every stated pass criterion SHALL hold with exact value equality
