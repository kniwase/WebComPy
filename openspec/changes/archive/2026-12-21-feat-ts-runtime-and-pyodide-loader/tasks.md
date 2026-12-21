# Tasks: TypeScript Runtime Foundation and Direct Pyodide Loader

## 1. TypeScript Runtime Project & 3-Pass Vite Build

- [x] 1.1 Initialize `runtime/` with `package.json`, `package-lock.json`, `tsconfig.json` (strict mode), Vitest config (`happy-dom`), Oxlint/Oxfmt, and `runtime/scripts/build.mjs`.
- [x] 1.2 Implement `runtime/scripts/build.mjs` calling Vite's Node API `build()` three times sequentially (`src/entries/pre-paint.ts` -> `pre-paint.js` as IIFE, `src/entries/main.ts` -> `main.js` as single-file ESM, `src/entries/worker-entry.ts` -> `worker-entry.js` as single-file ESM) with `inlineDynamicImports: true` and generating `manifest.json` with SHA-256 content hashes (excluding `.js.map` from production wheels).
- [x] 1.3 Emit committed unhashed bundles (`pre-paint.js`, `main.js`, `worker-entry.js`) and `manifest.json` into `packages/webcompy-server/src/webcompy_server/_runtime/`.

## 2. Core Runtime Modules

- [x] 2.1 Implement `runtime/src/core/types.ts` (`WcManifestV2`, `WorkerManifestEntry`, `PrePaintEntry`, `PrePaintManifest`), `runtime/src/core/pyodide-loader.ts` (parallel `loadAsset()`, `unpackArchive()`, conditional `micropip`), `runtime/src/core/config-merge.ts`, and `runtime/src/core/worker-host.ts`.
- [x] 2.2 Implement `runtime/src/entries/pre-paint.ts` reading `<script type="application/json" id="wc-pre-paint">` with the `{i, k, s, ci, v}[]` schema (`s`: `"cookie" | "local_storage" | "session_storage"`, `v`: `[string, string][]`).
- [x] 2.3 Implement `runtime/src/core/loading.ts` (`LoadingController`) preserving the 5 standard stage messages (`_html.py:306-312`), removing `aria-hidden` from `[data-wc-substatus]` in `showError()`, binding `[data-wc-reload]` clicks to `window.location.reload()`, and observing `data-wc-complete` via `MutationObserver`.
- [x] 2.4 Implement `defineCustomElement(name, observedAttrs, definitionKey, callback?)` on `globalThis.__webcompy_host__` setting `BridgeClass.webcompyDefinitionKey = definitionKey`, dispatching integer lifecycle codes `1`/`2`/`3` (supporting `this.__webcompyBinding.notify(...)` and optional callback), and enforcing idempotent lookup vs. mismatch error.
- [x] 2.5 Implement `runtime/src/entries/main.ts` and `runtime/src/entries/worker-entry.ts` (plus `runtime/src/workers/worker-entry.ts` with Watchdog and `globalThis.__webcompy_worker_host__`).

## 3. Python Integration & Prebuild Manifest

- [x] 3.1 Add `js_runtime_files: Mapping[str, str] = {}` to `PrebuildManifest` while keeping `PREBUILD_SCHEMA_VERSION = 1`.
- [x] 3.2 Add helper and immutable serving route (`${base_url}_webcompy-runtime/<name>.<hash>.js`) in `webcompy-server` / `webcompy-cli` (`_output.py`, `_asgi.py`, `_server.py`) resolving hashed filenames via `_runtime/manifest.json`.
- [x] 3.3 Add CI `runtime-check` job (`detect-scope`: `has-runtime-changes`) and `_runtime/` SHA-256 wheel verification in `scripts/verify_built_distributions.py`.

## 4. Tests, Docs, and Governance Verification

- [x] 4.1 Write Vitest unit tests covering `pre-paint.ts` (`#wc-pre-paint`), `LoadingController` (5 stages, `[data-wc-substatus]` `aria-hidden`, `[data-wc-reload]`, `MutationObserver`), `defineCustomElement` (codes `1`/`2`/`3`, idempotency, mismatch error), and `main.ts` / `worker-entry.ts`.
- [x] 4.2 Update `.agents/skills/webcompy-review/SKILL.md`, `openspec/SPEC_INDEX.md`, and verify `docs_app/llms_preamble.md` (no edit required: internal runtime only, no public API or user-facing JS build requirement changed).
- [x] 4.3 Run `npm test`, `npm run build`, `pytest`, `python3 scripts/check-doc-spec-refs.py`, and `python3 scripts/check_llms_docs.py`.
