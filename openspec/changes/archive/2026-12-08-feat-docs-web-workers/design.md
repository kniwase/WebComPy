# Design: Documentation Guide and Live Showcase Demo for Web Workers (`feat-docs-web-workers`)

## Context

Changes 1–3 established the full `webcompy.worker` stack:
- `webcompy.utils.IS_WORKER` and worker-safe `logging` / `aio_run` (`ENVIRONMENT == "other"`, `IS_EMSCRIPTEN == True`).
- `WebWorker`, `WorkerClient`, `WorkerServer`, `use_worker()`, `run_worker()`, zero-copy binary transferable sidecar framing, `app.workers`, `BrowserWorkerPort`, `ServerWorkerPort`, and `InProcessWorkerPort` (`TestRenderer.worker_port`).
- Automatic `webcompy-cli` / `webcompy-server` bootstrap script codegen (`/_webcompy-worker/{slug}-{hash8}.py`), `<meta name="webcompy-workers">` emission, `BrowserWorkerPort` auto-resolution, `PrebuildManifest.worker_scripts`, PWA precache inclusion, API reference skeletons (`api_core_data.md`, `api_core_app_components.md`, `api_server_cli.md`, `api_testing.md`), and `llms_preamble.md` cheat-sheet updates.

What remains in `docs_app` (see `proposal.md` - Why) is user-facing conceptual documentation, an interactive live showcase app running inside the isolated `docs_app/static/_demos/standard.html` shell, updated Server & Tooling guides (`server_testing.md`, `server_cli_reference.md`, `server_serving_modes.md`), regenerated search metadata, and docs E2E regression tests.

## Goals / Non-Goals

**Goals:**
- Author `/documents/advanced/web-workers` in `Advanced Usage` (`group: "Rendering & Performance"`, directly after `pwa`) following the shared Advanced guide template and linking reciprocally with RPC, Server & Tooling, and the new Examples page.
- Author `/documents/examples/web-workers` backed by a real non-COI Pyodide `PyWorker` demo under `docs_app/static/_demos/web_workers/` inside `standard.html` while keeping `docs_app` host pages completely free of worker registrations and `<meta name="webcompy-workers">`.
- Keep all showcase interactions testable under both CPython (`TestRenderer` + `InProcessWorkerPort` in `tests/test_docs_demos.py`) and real headless Chromium (`e2e/docs/test_examples_web_workers.py`) in both light and dark modes.
- Keep `docs_search_index.py`, `docs_app/llms_preamble.md`, `tests/test_docs_*`, `scripts/run-e2e-tests.sh`, and `.github/workflows/ci.yml` synchronized.

**Non-Goals:**
- Modifying any runtime, CLI, server, or testing Python code under `packages/*/src/`.
- Registering `web_workers` on `docs_app/app.py` (which would cause `docs_app` builds to emit `<meta name="webcompy-workers">` and `/_webcompy-worker/*.py` across unrelated documentation pages).
- Introducing new CLI flags or editing generated `docs/` output.

## Decisions

### 1. Sidebar Placement: `Advanced Usage` -> `Rendering & Performance` (after `pwa`)
- **Choice**: Place `web-workers` in `DOCS_SECTIONS` under `Advanced Usage` with `"group": "Rendering & Performance"` right after `/documents/advanced/pwa`.
- **Rationale**: Matches mainstream web framework documentation (Angular's background-processing Web Workers alongside Service Workers/PWAs, MDN's Performance/Async JS categorization) and keeps `Advanced Usage` groups cohesive (`pwa` covers Service Workers; `web-workers` covers Dedicated Background Workers), while reciprocal links directly bridge to `/documents/advanced/rpc-contracts`, `/documents/server/serving-modes`, and `/documents/server/testing`.
- **Alternatives considered**: Placing inside `Realtime & RPC` (ties tightly to RPC contracts, but Web Workers solve client CPU offloading rather than network streaming) or `Architecture & Integration` (more abstract). Reciprocal links give discoverability from both directions.

### 2. Zero-Overhead Demo Isolation inside `standard.html` Using Explicit `script=` + Config Inheritance
- **Choice**: Whitelist `"web_workers": []` in `docs_app/static/_demos/standard.html`, place `app.py` and `worker.py` in `docs_app/static/_demos/web_workers/`, and construct `WebWorker("compute", script="/_demos/web_workers/worker.py")` inside `app.py` (leaving `config=None`).
- **Rationale**:
  - `docs_app` compiles a `.zip` framework archive (`wheel_mode="split"`), which `standard.html` inspects in `window.parent.document` and passes to `<script id="demo-script" type="py" src="/_demos/web_workers/app.py" config=...>` using `files: { [wheel]: "./*" }` plus local `interpreter` and `lockFileURL` when `runtime_serving="local"`.
  - When `app = WebComPyApp(root_component=WebWorkersDemo)` registers `app.workers.register(WebWorker("compute", script="/_demos/web_workers/worker.py"))` and a component invokes `use_worker(...)` inside the iframe, `BrowserWorkerPort._normalize_worker_config()` automatically reads `<script type="py" config>` in the iframe document, converts `/_webcompy-*` relative URLs into same-origin absolute URLs, defaults `sync_main_only=True` and `experimental_create_proxy="auto"`, and spawns `PyWorker("/_demos/web_workers/worker.py")` reusing the cached `webcompy-*.zip` and local Pyodide assets with zero CDN fetches or CORS issues.
  - Because `docs_app/app.py` registers zero workers, `docs_app`'s lazy `app._worker_registry` check adds zero build artifacts, zero `<meta name="webcompy-workers">` elements, and zero startup cost on regular documentation pages.
  - Meanwhile, the conceptual guide (`/documents/advanced/web-workers`) and the example's `"Production CLI entrypoint wiring"` section clearly teach `WebWorker("compute", entrypoint="my_app.workers:worker")` as the standard application pattern where `webcompy-cli` generates `/_webcompy-worker/{slug}-{hash8}.py` automatically, and show explicit `script=` as the escape hatch used by standalone/static demos like `standard.html`.
- **Worker bootstrap detail inside `.zip` `files` mode**:
  - Because `worker.py` is served directly from `/_demos/web_workers/worker.py` rather than generated by `webcompy_cli._workers`, `worker.py` adds:
    ```python
    import sys
    if "." not in sys.path:
        sys.path.insert(0, ".")
    ```
    before importing `webcompy.*` so the unpacked `./*` framework `.zip` is always resolvable on `sys.path` inside Pyodide `PyWorker`.

### 3. Single-App Dual Compatibility for Browser PyWorker and CPython `TestRenderer`
- **Choice**: Keep the showcase worker handlers in `docs_app/static/_demos/web_workers/worker.py` (guarding startup with `if IS_WORKER: run_worker(compute_worker)`), and declare identical, self-contained dataclasses and `Procedure` / `StreamingProcedure` contracts in both `app.py` and `worker.py`.
- **Rationale**:
  - `demo-iframe-isolation` forbids mapping extra demo `.py` files via PyScript `files` in `standard.html`, and `app.py` is loaded as a single file via `<script type="py" src="/_demos/web_workers/app.py">`. Self-contained contracts in each file guarantee `app.py` executes stand-alone with `files: { [fw_zip]: "./*" }` and zero sibling imports over HTTP, just like `helloworld` and `rpc_middleware_mock`. Contracts match by method name and dataclass shape, so duplicated declarations interoperate over the worker channel.
  - Under CPython unit tests (`tests/test_docs_demos.py`), the existing `docs_app` `sys.path` fixture lets tests import `static._demos.web_workers.worker.compute_worker` cleanly (`IS_WORKER` is `False`, so `run_worker()` is not entered), register it on `TestRenderer`'s `InProcessWorkerPort` via `worker_port.register(...)`, and drive every UI interaction via `TestRenderer.render(WebWorkersDemo)`.
- **Example page label**: The Examples entry uses the label/title `Web Worker Showcase` so it stays distinguishable from the `Web Workers` Advanced guide in Prev/Next links and site search.
- **Demo Capabilities Showcased (fast, deterministic, offline-safe)**:
  1. **Unary CPU offload (`compute.primes`)**: Counts prime numbers up to a user-selected limit (`50_000` / `150_000` / `400_000`) on the worker thread and returns `{limit, count, largest, duration_ms}` via a typed `Procedure`.
  2. **Streaming progress & cancellation (`compute.stream_steps`)**: Streams deterministic incremental steps (`StepParams` -> `StepChunk`) with `STREAM_DELAY_MS = 250` (250 ms per step) via `StreamingProcedure`, with an active `"Cancel stream"` button exercising stream cancellation (`RpcStream.close()`) and clean status updates.
  3. **Zero-copy binary transferable (`compute.xor_mask`)**: Packs sample byte payload `bytes` using typed transferable sidecar framing (`@dataclass` with `payload: bytes` + `mask: int`), transforms bytes inside the worker without base64 serialization, and displays transferred byte count and a hex prefix preview.
  4. **Main-thread responsiveness check**: A local UI counter button (`+1 on main thread`) alongside worker actions lets users and Playwright verify the main thread stays interactive.
- **Theme Token Parity**: All styles in `WebWorkersDemo.scoped_style` use `--color-bg-card`, `--color-bg-elevated`, `--color-fg`, `--color-fg-muted`, `--color-border`, `--color-link`, `--color-accent`, `--color-on-accent`, meeting WCAG AA `>= 4.5:1` contrast in both light and dark modes (verified in E2E).

### 4. Documentation Cross-Linking, API Reference & LLM Endpoints
- `docs_app/_llms.py` dynamically inspects `examples_page_template(..., demo_app="web_workers")` and inlines `docs_app/static/_demos/web_workers/app.py` under `## Complete demo source`. Because `worker.py` is a companion worker script, `example_web_workers.md` also includes the complete `worker.py` source inline alongside an explanation of production `entrypoint=` wiring so both human readers and LLM consumers see the full round-trip.
- Add reciprocal link pairs to `tests/test_docs_links.py`:
  - `web_workers.md` <-> `rpc_contracts.md`
  - `web_workers.md` <-> `server_testing.md`
  - `web_workers.md` <-> `server_serving_modes.md`
  - `web_workers.md` <-> `example_web_workers.md`
  - `pwa.md` <-> `web_workers.md`
- Update `tests/test_docs_llms.py` expected counts (`79 -> 81` pages, `19 -> 20` demos, `3 + 81` routes) and `tests/test_docs_manifest.py` ordering (`Rendering & Performance` ending at `web-workers`, `Examples` ending at `web-workers`).

### 5. Docs E2E Coverage & Matrix Distribution
- Add `e2e/docs/test_web_workers.py` to `docs-documents` (runs `prod` + `static` in CI) covering `/documents/advanced/web-workers` rendering, group header order (`Realtime & RPC`, `Rendering & Performance`, `Architecture & Integration`), Prev/Next links (`Progressive Web App` / `Dependency Injection Deep Dive`), TOC links, and zero console errors.
- Add `e2e/docs/test_examples_web_workers.py` to `docs-fetch` (runs `static` in CI alongside `test_examples_rpc_middleware.py`) verifying real browser `PyWorker` execution inside `iframe` (`_wait_for_demo_iframe(page, "web_workers")`) for Unary, Streaming + cancel, and transferable binary transfer with zero console errors or Python tracebacks.

## Risks / Trade-offs

- **PyScript worker boot latency inside nested iframe on CI**: Spawning a `PyWorker` inside an already-hydrated iframe initializes a second Pyodide worker isolate on first click -> Keep worker payloads minimal (using shared framework `.zip` and already-cached local Pyodide runtime assets) and use explicit Playwright expectation timeouts (`timeout=60000`) on first worker result in `test_examples_web_workers.py` so slow CI runners don't flake.
- **`server_cli_reference.md` parser-flag enforcement (`tests/test_docs_cli_reference.py`)**: Regex scans every `--[a-z][a-z0-9-]*` token and fails if any token isn't an `ArgumentParser` flag -> Keep worker artifact notes in prose without inventing any pseudo-flags (e.g., refer to `/_webcompy-worker/` directory paths and options already listed like `--wheel-mode`), and verify immediately with `pytest tests/test_docs_cli_reference.py`.
- **`docs_search_index.py` formatting drift**: `generate_docs_search_index.py` outputs unformatted `pprint` while `--check` compares against `ruff format` output -> Always run `uv run ruff format docs_app/docs_search_index.py` right after regeneration and confirm `--check`.
