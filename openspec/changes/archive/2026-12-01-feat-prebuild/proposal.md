# Proposal

## Why

WebComPy's SSR runtime currently runs `webcompy_cli._build.resolve_build_artifacts()` synchronously inside `webcompy_cli._server.create_asgi_app()` on every server startup, which writes to `.webcompy_modules/` and `webcompy-lock.json`, traverses ancestors for `pyproject.toml`, calls `sys.exit(1)` on environment mismatches, rebuilds compressed browser wheels in RAM, re-hashes runtime/WASM/static/resource files, re-reads custom loading templates per request, and pulls heavy build/dev dependencies (`uvicorn`, `sse-starlette`, `aiofiles`). These costs cause severe cold-start latency and immediate failures on read-only containers and FaaS platforms—including AWS Lambda, Google Cloud Run, and Cloudflare Workers Python (`workerd`/Pyodide), where binary `platform.system() == "Emscripten"` detection currently misidentifies server-side Pyodide as browser PyScript and crashes on `pyscript` imports, thread spawning (`FileResponse` / `asyncio.to_thread`), and event-loop stack switching (`nest_asyncio2`), while applications also lack a unified `prerender` depth model (`none`, `static`, `all`) to combine pre-rendered static HTML with live SSR, RPC, or mounted ASGI APIs.

## What Changes

Introduce a unified build-once, run-anywhere Prebuild mechanism across `webcompy`, `webcompy-server`, and `webcompy-cli` covering dynamic SSR, hybrid static+SSR, and full SSG + live API/RPC deployments:

- **Hybrid Build/Runtime Split**: Move build-time artifact materialization (`prebuild_app`, `python -m webcompy prebuild`) into `webcompy-cli` and place lightweight runtime manifest loading (`PrebuildManifest`, `load_prebuild_manifest`) and ASGI serving (`create_prebuilt_asgi_app`, `StaticRoute`) into `webcompy-server` (adding `starlette` as a runtime dependency of `webcompy-server` without pulling `webcompy-cli`, `uvicorn`, `sse-starlette`, or `aiofiles`).
- **URL-Mirrored Prebuild Layout & CDN Offload**: Materialize artifacts atomically via parent staging into `<prebuilt_dir>/.gitignore` (`*`), `<prebuilt_dir>/prebuild.json`, and `<prebuilt_dir>/public/` (1:1 URL mirror of wheels, local runtime/WASM bundles, `_webcompy-resource/`, rewritten `_webcompy-ui/`, static files, materialized `StaticRoute` outputs, PWA `manifest.webmanifest`/`sw.js`, and prerendered HTML), supporting self-contained serving (`serve_assets=True`) or same-origin CDN / Cloudflare Workers Static Assets offload (`serve_assets=False`), plus `--prebuilt [DIR]` (`WEBCOMPY_PREBUILT_DIR` fallback) on `python -m webcompy start`.
- **Unified `prerender` Depth & Route Overrides**: Add `WebComPyBuildConfig.prebuild_dir` (`".webcompy-build"`), `WebComPyBuildConfig.prerender` (`"none" | "static" | "all"`, defaulting to `"none"`), `--prerender`, and nested-inherited `RouterPage.prerender: bool`, controlling which pages and `404.html` are pre-rendered into `public/`, gating dynamic SSR fallback (`ssr_enabled`), and omitting the HTML catch-all route entirely when `serve_assets=False` and `ssr_enabled=False` (pure API/RPC server alongside static HTML).
- **Cloudflare Workers Python & Emscripten Runtime Compatibility**: Separate `IS_EMSCRIPTEN` (`platform.system() == "Emscripten"`) from `ENVIRONMENT` (`"pyscript"` only when `pyscript` is importable), branch `_run_refresh_sync` and `_resolve_async_callback` on `IS_EMSCRIPTEN` so server-side Pyodide uses `aio_run` drained by `ServerAsyncSchedulerPort`, avoid `FileResponse` / `asyncio.to_thread` when `IS_EMSCRIPTEN` is true, and add `--emit-python <path>` (exporting `PREBUILD: PrebuildManifest` with optional base64 resource embedding) alongside `InMemoryServerResourcePort`, opt-in cached `ServerResourcePort(cache=True)`, and a per-request recording adapter for custom `ResourcePort` implementations.

## Capabilities

### New Capabilities

- `prebuild`: Atomic prebuild artifact generation (`prebuild_app`, `webcompy prebuild`), unified `prerender` depth (`none` / `static` / `all`), `PrebuildManifest` (`prebuild.json` / `--emit-python` `PREBUILD`), O(1) runtime validation, CDN/Static Assets offloading (`serve_assets`), and `create_prebuilt_asgi_app()` serving across CPython and Emscripten runtimes.

### Modified Capabilities

- `browser-api`: Separate `IS_EMSCRIPTEN` from `ENVIRONMENT` (`"pyscript"` only when `pyscript` is importable), distinguishing PyScript browser execution from server-side Emscripten/Pyodide runtimes.
- `async-rendering`: Gate `_run_refresh_sync` and `_resolve_async_callback` Pyodide event-loop handling on `IS_EMSCRIPTEN` rather than `ENVIRONMENT == "pyscript"`, relying on `ServerAsyncSchedulerPort.await_pending()` during server-side Emscripten SSR.
- `architecture`: Extend the dual-environment model and workflow overview to encompass prebuilt FaaS/edge deployment (`webcompy-server`'s `create_prebuilt_asgi_app()` and the `prebuild` CLI workflow) including server-side Emscripten runtimes.
- `router`: Add `RouterPage.prerender: bool` with strict boolean validation in `Router` and outer-to-inner resolution across nested route chains.
- `resource-port`: Add opt-in cross-request byte caching on `ServerResourcePort(cache=True)` (preserving uncached `cache=False` default and per-request `get_recorded_resources()` isolation), `InMemoryServerResourcePort` for embedded prebuild resources, and a per-request recording adapter in `ServerRenderContext` for custom `ResourcePort` instances.
- `cli`: Add `webcompy prebuild` subcommand and `webcompy start --prebuilt [DIR]` / `--no-serve-assets` flags with mutual-exclusion validation, relocate `StaticRoute` to `webcompy_server` (re-exported by `webcompy_cli.config`), and run sync `StaticRoute` handlers without threads under `IS_EMSCRIPTEN`.
- `project-config`: Add `prebuild_dir` (resolved relative to `app_package_path`) and `prerender` fields to `WebComPyBuildConfig`.
- `config-separation`: Reflect the new `WebComPyBuildConfig` fields (`prebuild_dir`, `prerender`) and clarify the three-package boundary keeping `webcompy-server` usable in FaaS runtimes without `webcompy-cli` while keeping browser wheels isolated to `webcompy`.
- `ssg-via-ssr`: Update `resolve_build_artifacts()` ownership so `prebuild_app()` consumes it alongside `create_asgi_app()` (when `prebuilt_dir is None`), share HTML/asset materialization with `generate_static_site()`, and bypass `resolve_build_artifacts()` when loading prebuilt artifacts.
- `asgi-embed`: Support single-call prebuilt ASGI embedding via `create_prebuilt_asgi_app(app, prebuilt, root_app=host)` alongside `create_asgi_app()` + `configure_server_context()`.

## Known Issues Addressed

- **Binary browser detection (`Browser detection is binary (Emscripten vs other) — no partial API availability checks`)**: Partially addressed for non-PyScript Emscripten runtimes by separating `IS_EMSCRIPTEN` (`platform.system() == "Emscripten"`, governing Pyodide WebLoop stack-switching and non-threading behavior) from `ENVIRONMENT == "pyscript"` (`IS_EMSCRIPTEN` plus `pyscript` package presence, governing browser DOM/PyScript runtime access). Fine-grained capability checks for individual Web APIs inside the browser remain unchanged.

## Non-goals

- Supporting cross-origin `asset_base_url` asset offloading in v1 (`serve_assets=False` targets same-origin CDN/proxy routing and Cloudflare Workers Static Assets; cross-origin `BrowserResourcePort` and PWA Service Worker scoping changes are deferred).
- Adding a `--prebuilt` CLI option to `webcompy generate` in v1 (`generate` remains the pure static `dist/` export workflow while sharing internal asset and HTML generation helpers).
- Bundling cloud-vendor-specific port adapters (such as Cloudflare R2 `ResourcePort` or Workers JS `fetch` clients) inside `webcompy-server` in v1; `resource_port=...` and `ServerFetchPort(external_client=...)` provide the integration hooks.
- Re-hashing application `.py` source files or built wheels during FaaS cold starts (prebuild assumes build artifacts and application code are deployed from the same build pipeline so cold-start verification remains O(1)).

## Impact

- **`packages/webcompy/`**: `utils/_environment.py`, `elements/types/_dynamic.py`, `aio/_aio.py`, `router/_pages.py`, `router/_router.py`.
- **`packages/webcompy-server/`**: `pyproject.toml`, `__init__.py`, `_prebuild.py` (new), `_static_route.py` (new), `_asgi.py` (new), `_html.py`, `_context.py`, `ports/_resource.py`.
- **`packages/webcompy-cli/`**: `__init__.py`, `config/_build_config.py`, `config/__init__.py`, `_prebuild.py` (new), `_server.py`, `_generate.py`, `_argparser.py`, `webcompy/__main__.py`.
- **Governance & Documentation**: `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/documents/` (SSR/SSG, ASGI integration, CLI reference), generated API reference (`scripts/generate_api_reference.py`), `docs_app/llms_preamble.md`, `docs_app/_llms.py`.
- **Tests**: Unit tests under `tests/`, browser probes if applicable, and Playwright E2E coverage under `e2e/`.
