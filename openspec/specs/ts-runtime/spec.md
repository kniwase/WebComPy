# ts-runtime Specification

## Purpose

Defines the TypeScript runtime foundation that bootstraps Pyodide directly, applies pre-paint preferences, bridges custom elements without eval, hosts workers, and ships as committed content-hashed bundles served immutably.

## Requirements

### Requirement: Three-pass single-file runtime bundle build
`runtime/scripts/build.mjs` SHALL invoke Vite's Node API `build()` sequentially once per entry point with `inlineDynamicImports: true`, producing `pre-paint.js` as an IIFE bundle and `main.js` and `worker-entry.js` as self-contained single-file ESM bundles with zero shared chunks and excluding `.js.map` from production wheels.

#### Scenario: Building runtime assets produces three standalone bundles and manifest
- **WHEN** `node runtime/scripts/build.mjs` is executed
- **THEN** `packages/webcompy-server/src/webcompy_server/_runtime/` contains `pre-paint.js`, `main.js`, `worker-entry.js`, and `manifest.json` mapping each logical filename to its content-hashed serving filename (`<name>.<hash>.js`), with no extra chunk files emitted

### Requirement: Immutable hashed static runtime serving route
`webcompy-server` and `webcompy-cli` (`_output.py`, `_asgi.py`, `_server.py`) SHALL resolve hashed filenames from `_runtime/manifest.json` and serve them at `${base_url}_webcompy-runtime/<name>.<hash>.js` with `Cache-Control: public, max-age=31536000, immutable` without bundling JS into `packages/webcompy`.

#### Scenario: Serving hashed runtime assets with immutable caching
- **WHEN** a client requests `${base_url}_webcompy-runtime/main.<hash>.js` from dev, prod, or prebuilt ASGI serving (or reads SSG output)
- **THEN** the matching `_runtime/main.js` content is served with `Cache-Control: public, max-age=31536000, immutable`

### Requirement: Parallel asset loader abstraction for archives and VFS files
`pyodide-loader.ts` SHALL provide a `loadAsset(source) -> Promise<ArrayBuffer>` abstraction for application, framework, and worker dependency zip archives and single VFS files, fetched in parallel with `loadPyodide()` and unpacked via `unpackArchive()` or `FS.writeFile()`, invoking `micropip` only for packages unresolved by `loadPackage()`.

#### Scenario: Parallel archive fetch and conditional micropip loading
- **WHEN** `main.ts` boots an application whose `#wc-manifest` declares archive files and Pyodide lockfile packages
- **THEN** `loadAsset()` fetches archives concurrently with `loadPyodide()`, unpacks them into the Emscripten FS, and skips loading `micropip` when `loadPackage()` resolves all declared packages

### Requirement: Pre-paint manifest application
`pre-paint.js` SHALL parse `<script type="application/json" id="wc-pre-paint">` entries matching the `{i: number, k: string, s: "cookie" | "local_storage" | "session_storage", ci: boolean, v: [string, string][]}[]` schema and apply matching variant CSS to `<style data-webcompy-dynamic="{i}">.textContent` synchronously before first paint.

#### Scenario: Stored preference applied before first paint
- **WHEN** the page loads with a valid `#wc-pre-paint` manifest and a matching persisted cookie or storage value
- **THEN** `pre-paint.js` updates `<style data-webcompy-dynamic="{i}">.textContent` synchronously without waiting for Pyodide or ESM module execution

### Requirement: Eval-free custom element host bridge
`main.js` SHALL expose `defineCustomElement(name, observedAttrs, definitionKey, callback?)` on `globalThis.__webcompy_host__`, attaching static `webcompyDefinitionKey = definitionKey` to the generated `HTMLElement` subclass and dispatching `connectedCallback`, `disconnectedCallback`, and `attributeChangedCallback` using integer codes `1`, `2`, and `3` (preferring `this.__webcompyBinding.notify(...)` when present, falling back to `callback` otherwise).

#### Scenario: Idempotent registration and conflict detection
- **WHEN** `defineCustomElement` is called for a tag name already registered in `customElements`
- **THEN** it returns the existing constructor if `existing.webcompyDefinitionKey === definitionKey`, and throws an error if `existing.webcompyDefinitionKey` does not match `definitionKey`

#### Scenario: Lifecycle callbacks dispatch integer codes
- **WHEN** a bridged custom element is connected, has an observed attribute changed, and is disconnected
- **THEN** the lifecycle dispatcher is invoked with code `1` on connect, code `3` with `(attrName, oldValue, newValue)` on attribute change, and code `2` on disconnect

### Requirement: Worker host entry module and Phase B runtime extension hook
`worker-entry.js` SHALL initialize Pyodide inside a Dedicated Web Worker, expose `globalThis.__webcompy_worker_host__`, and support Watchdog error reporting (`wc_worker_alive` / `wc_error`). `workerHost.spawn()` SHALL interpret `WcManifestV2.workers` entries supporting `runtime: "pyodide" | "js"` over the shared `controlPort` (`__webcompy_ready__`, `wc_rpc`, `wc_peer_*`) protocol.

#### Scenario: Worker bootstraps direct Pyodide runtime
- **WHEN** a Web Worker is instantiated with `worker-entry.js` and receives a valid `wc_worker_boot` payload with transferred `controlPort`
- **THEN** Pyodide initializes inside the worker, sets `globalThis.__webcompy_worker_host__`, and executes the target worker module

#### Scenario: Phase B non-Pyodide JS worker uses the same controlPort contract
- **WHEN** a `WcManifestV2.workers` entry declares `runtime: "js"` with a dedicated `entry_url`
- **THEN** `workerHost.spawn()` launches that module worker and bridges `controlPort` messages (`__webcompy_ready__`, `wc_rpc`, `wc_peer_*`) identically to Pyodide workers

### Requirement: Direct Pyodide HTML boot contract and ordered head emission
`webcompy_server/_html.py` SHALL emit `<head>` entries in order: `<style data-webcompy-dynamic="...">`, `#wc-pre-paint`, synchronous `pre-paint.<hash>.js` (no `defer`/`async`/`type="module"`), and stylesheets plus `modulepreload` for `main.<hash>.js`, paired with `#wc-manifest` and `"runtime_ready"`. Standard HTML SHALL comply with Strict CSP (`script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'`).

#### Scenario: Rendered page boots directly into Pyodide under Strict CSP
- **WHEN** an application HTML document is generated and served with `Content-Security-Policy: script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'`
- **THEN** `<head>` follows the required order, contains zero PyScript tags or executable inline `<script>` blocks, boots and hydrates cleanly with FOUC prevention and worker execution, and records `"runtime_ready"`

### Requirement: Worker isolated dependency sys.path injection
`worker-entry.ts` SHALL check for `./_wc_worker_deps` during Python initialization and prepend it to `sys.path` before importing the worker entry module.

#### Scenario: Worker imports isolated wheel dependency
- **WHEN** a worker bundle includes packages unpacked into `./_wc_worker_deps`
- **THEN** `worker-entry.js` prepends `./_wc_worker_deps` to `sys.path` and the worker imports those packages successfully

### Requirement: Plain PyScript standalone fallback and Cold TTI ship gate
Pure-Python `packages/webcompy` SHALL remain runnable on plain `<script type="py">` pages for main-thread `import webcompy` and `app.run()` (falling back when `globalThis.__webcompy_host__` is absent; `WorkerPoolExecutor` requires an explicit user script outside `webcompy_server`). Direct-Pyodide `docs_app` home Cold TTI SHALL improve by at least 15% over the PyScript baseline without SPA transition regressions.

#### Scenario: Plain PyScript page smoke test succeeds
- **WHEN** a standalone `<script type="py">` page imports `webcompy` and calls `app.run()` without `globalThis.__webcompy_host__`
- **THEN** main-thread rendering and reactivity succeed without requiring `_runtime/*.js`
