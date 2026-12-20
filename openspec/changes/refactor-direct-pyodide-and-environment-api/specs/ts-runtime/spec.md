# Delta Specification: ts-runtime

## ADDED Requirements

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
