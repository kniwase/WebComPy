# Proposal: TypeScript Runtime Foundation and Direct Pyodide Loader

## Why

To replace PyScript cleanly in Change 3 without risking a big-bang cutover, WebComPy needs a tested, minimal TypeScript host runtime (`runtime/`) that handles pre-paint SSR styling/theme restoration, loading-screen lifecycle management, direct Pyodide bootstrapping, safe custom-element bridging (eliminating `window.eval()`), and dedicated Web Worker initialization.

Building and shipping the TypeScript runtime artifacts alongside the existing PyScript path in Change 2 allows full unit/type/build verification before Change 3 switches HTML emission to direct Pyodide.

## What Changes

- **Introduce `runtime/` TypeScript package**: Add strict TypeScript sources for three standalone entry bundles:
  1. `pre-paint.js` (synchronous IIFE for `<head>` pre-paint theme/layout manifest application using `{i, k, s, ci, v}[]` schema).
  2. `main.js` (single-file ESM for Pyodide loading, `LoadingController`, and host bridge APIs including `defineCustomElement`).
  3. `worker-entry.js` (single-file ESM for direct Pyodide Web Worker bootstrap).
- **3-pass sequential Vite build script (`runtime/scripts/build.mjs`)**: Run Vite's Node API `build()` three times sequentially—once per entry with `inlineDynamicImports: true`—so `pre-paint.js` emits as IIFE and `main.js` / `worker-entry.js` each emit as self-contained single-file ESM bundles without shared chunks.
- **Commit unhashed artifacts + `manifest.json`**: Store unhashed `pre-paint.js`, `main.js`, `worker-entry.js`, and a content-hash `manifest.json` under `packages/webcompy-server/src/webcompy_server/_runtime/` so Git diffs remain clean while dev/SSG serving resolves hashed filenames (`<name>.<hash>.js`).
- **Extend `PrebuildManifest` backward-compatibly**: Add `js_runtime_files: dict[str, str] = {}` while keeping `PREBUILD_SCHEMA_VERSION = 1`.
- **Update governance and docs**: Sync `.agents/skills/webcompy-review/SKILL.md`, `openspec/SPEC_INDEX.md`, and `docs_app/llms_preamble.md`.

## Non-goals

- Do not switch HTML generation (`_html.py`) or `_browser_test_harness.py` away from PyScript in this change (deferred to `refactor-direct-pyodide-and-environment-api`).
- Do not bump `PREBUILD_SCHEMA_VERSION` or `LOCKFILE_VERSION` in this change.
- Do not implement `single_file=True` inline HTML bundling in this change (deferred to `feat-single-file-html-output`).

## Known Issues Addressed

- Solves Vite 6 / Rollup 4 multi-entry limitation where a single `vite.config.ts` cannot emit both an IIFE bundle and multiple zero-chunk-split ESM bundles (`inlineDynamicImports: true` is rejected on multi-input builds).
- Establishes an eval-free `defineCustomElement` bridge compatible with `_custom_element.py:76-90` (`webcompyDefinitionKey`, integer lifecycle codes `1`/`2`/`3`, idempotent lookup).
- Preserves screen-reader accessibility of `LoadingController.showError()` by removing `aria-hidden` from `[data-wc-substatus]` rather than `#webcompy-loading`.

## Impact

- **Added**: `runtime/` TypeScript project (`package.json`, `tsconfig.json`, `scripts/build.mjs`, `src/`, Vitest tests) and committed built assets + `manifest.json` in `packages/webcompy-server/src/webcompy_server/_runtime/`.
- **Backward Compatibility**: Existing PyScript runtime and `PREBUILD_SCHEMA_VERSION = 1` remain fully operational and default.
