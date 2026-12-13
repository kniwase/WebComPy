# Spec Delta

## ADDED Requirements

### Requirement: Official docs_app shall opt into micropython-worker mode in production while framework default remains pyodide

`docs_app/webcompy_config.py` SHALL configure `WebComPyBuildConfig(..., runtime_mode="micropython-worker")` so the official WebComPy documentation site builds and runs with the MicroPython main-thread renderer and Dedicated Pyodide App Worker across dev, prod SSR, and SSG static deployments, while `WebComPyBuildConfig.runtime_mode`'s framework default remains `"pyodide"`. Overriding `docs_app` via `--runtime-mode pyodide` SHALL continue to produce a valid main-thread Pyodide build.

#### Scenario: docs_app production configuration builds in micropython-worker mode by default
- **WHEN** `webcompy generate` or `webcompy start` runs for `docs_app` without `--runtime-mode`
- **THEN** `docs_app` SHALL emit `<script type="mpy" config="...">`, `<script id="wc-manifest" type="application/json">`, `webcompy_mpy-*.zip`, `/_webcompy-worker/_wc_app_worker-*.py`, and local `micropython/{micropython.mjs,micropython.wasm}` assets while `WebComPyBuildConfig(app_module).runtime_mode` for user projects remains `"pyodide"`

### Requirement: The Rendering & Performance block shall include a Hybrid Runtime Mode guide

The `Advanced Usage` category SHALL include `hybrid-runtime` at `/documents/advanced/hybrid-runtime` (`docs_app/documents/hybrid_runtime.md` via `docs_app/pages/document/hybrid_runtime.py`) under `group: "Rendering & Performance"` immediately after `/documents/advanced/web-workers` and preceding `/documents/advanced/dependency-injection-deep-dive`. The guide SHALL document:
1. The architectural trade-offs and selection criteria between `WebComPyBuildConfig.runtime_mode = "pyodide"` (default single-thread main-thread Pyodide) and `"micropython-worker"` (opt-in MicroPython `v1.28+` main-thread renderer + Dedicated Pyodide App Worker).
2. Opt-in activation in `webcompy_config.py` and CLI `--runtime-mode` overrides across `start`, `generate`, `prebuild`, and `inspect serve`.
3. Two-Phase Boot (`<script type="mpy">`, `#webcompy-loading` Python takeover, `wc-manifest` declarative `data-wc-state`, `data-wc-bind-*`, `data-wc-local`, and lossless `data-wc-replay` Event Replay into Phase 2 hydration).
4. UI IR / JSONL v1 DOM Security Gatekeeper invariants, strict-CSP compatibility via `window.__wcp_js_gate` without `'unsafe-eval'`, and `COOP`/`COEP`-free static hosting compatibility.
5. Hybrid-compatible coding patterns (`is_live_client()`, `StoragePort` / `STORAGE_PORT_KEY`, `await DomNodeRef.get_bounding_client_rect()`, and zero-main-thread-relay P2P `MessageChannel` worker RPC via `use_worker()` and `inject_worker_peer()`), plus loopback (`InMemoryRemoteTransport`) and Playwright (`--runtime-mode micropython-worker`) testing.

#### Scenario: Hybrid Runtime Mode guide registered in Rendering & Performance order
- **WHEN** `docs_app.docs_manifest` is validated and sidebar navigation renders
- **THEN** `/documents/advanced/hybrid-runtime` SHALL appear in `Advanced Usage` under `Rendering & Performance` immediately after `/documents/advanced/web-workers`
- **AND** `prev_next("/documents/advanced/hybrid-runtime")` SHALL return `/documents/advanced/web-workers` as Prev and `/documents/advanced/dependency-injection-deep-dive` as Next

#### Scenario: Hybrid Runtime Mode guide maintains reciprocal cross-links
- **WHEN** `tests/test_docs_links.py` validates documentation cross-links
- **THEN** `hybrid_runtime.md` SHALL carry valid reciprocal links with `web_workers.md`, `loading_screen.md`, `hydration_and_transfer.md`, `server_project_configuration.md`, `server_serving_modes.md`, `server_testing.md`, and `example_hybrid_runtime.md`

### Requirement: Examples section shall include a Hybrid Runtime Mode showcase page

`docs_app/docs_manifest.py` SHALL register `/documents/examples/hybrid-runtime` (`docs_app/documents/example_hybrid_runtime.md` via `docs_app/pages/document/example_hybrid_runtime.py` backed by `docs_app/static/_demos/hybrid_runtime/{app.py,worker.py}`) in `Examples` immediately after `/documents/examples/worker-matplotlib` and preceding `/documents/migration/from-jinja2-fastapi` (bringing the manifest to 84 pages and 22 demo-backed pages). `docs_app/static/_demos/standard.html` SHALL resolve parent Pyodide configuration from either `script[type="py"][config]` or `script#wc-manifest` (`app_worker.config`) and SHALL boot `app=hybrid_runtime` using `<script type="mpy">` (`webcompy._mpy_renderer`) on the iframe main thread paired with a live Pyodide App Worker and P2P Compute Worker served entirely from local runtime assets without external CDN fetches.

#### Scenario: Live Hybrid Runtime showcase page renders narrative, live hybrid iframe, and sources
- **WHEN** `/documents/examples/hybrid-runtime` is opened on the dev/prod server or statically generated site
- **THEN** the page SHALL render its Markdown narrative, embedded live `hybrid_runtime` iframe executing MicroPython on the iframe main thread alongside a Pyodide App Worker and P2P Compute Worker, and complete `app.py` / `worker.py` code listings

## MODIFIED Requirements

### Requirement: Docs site SHALL ship static hosting cache headers for immutable runtime and wheel assets

`docs_app/static/_headers` SHALL declare `Cache-Control: public, max-age=31536000, immutable` for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, and `/_webcompy-worker/*` so static deployments copy `_headers` to the output root and cache versioned Pyodide and MicroPython runtime bundles, content-hashed application and `webcompy_mpy-*.zip` archives, content-hashed worker bootstrap scripts (`_wc_app_worker-*.py` and generated worker entrypoints), and build-versioned `_webcompy-resource/*` fetches without overriding revalidation on HTML pages, `/llms*.txt`, mirrored `/documents/**/*.md` endpoints, or unhashed static files.

#### Scenario: Generated docs output includes static cache header rules for runtime, packages, resources, and workers
- **WHEN** `webcompy generate` runs for `docs_app`
- **THEN** `dist/_headers` SHALL exist and configure `public, max-age=31536000, immutable` for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, and `/_webcompy-worker/*`

### Requirement: The Rendering & Performance block shall include a Web Workers guide

The `Advanced Usage` category SHALL include `web-workers` at `/documents/advanced/web-workers` under `group: "Rendering & Performance"` immediately after `pwa` and preceding `hybrid-runtime`. The guide SHALL explain `WebWorker` (`entrypoint` and `script`), `use_worker()`, typed RPC contracts (`Procedure`, `StreamingProcedure`, `batch`, `notify`), multi-channel `WorkerServer.di_scope` and per-call `DIScope` lifecycle teardown, `inject_worker_peer(target, *, shared=True)` P2P `MessageChannel` worker-to-worker RPC, zero-copy transferable payloads, `IS_WORKER` and `is_live_client()` rules, SSR/SSG/Prebuild/PWA integration, and `TestRenderer.worker_port` (`InProcessWorkerPort` `parent_scope` and Single-Writer `shared=True`) testing.

#### Scenario: Web Workers conceptual guide registered in Rendering & Performance order
- **WHEN** `docs_app.docs_manifest` is validated and sidebar navigation renders
- **THEN** `/documents/advanced/web-workers` SHALL appear in `Advanced Usage` under `Rendering & Performance` immediately after `/documents/advanced/pwa`
- **AND** `prev_next` SHALL walk `pwa` -> `web-workers` -> `hybrid-runtime` -> `dependency-injection-deep-dive` cleanly

#### Scenario: Conceptual guide covers core, P2P worker DI, CLI, and testing workflows
- **WHEN** `docs_app/documents/web_workers.md` is read
- **THEN** it SHALL carry flat `title`/`description` frontmatter, H2 TOC sections matching the Advanced structure, `WebWorker` + `entrypoint=` registration, `use_worker()` and `inject_worker_peer()` recipes, `WorkerServer.di_scope` lifecycle guidance, `IS_WORKER` rules, SSR/SSG/prebuild notes, and `TestRenderer.worker_port` testing guidance

### Requirement: Server & Tooling guides shall document Web Worker testing and build artifacts

`Server & Tooling` guides SHALL cover both Web Worker and Hybrid Runtime (`runtime_mode="micropython-worker"`) build artifacts, CLI flags, and testing helpers:
- `server_cli_reference.md` SHALL document `--runtime-mode` across `start`, `generate`, `prebuild`, and `inspect serve` while preserving exact parser flag parity.
- `server_project_configuration.md` and `server_serving_modes.md` SHALL document `WebComPyBuildConfig.runtime_mode` (`"pyodide"` default vs `"micropython-worker"` opt-in), `webcompy_mpy-*.zip`, `/_webcompy-worker/_wc_app_worker-*.py`, `/_webcompy-worker/` script delivery, local `micropython/{micropython.mjs,micropython.wasm}` bundling, Phase 1 `<head>` preloads, and `PrebuildManifest` fields (`worker_scripts`, `runtime_mode`, `mpy_wheel_filename`, `app_worker_script`).
- `server_testing.md` SHALL document `InProcessWorkerPort` (`WORKER_PORT_KEY`, `parent_scope`, `shared=True`), `TestRendererResult.worker_port`, `FakeStoragePort` (`STORAGE_PORT_KEY`), `InMemoryRemoteTransport` / `WorkerAppRenderContext` loopback testing, and `--runtime-mode micropython-worker` Playwright E2E runs.

#### Scenario: CLI Reference remains synchronized with parser flags after runtime-mode additions
- **WHEN** `tests/test_docs_cli_reference.py` runs after updating `server_cli_reference.md`
- **THEN** all subcommand tables and per-section documented long flags (including `--runtime-mode`) SHALL match `webcompy_cli._argparser` and `webcompy_cli._inspect` exactly

#### Scenario: Testing guide covers worker, storage, and hybrid loopback helpers
- **WHEN** `/documents/server/testing` is read
- **THEN** `TestRendererResult.worker_port`, `InProcessWorkerPort` (`WORKER_PORT_KEY`), `FakeStoragePort` (`STORAGE_PORT_KEY`), and hybrid `micropython-worker` verification guidance SHALL appear with browserless testing snippets

### Requirement: Examples section shall include a Matplotlib in Worker showcase page

`docs_app/docs_manifest.py` SHALL register `/documents/examples/worker-matplotlib` (`example_worker_matplotlib.md` via `example_worker_matplotlib.py`) in `Examples` immediately after `/documents/examples/web-workers` and immediately before `/documents/examples/hybrid-runtime` (84 manifest pages, 22 demo-backed pages total across `DOCS_SECTIONS`). The page SHALL embed `worker.py` source, cover in-app split and external `package_path` CLI wiring, and cross-link `web_workers.md`, `example_matplotlib.md`, `example_web_workers.md`, and `example_hybrid_runtime.md`.

#### Scenario: Manifest order, Prev/Next paging, and LLM counts reflect worker-matplotlib and hybrid-runtime
- **WHEN** `tests/test_docs_manifest.py`, `tests/test_docs_links.py`, `tests/test_docs_llms.py`, and `scripts/check_llms_docs.py` run
- **THEN** `/documents/examples/worker-matplotlib` SHALL follow `/documents/examples/web-workers` and precede `/documents/examples/hybrid-runtime`, which in turn precedes `/documents/migration/from-jinja2-fastapi`
- **AND** `collect_llms_pages()` SHALL report 84 manifest pages and 22 demo-backed pages with valid reciprocal links and zero broken `.md` targets
