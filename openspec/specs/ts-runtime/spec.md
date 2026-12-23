# ts-runtime Specification

## Purpose

Defines the TypeScript runtime foundation that bootstraps Pyodide directly, applies pre-paint preferences, bridges custom elements without eval, hosts workers, and ships as committed content-hashed bundles served immutably.

## Requirements

### Requirement: Three-pass single-file runtime bundle build [REQ-TSRT-001]

- **Boundary**: `contract`

`npm -w runtime run build` SHALL build `pre-paint.js`, `main.js`, and `worker-entry.js` sequentially using `inlineDynamicImports: true` (IIFE for `pre-paint`; ESM for `main` and `worker-entry`) with zero extra chunks or source maps, emitting `manifest.json` mapping `"pre-paint.js"`, `"main.js"`, and `"worker-entry.js"` to `<name>.<hash8>.js` (8-hex-char SHA-256 prefix).

#### Scenario: [Contract] Building runtime assets produces three standalone bundles and manifest

- **WHEN** `npm -w runtime run build` is executed
- **THEN** exactly three standalone bundles (`pre-paint.js`, `main.js`, `worker-entry.js`) SHALL be emitted with `manifest.json` mapping `"pre-paint.js"`, `"main.js"`, and `"worker-entry.js"` to `<name>.<hash8>.js` serving names, zero extra chunks, and zero source maps

### Requirement: Immutable hashed static runtime serving route [REQ-TSRT-002]

- **Boundary**: `contract`

Hashed runtime bundles SHALL be served under `${base_url}_webcompy-runtime/<entry>.<hash>.js` resolved through the SHA-256 manifest with `Cache-Control: public, max-age=31536000, immutable` from dev, production, prebuilt, and static-generation serving, without embedding runtime bundles in the core package.

#### Scenario: [Contract] Serving hashed runtime assets with immutable caching

- **WHEN** a client requests `${base_url}_webcompy-runtime/main.<hash>.js` from dev, production, or prebuilt serving, or reads the same hashed file from static-generation output
- **THEN** the logical `main` bundle bytes SHALL be served with `Cache-Control: public, max-age=31536000, immutable`

### Requirement: Parallel asset loader abstraction for archives and VFS files [REQ-TSRT-003]

- **Boundary**: `contract`

The asset loader (`loadAsset(source) -> Promise<ArrayBuffer>` with extensible URI-scheme `resolvers` and `decodeInlineAsset`) SHALL resolve `#wc-manifest` Pyodide files concurrently with Pyodide loading, unpack zip/wheel archives (`unpackArchive()`), write plain files (`FS.writeFile()`), and invoke `micropip` only for packages unresolved by `loadPackage()`.

#### Scenario: [Contract] Parallel archive fetch and conditional micropip loading

- **WHEN** an application boots whose `#wc-manifest` declares archive files and lockfile packages
- **THEN** `loadAsset` fetches SHALL run concurrently with Pyodide loading, `unpackArchive()`/`FS.writeFile()` SHALL populate the VFS, and `micropip` SHALL NOT load when `loadPackage()` resolves every declared package

### Requirement: Pre-paint manifest application [REQ-TSRT-004]

- **Boundary**: `end-user`

The pre-paint bundle SHALL parse `#wc-pre-paint` entries matching `{i: number, k: string, s: "cookie" | "local_storage" | "session_storage", ci: boolean, v: [string, string][]}` and SHALL synchronously set each matching `style[data-webcompy-dynamic="{i}"]` text to the selected variant CSS before first paint.

#### Scenario: [EndUser] Stored preference applied before first paint

- **WHEN** the page loads with a valid `#wc-pre-paint` manifest and a matching persisted cookie or storage value
- **THEN** the pre-paint bundle SHALL update the matching `style[data-webcompy-dynamic="{i}"]` text synchronously without waiting for Pyodide or module execution

### Requirement: Eval-free custom element host bridge [REQ-TSRT-005]

- **Boundary**: `contract`

`globalThis.__webcompy_host__` SHALL expose `defineCustomElement(name, observedAttrs, definitionKey, callback?)`, attaching static `webcompyDefinitionKey` to each generated class; same-key re-registration SHALL return the existing constructor, conflicting keys SHALL throw, and lifecycle dispatch SHALL prefer `this.__webcompyBinding.notify` over `callback`.

#### Scenario: [Contract] Idempotent registration and conflict detection

- **WHEN** `defineCustomElement` is called for a tag name already registered
- **THEN** it SHALL return the existing constructor when static `webcompyDefinitionKey` equals `definitionKey`, and SHALL throw when the keys differ

#### Scenario: [Contract] Lifecycle callbacks dispatch integer codes

- **WHEN** a bridged element connects, an observed attribute changes, and the element disconnects
- **THEN** dispatch SHALL receive code `1` on connect, code `3` with `(attrName, oldValue, newValue)` on attribute change, and code `2` on disconnect

### Requirement: Worker host entry module and Phase B runtime extension hook [REQ-TSRT-006]

- **Boundary**: `contract`

The worker entry bundle SHALL initialize Pyodide inside a Dedicated Web Worker, expose `globalThis.__webcompy_worker_host__`, send `wc_worker_alive` on startup before the `WorkerHost` `aliveTimeoutMs` (`30_000`) / `readyTimeoutMs` (`120_000`) watchdogs expire, and report failures with `wc_error`. `WorkerHost` SHALL support `runtime: "pyodide" | "js"` over `controlPort` and `mergeWorkerConfig` (`reset_fields`).

#### Scenario: [Contract] Worker bootstraps direct Pyodide runtime

- **WHEN** a Web Worker runs the worker entry bundle and receives a valid `wc_worker_boot` payload with a transferred `controlPort`
- **THEN** the worker SHALL post `wc_worker_alive`, initialize Pyodide, set `globalThis.__webcompy_worker_host__`, and execute the target worker module

#### Scenario: [Contract] Phase B non-Pyodide JS worker uses the same controlPort contract

- **WHEN** a manifest worker entry declares `runtime: "js"` with a dedicated `entry_url`
- **THEN** spawning SHALL launch that module worker and bridge `controlPort` messages (`__webcompy_ready__`, `wc_rpc`, `wc_peer_*`) identically to Pyodide workers

### Requirement: Direct Pyodide HTML boot contract and ordered head emission [REQ-TSRT-007]

- **Boundary**: `end-user`

Standard HTML SHALL emit `<head>` entries in order (dynamic styles, `#wc-pre-paint`, sync `pre-paint` script without `defer`/`async`/module, stylesheet links, `modulepreload` for main bundle) plus `#wc-manifest`, applying `manifest.pwa`, `dev_reload_url`, `app.sys_path_prepend`, `resource_version` (`__webcompy_host__.resourceVersion`), `app.profile` (`runtime_ready`), and `loading.showError()`, with zero PyScript tags or inline executable scripts under Strict CSP.

#### Scenario: [EndUser] Rendered page boots directly into Pyodide under Strict CSP

- **WHEN** standard served HTML is generated under `Content-Security-Policy: script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'`
- **THEN** `<head>` SHALL follow the required order with zero PyScript tags or executable inline `<script>` blocks, the pre-paint script SHALL carry no `defer`/`async`/module attributes, `modulepreload` SHALL target the hashed main bundle, and boot from `#wc-manifest` SHALL record `runtime_ready`

### Requirement: Worker isolated dependency sys.path injection [REQ-TSRT-008]

- **Boundary**: `contract`

When `./_wc_worker_deps` exists in the worker virtual filesystem, the worker entry SHALL prepend its resolved path to `sys.path` before importing or executing the worker module.

#### Scenario: [Contract] Worker imports isolated wheel dependency

- **WHEN** a worker bundle includes packages unpacked into `./_wc_worker_deps`
- **THEN** the worker entry SHALL prepend `./_wc_worker_deps` to `sys.path` and the worker SHALL import those packages

### Requirement: Plain PyScript standalone fallback and Cold TTI ship gate [REQ-TSRT-009]

- **Boundary**: `end-user`

The core package SHALL remain runnable on plain `<script type="py">` pages for main-thread `import webcompy` and `app.run()` when `globalThis.__webcompy_host__` is absent, while worker spawning SHALL require `globalThis.__webcompy_host__.workerHost`.

#### Scenario: [EndUser] Plain PyScript page smoke test succeeds

- **WHEN** a standalone `<script type="py">` page imports `webcompy` and calls `app.run()` without `globalThis.__webcompy_host__`
- **THEN** main-thread rendering and reactivity SHALL succeed without the hosted runtime bundles
