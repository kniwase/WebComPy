# Spec Delta

## ADDED Requirements

### Requirement: Three-pass single-file runtime bundle build [REQ-TSRT-001]

- **Boundary**: `contract`

The runtime workspace build command (`npm -w runtime run build`) SHALL build the `pre-paint`, `main`, and `worker-entry` entries sequentially, each as one self-contained bundle (IIFE for `pre-paint`; ESM for `main` and `worker-entry`) with zero shared chunks and no source-map files, and SHALL emit a SHA-256 manifest mapping each logical bundle name to its `<name>.<hash>.js` serving name.

#### Scenario: [Contract] Building runtime assets produces three standalone bundles and manifest

- **WHEN** `npm -w runtime run build` is executed
- **THEN** exactly three standalone bundles (`pre-paint`, `main`, `worker-entry`) are emitted with a SHA-256 manifest mapping each logical name to `<name>.<hash>.js`, no extra chunk files, and no source-map files

### Requirement: Immutable hashed static runtime serving route [REQ-TSRT-002]

- **Boundary**: `contract`

Hashed runtime bundles SHALL be served under `${base_url}_webcompy-runtime/<entry>.<hash>.js` resolved through the SHA-256 manifest with `Cache-Control: public, max-age=31536000, immutable` from dev, production, prebuilt, and static-generation serving, without embedding runtime bundles in the core package.

#### Scenario: [Contract] Serving hashed runtime assets with immutable caching

- **WHEN** a client requests `${base_url}_webcompy-runtime/main.<hash>.js` from dev, production, or prebuilt serving, or reads the same hashed file from static-generation output
- **THEN** the logical `main` bundle bytes SHALL be served with `Cache-Control: public, max-age=31536000, immutable`

### Requirement: Parallel asset loader abstraction for archives and VFS files [REQ-TSRT-003]

- **Boundary**: `contract`

An asset loader SHALL resolve every file declared in the `#wc-manifest` Pyodide configuration to bytes concurrently with Pyodide loading, unpack zip and wheel archives into the virtual filesystem, write other files directly, and invoke `micropip` only for packages that `loadPackage()` does not resolve.

#### Scenario: [Contract] Parallel archive fetch and conditional micropip loading

- **WHEN** an application boots whose `#wc-manifest` declares archive files and lockfile packages
- **THEN** the asset loader fetches archives concurrently with Pyodide loading, unpacks them into the virtual filesystem, and `micropip` is not loaded when `loadPackage()` resolves every declared package

### Requirement: Pre-paint manifest application [REQ-TSRT-004]

- **Boundary**: `end-user`

The pre-paint bundle SHALL parse `#wc-pre-paint` entries matching `{i: number, k: string, s: "cookie" | "local_storage" | "session_storage", ci: boolean, v: [string, string][]}` and SHALL synchronously set each matching `style[data-webcompy-dynamic="{i}"]` text to the selected variant CSS before first paint.

#### Scenario: [EndUser] Stored preference applied before first paint

- **WHEN** the page loads with a valid `#wc-pre-paint` manifest and a matching persisted cookie or storage value
- **THEN** the pre-paint bundle updates the matching `style[data-webcompy-dynamic="{i}"]` text synchronously, without waiting for Pyodide or module execution

### Requirement: Eval-free custom element host bridge [REQ-TSRT-005]

- **Boundary**: `contract`

`globalThis.__webcompy_host__` SHALL expose `defineCustomElement(name, observedAttrs, definitionKey, callback?)`, attaching static `webcompyDefinitionKey` to each generated element class; same-key re-registration SHALL return the existing constructor, conflicting keys SHALL throw, and lifecycle dispatch SHALL prefer the element binding `notify` and fall back to `callback`.

#### Scenario: [Contract] Idempotent registration and conflict detection

- **WHEN** `defineCustomElement` is called for a tag name already registered
- **THEN** it returns the existing constructor when its static `webcompyDefinitionKey` equals the given `definitionKey`, and throws when the keys differ

#### Scenario: [Contract] Lifecycle callbacks dispatch integer codes

- **WHEN** a bridged element connects, an observed attribute changes, and the element disconnects
- **THEN** dispatch receives code `1` on connect, code `3` with `(attrName, oldValue, newValue)` on attribute change, and code `2` on disconnect

### Requirement: Worker host entry module and Phase B runtime extension hook [REQ-TSRT-006]

- **Boundary**: `contract`

The worker entry bundle SHALL initialize Pyodide inside a Dedicated Web Worker, expose `globalThis.__webcompy_worker_host__`, and report watchdog failures with `wc_worker_alive` and `wc_error`; worker spawning SHALL support manifest entries declaring `runtime: "pyodide" | "js"` over one shared `controlPort`.

#### Scenario: [Contract] Worker bootstraps direct Pyodide runtime

- **WHEN** a Web Worker runs the worker entry bundle and receives a valid `wc_worker_boot` payload with a transferred `controlPort`
- **THEN** Pyodide initializes inside the worker, `globalThis.__webcompy_worker_host__` is set, and the target worker module executes

#### Scenario: [Contract] Phase B non-Pyodide JS worker uses the same controlPort contract

- **WHEN** a manifest worker entry declares `runtime: "js"` with a dedicated `entry_url`
- **THEN** spawning launches that module worker and bridges `controlPort` messages (`__webcompy_ready__`, `wc_rpc`, `wc_peer_*`) identically to Pyodide workers

### Requirement: Direct Pyodide HTML boot contract and ordered head emission [REQ-TSRT-007]

- **Boundary**: `end-user`

Standard HTML SHALL emit `<head>` entries in order — dynamic style elements, `#wc-pre-paint`, the synchronous pre-paint bundle script with no `defer`, `async`, or module type, stylesheet links, and `modulepreload` for the hashed main bundle — together with `#wc-manifest`, and SHALL comply with Strict CSP (`script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'`).

#### Scenario: [EndUser] Rendered page boots directly into Pyodide under Strict CSP

- **WHEN** standard served HTML is generated under `Content-Security-Policy: script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'`
- **THEN** `<head>` follows the required order, the pre-paint script carries no `defer`, `async`, or module type attribute, a `modulepreload` link targets the hashed main bundle, and boot from `#wc-manifest` records the `runtime_ready` stage

### Requirement: Worker isolated dependency sys.path injection [REQ-TSRT-008]

- **Boundary**: `contract`

When the isolated worker-dependencies directory exists in the worker virtual filesystem, the worker entry SHALL prepend its absolute path to `sys.path` before importing or executing the worker module.

#### Scenario: [Contract] Worker imports isolated wheel dependency

- **WHEN** a worker bundle includes packages unpacked into the isolated worker-dependencies directory
- **THEN** the worker entry prepends that directory to `sys.path` and the worker imports those packages

### Requirement: Plain PyScript standalone fallback and Cold TTI ship gate [REQ-TSRT-009]

- **Boundary**: `end-user`

The core package SHALL remain runnable on plain `<script type="py">` pages for main-thread `import webcompy` and `app.run()` when `globalThis.__webcompy_host__` is absent, while worker spawning SHALL require the host runtime; documentation home Cold TTI SHALL improve by at least 15% over the recorded baseline without SPA transition regressions.

#### Scenario: [EndUser] Plain PyScript page smoke test succeeds

- **WHEN** a standalone `<script type="py">` page imports `webcompy` and calls `app.run()` without `globalThis.__webcompy_host__`
- **THEN** main-thread rendering and reactivity succeed without the hosted runtime bundles

## REMOVED Requirements

### Requirement: Three-pass single-file runtime bundle build
**Reason**: Refreshed as an observable CLI build-output contract via `npm -w runtime run build` and the SHA-256 manifest; the source build script path is scrubbed.
**Migration**: Replaced by REQ-TSRT-001 in the ADDED Requirements of this delta.

### Requirement: Immutable hashed static runtime serving route
**Reason**: Refreshed as an observable HTTP serving contract under `/_webcompy-runtime/<entry>.<hash>.js`; private module names and the core-package path are scrubbed.
**Migration**: Replaced by REQ-TSRT-002 in the ADDED Requirements of this delta.

### Requirement: Parallel asset loader abstraction for archives and VFS files
**Reason**: Refreshed to parallel-fetch, unpack, and conditional-`micropip` outcomes without loader source file names.
**Migration**: Replaced by REQ-TSRT-003 in the ADDED Requirements of this delta.

### Requirement: Pre-paint manifest application
**Reason**: Refreshed with an `end-user` Boundary and matching scenario prefix; the pre-paint entry schema is retained.
**Migration**: Replaced by REQ-TSRT-004 in the ADDED Requirements of this delta.

### Requirement: Eval-free custom element host bridge
**Reason**: Refreshed with a `contract` Boundary; host-bridge codes and binding preference are retained as observable dispatch behavior.
**Migration**: Replaced by REQ-TSRT-005 in the ADDED Requirements of this delta.

### Requirement: Worker host entry module and Phase B runtime extension hook
**Reason**: Refreshed with a `contract` Boundary; worker boot and JS-runtime `controlPort` contracts are retained.
**Migration**: Replaced by REQ-TSRT-006 in the ADDED Requirements of this delta.

### Requirement: Direct Pyodide HTML boot contract and ordered head emission
**Reason**: Refreshed with an `end-user` Boundary; head order and Strict CSP are retained, vague wording is removed, and the claim is scoped to standard served HTML.
**Migration**: Replaced by REQ-TSRT-007 in the ADDED Requirements of this delta.

### Requirement: Worker isolated dependency sys.path injection
**Reason**: Refreshed to the observable `sys.path` outcome; the source file name and internal directory literal are scrubbed.
**Migration**: Replaced by REQ-TSRT-008 in the ADDED Requirements of this delta.

### Requirement: Plain PyScript standalone fallback and Cold TTI ship gate
**Reason**: Refreshed retaining the standalone `<script type="py">` fallback as the sole permitted legacy-tag exception; the worker-host requirement is restated from verified behavior.
**Migration**: Replaced by REQ-TSRT-009 in the ADDED Requirements of this delta.
