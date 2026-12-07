# Proposal

## Why

Change 2 (`feat-web-workers-core`) introduced `webcompy.worker`, `BrowserWorkerPort`, `WebComPyApp.workers`, and `use_worker()`, but applications must still hand-author and manually serve standalone worker Python scripts with an explicit `script` URL (and mirror split-`.zip` `sys.path` wiring manually). `webcompy-cli` and `webcompy-server` now need build-time worker bootstrap generation, static/server delivery, HTML script metadata injection, prebuild manifest integration, and end-to-end verification so `WebWorker(name, entrypoint=...)` works seamlessly across dev, prod SSR, SSG, and prebuilt deployments.

## What Changes

- **Worker Bootstrap Script Codegen & `BuildArtifacts` Integration (`webcompy-cli`)**: Inspect `app._worker_registry` lazily during `resolve_build_artifacts()` (preserving zero startup overhead and avoiding importing `webcompy.worker` when no workers are registered). Validate `entrypoint` `<module>:<attr>` identifiers and verify the backing module exists under `app_package_path` without importing browser-only worker modules on CPython, reject registered workers declaring neither `script` nor `entrypoint`, keep explicit `worker.script` precedence without generating a bootstrap file, and emit deterministic content-hashed `{slug}-{hash8}.py` bootstrap scripts reproducing split-`.zip` `sys.path` setup before calling `run_worker(...)`.
- **Dev/Prod Server, Non-Root `base_url`, SSG & PWA Integration**: Extend `BuildArtifacts` with generated worker script payloads and filename mappings. Serve generated scripts from `/_webcompy-worker/{filename}` (and `{base_url_prefix}/_webcompy-worker/{filename}` when non-root) in `create_asgi_app()` (`Content-Type: text/x-python; charset=utf-8`, `Cache-Control: no-cache` in dev and `public, max-age=31536000, immutable` in prod), and write `{out_dir}/_webcompy-worker/{filename}` in `materialize_build_assets()` for both SSG (`generate_static_site`) and `prebuild_app` (making generated scripts automatically eligible for PWA precaching).
- **HTML Worker Metadata & Browser Auto-Resolution (`webcompy-server` / `webcompy`)**: Emit `<meta name="webcompy-workers" content="...">` in `generate_html()` (mapping `worker.name` to `{base_url}_webcompy-worker/{filename}`) only when generated worker scripts exist, leaving HTML unchanged for apps without generated workers. Extend `BrowserWorkerPort.spawn()` to resolve omitted or empty `worker.script` URLs from `<meta name="webcompy-workers">` while preserving explicit `worker.script` precedence and raising `WebComPyException` when unresolved.
- **Prebuild Manifest & Threadless Runtime Serving (`webcompy-server` / `webcompy-cli`)**: Extend `PrebuildManifest` (`schema_version = 1` backward compatible via optional `worker_scripts: Mapping[str, str]` omitted from `to_dict()` when empty), validate generated paths in `from_dict()` and O(1) file presence in `validate_prebuild_manifest()`, emit `worker_scripts` in `--emit-python`, serve `/_webcompy-worker/{filename}` via threadless `_file_response()` in `create_prebuilt_asgi_app()`, and forward `worker_scripts` to `generate_html()`.
- **E2E Verification & API/LLM Documentation Sync**: Add isolated Playwright E2E fixtures (`e2e/core/worker_app/`, `e2e/core/worker_config.py`, `e2e/core/test_web_workers.py`) testing `entrypoint`-bundled workers across `prod`, `static`, and `prebuild` serving modes (`scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml`), plus regenerate/sync API reference, search index, and `docs_app/llms_preamble.md` for updated server/CLI signatures.

## Capabilities

### New Capabilities

(None)

### Modified Capabilities

- `cli`: Generate deterministic content-hashed worker bootstrap scripts from registered `entrypoint` workers, validate entrypoints without executing browser-only modules, serve and materialize `/_webcompy-worker/{filename}` across dev/prod/SSG/PWA, and emit `<meta name="webcompy-workers">` in generated HTML when needed.
- `prebuild`: Persist optional `worker_scripts` on `PrebuildManifest` (`schema_version = 1`), materialize `_webcompy-worker/` in `prebuild_app` and `--emit-python`, check materialized worker scripts in O(1) validation, and serve them via threadless routes in `create_prebuilt_asgi_app()`.
- `web-workers`: Define CLI-bundled `<module>:<attr>` `entrypoint` conventions (exporting `WebWorker` without module-level `run_worker()` execution) and auto-resolution of omitted `worker.script` URLs from HTML worker metadata in `BrowserWorkerPort.spawn()`.
- `ssg-via-ssr`: Extend `BuildArtifacts` so `resolve_build_artifacts()` produces worker script files and metadata consumed uniformly by `create_asgi_app()`, `generate_static_site()`, and `prebuild_app()`.

## Known Issues Addressed

- **Lazy provisioning & zero-worker overhead**: Inspects `app._worker_registry` without triggering lazy `app.workers` creation or importing `webcompy.worker` when no workers are registered.
- **No new module-level globals**: Worker script mappings flow strictly through `BuildArtifacts`, `PrebuildManifest`, generated `<meta name="webcompy-workers">`, and `BrowserWorkerPort.spawn()`.
- **Emscripten/threadless server parity**: Prebuilt worker routes serve files via `_file_response()` so Cloudflare Workers / Emscripten servers never spawn OS threads.
- **Unaddressed known issues**: Element-level reactive granularity, component MD5 IDs, virtual DOM diffing, `BrowserHistoryPort.__del__`, fine-grained Web API probing, and module-level `_app_di_scope`/`_app_instance` remain unchanged.

## Non-goals

- Authoring the `docs_app` Web Workers conceptual guide page, interactive `docs_app/static/_demos/` sample app, and `e2e/docs/` tests (deferred to Change 4, `docs-web-workers`).
- Building separate per-worker wheel/zip bundles or independent per-worker `webcompy-lock.json` files (workers share the application's built archives and lockfile).
- Supporting MicroPython (`type="mpy"`) workers or `SharedWorker` cross-tab coordination.
- Modifying `webcompy init` project scaffolding templates.

## Impact

- `packages/webcompy`: `ports/_browser/_worker.py`.
- `packages/webcompy-server`: `_html.py`, `_prebuild.py`, `_asgi.py`.
- `packages/webcompy-cli`: `_build.py`, new worker codegen helper (`_workers.py` or build module), `_server.py`, `_output.py`, `_prebuild.py`.
- `tests/`, `e2e/core/` (`worker_app/`, `worker_config.py`, `test_web_workers.py`), `scripts/run-e2e-tests.sh`, `.github/workflows/ci.yml`.
- Minimal generated-doc sync: `docs_app/documents/api_server_cli.md`, `docs_app/docs_search_index.py`, and `docs_app/llms_preamble.md` (reviewed for any signature changes).
