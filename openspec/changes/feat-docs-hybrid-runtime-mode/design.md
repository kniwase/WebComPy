# Design: Documentation, Live Showcase, LLM Context Suite, and Production `docs_app` Switch to Hybrid Runtime Mode

## Context

With Changes 1–6 in place, WebComPy supports two client runtime modes from a single Python codebase:
- `runtime_mode="pyodide"` (framework default): single-thread Pyodide on the browser main thread.
- `runtime_mode="micropython-worker"` (opt-in): MicroPython `v1.28+` (`<script type="mpy">`, `< 20 KB` `webcompy_mpy-*.zip`, `~0.5 MB` WASM) on the main thread for Phase 1 instant UI, DOM patching, security gatekeeping, and `MessageChannel` P2P brokering, paired with a Dedicated Pyodide Web Worker (`WorkerAppRenderContext`) running all application Python off the main thread.

`docs_app` serves three critical roles in WebComPy:
1. Human-facing conceptual guides, interactive live demos (`/_demos/`), and generated API Reference pages (`82` manifest pages and `21` demos today).
2. AI/LLM-facing documentation (`/llms.txt`, `/llms-small.txt`, `/llms-full.txt`, and mirrored `/documents/**/*.md` endpoints) validated by `scripts/check_llms_docs.py`.
3. End-to-end production dogfooding of the framework itself (`e2e/docs/`).

## Goals / Non-Goals

**Goals:**
- Switch `docs_app/webcompy_config.py` to `runtime_mode="micropython-worker"` so the official WebComPy documentation site runs on the Hybrid Runtime in production (dev, prod SSR, and SSG static export), serving as a live real-world showcase while keeping a 1-line rollback path to `"pyodide"`.
- Author a comprehensive, contract-accurate `/documents/advanced/hybrid-runtime` guide and a live `/documents/examples/hybrid-runtime` showcase demonstrating Phase 1 `wc-manifest` UI + lossless Event Replay + off-main-thread Pyodide App Worker + P2P `MessageChannel` Compute Worker execution in real browsers (including static export without `COOP`/`COEP` headers or CDN calls).
- Update `docs_app/static/_demos/standard.html` so all 22 demo iframes work seamlessly under the MicroPython-hosted `docs_app` shell (`wc-manifest`) as well as under `--runtime-mode pyodide`, and run all primary `e2e/docs/` groups against `docs_app` in `micropython-worker` mode plus a `docs-pyodide` smoke group.
- Keep all CLI flag tables (`tests/test_docs_cli_reference.py`), reciprocal cross-links (`tests/test_docs_links.py`), generated API Reference pages (`scripts/generate_api_reference.py --check`), LLM bundles (`scripts/check_llms_docs.py`), and universal spec indexes (`scripts/check-doc-spec-refs.py`, `AGENTS.md <= 24,000` bytes) 100% passing.

**Non-Goals:**
- Changing the framework default `WebComPyBuildConfig.runtime_mode` away from `"pyodide"` (existing user applications keep `"pyodide"` unless they explicitly opt into `"micropython-worker"`).

## Decisions

### Decision 1: Information Architecture & Manifest Placement (`84` Pages, `22` Demos)

**Choice**:
1. **`Advanced Usage` -> `Rendering & Performance`**: Append `/documents/advanced/hybrid-runtime` (`label: "Hybrid Runtime Mode"`, `source: "documents/hybrid_runtime.md"`, `group: "Rendering & Performance"`) immediately after `/documents/advanced/web-workers` and before `/documents/advanced/dependency-injection-deep-dive`.
   - Readers progress naturally from `SSR & SSG` -> `Hydration & Data Transfer` -> ... -> `Progressive Web App` -> `Web Workers` (offloading compute tasks) -> `Hybrid Runtime Mode` (moving the entire application runtime into a Dedicated Pyodide App Worker with MicroPython main-thread rendering and P2P worker channels).
2. **`Examples`**: Append `/documents/examples/hybrid-runtime` (`label: "Hybrid Runtime Showcase"`, `source: "documents/example_hybrid_runtime.md"`) immediately after `/documents/examples/worker-matplotlib` and before `/documents/migration/from-jinja2-fastapi`.
   - `DOCS_SECTIONS` grows cleanly from `82` to `84` manifest pages and from `21` to `22` demo-backed pages.
3. **Reciprocal Cross-Linking (`tests/test_docs_links.py`)**:
   - Add verified reciprocal link pairs between `hybrid_runtime.md` (`/documents/advanced/hybrid-runtime`) and:
     - `web_workers.md` (`/documents/advanced/web-workers`)
     - `loading_screen.md` (`/documents/advanced/loading-screen`)
     - `hydration_and_transfer.md` (`/documents/advanced/hydration-and-transfer`)
     - `server_project_configuration.md` (`/documents/server/project-configuration`)
     - `server_serving_modes.md` (`/documents/server/serving-modes`)
     - `server_testing.md` (`/documents/server/testing`)
     - `example_hybrid_runtime.md` (`/documents/examples/hybrid-runtime`)
   - Plus reciprocal links between `example_hybrid_runtime.md` and `example_web_workers.md` / `example_worker_matplotlib.md`.

### Decision 2: Production `docs_app` Switch to `micropython-worker` & Standalone Offline-Capable Live Showcase

**Choice**:
- **`docs_app/webcompy_config.py` production switch**:
  - Set `runtime_mode="micropython-worker"` directly on `WebComPyBuildConfig(...)` in `docs_app/webcompy_config.py`.
  - Because `docs_app` now builds with `runtime_mode="micropython-worker"` natively, `/_webcompy-assets/{PYSCRIPT_VERSION}/micropython/{micropython.mjs,micropython.wasm}` and `webcompy_mpy-*.zip` are automatically emitted by the standard Change 5 build pipeline (and if overridden via `--runtime-mode pyodide`, the showcase's `static_routes` fallback ensures local MicroPython assets remain available for `/documents/examples/hybrid-runtime`).
  - Keep `static_routes` emitting `/_demos/hybrid_runtime/webcompy_mpy.zip` (via `make_mpy_renderer_zip`) and `/_demos/hybrid_runtime/_wc_app_worker.py` (bootstrapping `static._demos.hybrid_runtime.app:app` via `run_app_worker(app)`).
- **Parent-mode-agnostic config discovery in `docs_app/static/_demos/standard.html`**:
  - Extract a helper `resolveParentPyodideConfig(parentDoc)` that checks `parentDoc.querySelector('script[type="py"][config]')` and `parentDoc.getElementById("wc-manifest")` (`manifest.app_worker.config`: `files` / `packages`, `interpreter`, `lockFileURL`). This keeps all 22 demo iframes working identically under `docs_app`'s production `micropython-worker` shell as well as under `--runtime-mode pyodide`.
- **True Hybrid Boot for `app === "hybrid_runtime"` in `standard.html`**:
  - Register `"hybrid_runtime": []` in `APP_PACKAGES` and mark `"hybrid_runtime"` in `HYBRID_APPS`.
  - When `standard.html?app=hybrid_runtime` loads:
    1. It pre-renders the showcase's initial SSR-style DOM inside `#webcompy-app` including a Phase 1 `data-wc-local` inspector toggle and a `data-wc-replay` `"Queue Early Action"` button, emits `<script id="wc-manifest" type="application/json">` pointing `app_worker.script` at `/_demos/hybrid_runtime/_wc_app_worker.py` and `workers["hybrid-compute"]` at `/_demos/hybrid_runtime/worker.py`, installs `window.__wcp_js_gate`, and boots `<script type="mpy">` with `webcompy._mpy_renderer.boot.boot_hybrid_main()`!
    2. Inside the demo (`docs_app/static/_demos/hybrid_runtime/app.py` + `worker.py`):
       - Displays live runtime telemetry (`IS_WORKER`, `is_live_client()`, main-thread renderer `"MicroPython v1.28+"` vs `"TestRenderer / Direct"`), persisted `use_local_storage("wc-hybrid-notes", ...)` state, an `await card_ref.get_bounding_client_rect()` layout inspector button, and a **"Run Heavy Worker Pipeline (App Worker + P2P Compute Worker)"** button that executes CPU-intensive Monte Carlo / matrix simulation across `inject_worker_peer("hybrid-compute", shared=True)` while a continuous main-thread responsiveness ticker proves `0` dropped frames on the UI thread!
    3. Because `docs_app/_llms.py` detects `demo_app="hybrid_runtime"` on `ExampleHybridRuntimePage`, `/documents/examples/hybrid-runtime.md` and `/llms-full.txt` automatically inline `static/_demos/hybrid_runtime/app.py` (and `example_hybrid_runtime.md` embeds `worker.py` narrative/listing, matching `example_web_workers.md` and `example_worker_matplotlib.md`).

### Decision 3: Full-Suite `e2e/docs/` on Production `micropython-worker` + `docs-pyodide` Rollback Smoke

**Choice**:
- Extend `e2e/docs/conftest.py` with optional `WEBCOMPY_DOCS_RUNTIME_MODE` (unset -> uses `docs_app/webcompy_config.py`'s committed `runtime_mode="micropython-worker"`; set to `"pyodide"` or `"micropython-worker"` -> passes `--runtime-mode` to `webcompy start` / `webcompy generate`).
- Update any outer-shell bootstrap assertions in `e2e/docs/` to verify `<script type="mpy" config="...">` and `<script id="wc-manifest" type="application/json">` when running in `micropython-worker` mode (and `<script type="py" config="...">` when overridden with `WEBCOMPY_DOCS_RUNTIME_MODE=pyodide`).
- Run all 5 primary docs E2E groups (`docs-home`, `docs-documents` across `[prod, static]`, `docs-demos`, `docs-matplotlib`, `docs-fetch`) directly against `docs_app` in its production `micropython-worker` mode:
  - `e2e/docs/test_hybrid_runtime.py` and `e2e/docs/test_docs_app_hybrid_mode.py` run in `docs-documents` (`prod` and `static`), verifying `<script type="mpy">` + `wc-manifest` on the outer shell, Home -> `/documents` SPA navigation, `ThemeToggle` cookie persistence and static reload with zero hydration mismatches, `DocsSearch` client-side filtering, `CodeBlock(copyable=True)` copy button (`RemoteHostPort` clipboard bridge), TOC hash anchor scrolling and `ScrollRestoration` Back navigation, and zero console errors.
  - `e2e/docs/test_examples_hybrid_runtime.py` runs in `docs-fetch` (`static`), verifying the live `/documents/examples/hybrid-runtime` showcase iframe.
- Add a lightweight `docs-pyodide` matrix group (`serving_mode: [static]`, `WEBCOMPY_DOCS_RUNTIME_MODE=pyodide`) running a focused smoke test (`e2e/docs/test_docs_app_pyodide_smoke.py`) to verify that `--runtime-mode pyodide` override (and 1-line rollback) stays healthy across Home, `/documents`, and embedded demo iframes.

### Decision 4: API Reference Cluster Mapping, LLM Budget Compliance, and `AGENTS.md` Size Guardrail

**Choice**:
- **`scripts/generate_api_reference.py`**:
  - Verify all new public exports resolve cleanly into existing clusters without unmapped or ambiguous symbol errors:
    - `webcompy.utils.is_live_client` -> `api_core_app_components.md` (`Exceptions & Utilities`)
    - `webcompy.elements.BoundingClientRect` & `DomNodeRef.get_bounding_client_rect` -> `api_core_elements_routing.md` (`Elements, Control Flow & Head`)
    - `webcompy.worker.inject_worker_peer` & `PeerChannelRequest` -> `api_core_data.md` (`Web Workers`)
    - `webcompy.ports.StoragePort` & `STORAGE_PORT_KEY` (and `ServerStoragePort`) -> `api_server_cli.md` (`Port Interfaces & Server Implementations`)
    - `webcompy_cli.config.WebComPyBuildConfig` (`runtime_mode`) & `webcompy_server.PrebuildManifest` (`runtime_mode`, `mpy_wheel_filename`, `app_worker_script`) -> `api_server_cli.md` (`Server & CLI Configuration`)
    - `webcompy_testing.FakeStoragePort` -> `api_testing.md` (`Test Renderer, ASGI Client & Fake Ports`)
- **`docs_app/llms_preamble.md` Budgets**:
  - Current sizes are `28,236 / 50,000` bytes for `llms.txt` and `198,335 / 300,000` bytes for `llms-small.txt`.
  - Adding `~1.5 KB` of concise hybrid-runtime guidance to `llms_preamble.md`, 2 manifest link lines (`~450 B` in `llms.txt`), and `~4 KB` of `Server & Tooling` flag/config additions keeps `llms.txt` around `~30.5 KB` (`< 50 KB`) and `llms-small.txt` around `~204 KB` (`< 300 KB`).
- **`AGENTS.md` (`<= 24,000` UTF-8 bytes)**:
  - Keep detailed spec mappings (`remote-dom-protocol`, `micropython-renderer`, `StoragePort`, `WorkerAppRenderContext`, `_mpy_renderer`) in `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`, adding only concise spec-path pointers in `AGENTS.md` and verifying `scripts/check-doc-spec-refs.py` passes.

## Risks / Trade-offs

- **[Risk] `tests/test_docs_cli_reference.py` strict per-section flag equality** → **Mitigation**: `test_documented_flags_match_parsers` asserts exact set equality between `--flag` tokens in each `### \`start\``, `### \`generate\``, `### \`prebuild\``, `### \`lock\``, and `## Inspect subcommands` section of `server_cli_reference.md` and `ArgumentParser` options! Document `--runtime-mode` in `start`, `generate`, `prebuild`, and `inspect` (`serve`), and never mention non-existent `--*` long-flag tokens in prose examples inside those sections.
- **[Risk] Production browser edge cases after switching `docs_app` to `micropython-worker`** → **Mitigation**: All 5 existing `docs-*` Playwright groups exercise the entire 84-page / 22-demo site in `micropython-worker` mode before merge, and reverting `docs_app` to `"pyodide"` is a 1-line edit in `docs_app/webcompy_config.py` (continuously verified by `docs-pyodide`).
