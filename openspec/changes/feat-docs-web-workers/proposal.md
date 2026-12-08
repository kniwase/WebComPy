# Proposal

## Why

Changes 1–3 (`refactor-rpc-dispatch-and-worker-env`, `feat-web-workers-core`, and `feat-web-workers-cli`) delivered Web Worker runtime support (`webcompy.worker`), browser/SSR/testing ports (`BrowserWorkerPort`, `ServerWorkerPort`, `InProcessWorkerPort`), and automatic CLI/SSR/SSG/prebuild bootstrap generation (`/_webcompy-worker/`), alongside generated API skeletons and `llms_preamble.md` updates. However, the documentation site (`docs_app`) still lacks a conceptual guide explaining Web Worker architecture and workflows, an interactive live Pyodide Web Worker demo in the Examples gallery, documentation of `InProcessWorkerPort` and `/_webcompy-worker/` artifacts in Server & Tooling guides, and `e2e/docs/` regression coverage.

## What Changes

- **Web Workers Conceptual Guide (`/documents/advanced/web-workers`)**:
  - Add `docs_app/documents/web_workers.md` and thin async wrapper `docs_app/pages/document/web_workers.py`, registered in `docs_app/docs_manifest.py` under `Advanced Usage` with `group: "Rendering & Performance"` immediately after `pwa` (grouping browser worker offloading alongside Service Worker/PWA capabilities while cross-linking RPC contracts and server tooling).
  - Follow the shared Advanced page structure (`Lead`, `When to use`, `Setup`, `Recipes`, `Behavior notes`, `Pitfalls`, `Next steps`): authoring workers with `WebWorker(name, entrypoint="<module>:<attr>")` and `app.workers.register(...)`, component consumption via `use_worker()` (lazy shared pool, `connect()`, `WorkerClient`), shared typed contracts (`Procedure`, `StreamingProcedure`, `batch`, `notify`), zero-copy transferable binary framing (`bytes`/`bytearray` dataclass fields, plus `memoryview` buffer encoding to `bytes`), explicit `script=` overrides and standalone worker setup (`sys.path`, `IS_WORKER`), runtime identity & logging rules (`IS_WORKER == True`, `ENVIRONMENT == "other"`, `IS_EMSCRIPTEN == True`), SSR/SSG/Prebuild/PWA integration (`ServerWorkerPort` no-op, `/_webcompy-worker/{slug}-{hash8}.py`, `<meta name="webcompy-workers">`), browserless `TestRenderer` + `InProcessWorkerPort` unit testing, common pitfalls, and reciprocal Next Steps links.
- **Interactive Live Pyodide Worker Example (`/documents/examples/web-workers`)**:
  - Add `docs_app/documents/example_web_workers.md`, `docs_app/pages/document/example_web_workers.py` (via `examples_page_template(..., demo_app="web_workers")`), and isolated showcase files `docs_app/static/_demos/web_workers/app.py` and `docs_app/static/_demos/web_workers/worker.py`.
  - Whitelist `"web_workers": []` in `docs_app/static/_demos/standard.html` so the live demo runs a real non-COI Pyodide `PyWorker` inside the isolated demo iframe via `WebWorker("compute", script="/_demos/web_workers/worker.py")` (relying on `BrowserWorkerPort`'s automatic inheritance of the iframe's `<script type="py" config>` while keeping `docs_app` nav-shell pages completely free of worker registrations and `<meta name="webcompy-workers">`).
  - Demonstrate typed Unary RPC offloading, `StreamingProcedure` progress with in-flight cancellation, zero-copy transferable `bytes` processing, and concurrent main-thread UI responsiveness, styled cleanly for both light and dark modes via framework design tokens. Guard `run_worker(...)` in `worker.py` with `if IS_WORKER:` so CPython `TestRenderer` + `InProcessWorkerPort` unit tests execute deterministically, and include both the standalone `worker.py` breakdown and a `"Production CLI entrypoint wiring"` section in `example_web_workers.md`.
- **Server & Tooling Guide Updates, Reciprocal Links, Search Index & LLM Docs Sync**:
  - Update `docs_app/documents/server_testing.md` (`TestRendererResult.worker_port` and `InProcessWorkerPort` / `WORKER_PORT_KEY` testing table and recipe), `docs_app/documents/server_cli_reference.md` (brief `/_webcompy-worker/` output notes under `start`, `generate`, and `prebuild` without introducing unmatched `--flag` strings), and `docs_app/documents/server_serving_modes.md` (`/_webcompy-worker/` caching/materialization and `PrebuildManifest.worker_scripts`).
  - Add reciprocal links to `docs_app/documents/rpc_contracts.md` and `docs_app/documents/pwa.md`, regenerate and format `docs_app/docs_search_index.py`, review/sync `docs_app/llms_preamble.md` if needed, and verify `scripts/check_llms_docs.py` (`81` pages, `20` demos).
- **Unit Tests & Docs E2E Suite Integration**:
  - Update `tests/test_docs_manifest.py`, `tests/test_docs_links.py`, `tests/test_docs_llms.py`, and add CPython `TestRenderer` + `InProcessWorkerPort` tests for the `web_workers` showcase app (plus zero-worker verification on `docs_app`) in `tests/test_docs_demos.py`.
  - Add `e2e/docs/test_web_workers.py` to the `docs-documents` E2E group (`prod` + `static`) and `e2e/docs/test_examples_web_workers.py` to the `docs-fetch` E2E group (`static`) in both `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml`.

## Capabilities

### New Capabilities

(None)

### Modified Capabilities

- `docs-site-documents`: Add `/documents/advanced/web-workers` in `Advanced Usage` (`group: "Rendering & Performance"` after `pwa`), append `web-workers` to the `Examples` category (`/documents/examples/web-workers`), and document `InProcessWorkerPort` and `/_webcompy-worker/` build/serving details in `Server & Tooling` guides.
- `demo-iframe-isolation`: Whitelist `"web_workers": []` in `docs_app/static/_demos/standard.html` to run a live `PyWorker` showcase inside an isolated iframe without registering workers on the docs shell, and cover `web_workers` under light/dark design-token contrast rules.
- `docs-e2e`: Add Playwright E2E tests verifying the `/documents/advanced/web-workers` guide (`prod` and `static` in `docs-documents`) and live Pyodide Worker Unary, Streaming+cancel, and zero-copy transferable interactions in `/documents/examples/web-workers` (`static` in `docs-fetch`).

## Known Issues Addressed

- **Documents the `IS_WORKER` / `IS_EMSCRIPTEN` / `ENVIRONMENT` runtime model**: Clarifies worker-specific environment detection and logging behavior for application authors in the conceptual guide without changing framework behavior.
- **Unaddressed known issues**: All remaining open items in `openspec/config.yaml` Known Issues (reactive collection element-level granularity, MD5 component IDs, virtual DOM diffing / `SwitchElement`, `BrowserHistoryPort.__del__`, per-API Web capability probing, and module-level `_app_di_scope`/`_app_instance` fallbacks) remain unchanged.

## Non-goals

- Modifying framework runtime, CLI build, prebuild, or test-harness Python packages (`packages/webcompy`, `packages/webcompy-server`, `packages/webcompy-cli`, `packages/webcompy-testing`).
- Changing `webcompy init` project templates or per-worker wheel bundling behavior.
- Documenting unsupported MicroPython (`type="mpy"`) workers or `SharedWorker` coordination.
- Editing gitignored `docs/` generated output files directly.

## Impact

- **Documentation Content & App**: `docs_app/docs_manifest.py`, `docs_app/docs_search_index.py`, `docs_app/llms_preamble.md` (review/sync), new `docs_app/documents/web_workers.md` & `docs_app/documents/example_web_workers.md`, new `docs_app/pages/document/web_workers.py` & `docs_app/pages/document/example_web_workers.py`, updates to `docs_app/documents/{server_testing,server_cli_reference,server_serving_modes,rpc_contracts,pwa}.md`.
- **Isolated Demo Showcase**: `docs_app/static/_demos/standard.html` and new `docs_app/static/_demos/web_workers/{app.py,worker.py}`.
- **Unit & Docs E2E Tests / CI**: `tests/test_docs_{manifest,links,llms,demos}.py`, new `e2e/docs/test_web_workers.py` & `e2e/docs/test_examples_web_workers.py`, `scripts/run-e2e-tests.sh`, `.github/workflows/ci.yml`.
- **OpenSpec Specs & Review Index**: `openspec/specs/{docs-site-documents,demo-iframe-isolation,docs-e2e}/spec.md`, `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`.
