# Proposal

## Why

Web Workers that use heavy third-party packages (such as `numpy`, `scipy`, `pandas`, `matplotlib`, or worker-only pure-Python libraries) currently force applications to list those packages in the global `WebComPyBuildConfig.dependencies`. That prevents main-thread zero-`micropip` `.zip` startup (`use_files_zip = not pyodide_package_names`) and downloads worker-only dependencies eagerly on the main thread, so CLI dependency resolution, lockfiles, artifact bundling, server HTML emission, prebuild manifests, and PWA precaching must support per-worker dependency isolation.

## What Changes

- Add `WorkerBuildConfig` (`dependencies`, `dependencies_from`, and reserved `package_path`) and `WebComPyBuildConfig.workers` in `webcompy_cli.config`, with build-time and lock-time validation rejecting mutually exclusive fields, unimplemented `package_path` usage, and unknown worker names, plus warnings when `worker.config["packages"]` is combined with `wasm_serving="local"` or `standalone=True`.
- Extend `webcompy-lock.json` (`version = 2`) with an optional backwards-compatible `"workers"` mapping (`wasm_packages` and `pure_python_packages` per worker, omitted when empty), tighten `validate_lockfile()` to detect removed or moved packages across main and worker scopes, treat missing local installs of worker-only `CDN_PURE_PYTHON` packages as warnings in `validate_local_environment()`, and include main + worker dependency unions in `webcompy lock --export`, `--sync`, and `--install`.
- Classify per-worker dependencies independently using the shared Pyodide lock and update `resolve_build_artifacts()` so main-thread `use_files_zip` depends solely on main-thread `dependencies`, while worker pure-Python dependencies (excluding packages already bundled for the main thread) are packed into deterministic content-hashed `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip` archives and injected onto `sys.path[:0]` inside generated worker bootstrap scripts (`./_wc_worker_deps`).
- Collect the deduplicated union of main and worker WASM wheels for `wasm_serving="local"`, mirror worker CDN pure-Python transitive wheels into local `pyodide/` runtime assets when `runtime_serving="local"`, propagate worker `lockFileURL` when `wasm_serving="local"` and `runtime_serving="cdn"`, and ensure live SSR and prebuilt routes serve package/asset prefixes cleanly under non-root `base_url`.
- Emit `<meta name="webcompy-worker-configs">` from `webcompy-server` HTML generation (including workers with explicit `script=`), extend `PrebuildManifest` (`schema_version = 1`) with optional `worker_packages` and `worker_dep_archives` fields (and `--emit-python`, O(1) validation, and `allowed_wheels` serving without leaking worker archives into main preload/unpack lists), and exclude worker-only WASM wheels and `worker_*_deps-*.zip` archives from `precache="auto"` unless `precache_runtime=True`.

## Capabilities

### New Capabilities

*(none)*

### Modified Capabilities

- `config-separation`: Add `WorkerBuildConfig` and `WebComPyBuildConfig.workers` to `webcompy_cli.config` while preserving physical package boundaries.
- `lockfile`: Extend v2 lockfiles with an optional per-worker dependency map, bidirectional main/worker sync validation, worker-aware local environment checks, and main+worker union handling in `lock` commands.
- `dependency-resolver`: Classify per-worker declared dependencies independently using the shared Pyodide lock.
- `cli`: Keep main-thread builds free of worker dependencies (preserving `.zip` zero-`micropip` startup), bundle per-worker pure-Python `.zip` archives and bootstrap `sys.path` injection, serve local WASM/CDN wheels across workers, warn on unsafe `worker.config["packages"]` local/standalone overlap, support non-root `base_url` asset routes, and emit resolved worker metadata.
- `prebuild`: Extend `PrebuildManifest` (`schema_version = 1`) and `--emit-python` with backwards-compatible `worker_packages` and `worker_dep_archives` fields, O(1) archive validation, and `allowed_wheels` serving isolated from main preloads.
- `pwa`: Keep lightweight `/_webcompy-worker/*.py` scripts precached under `precache="auto"` while deferring worker-only WASM wheels and `worker_*_deps-*.zip` archives unless `precache_runtime=True`.
- `web-workers`: Specify end-to-end delivery of CLI/prebuild-resolved per-worker `files`, `packages`, and `lockFileURL` configurations via `<meta name="webcompy-worker-configs">` into `BrowserWorkerPort.spawn()`.

## Impact

- `packages/webcompy-cli`: `config/_build_config.py`, `config/__init__.py`, `_dependency_resolver.py`, `_lockfile.py`, `_lockfile_sync.py`, `_lock.py`, `_wheel_builder.py`, `_runtime_downloader.py`, `_workers.py`, `_build.py`, `_prebuild.py`, `_output.py`, `_server.py`, `_pwa.py`.
- `packages/webcompy-server`: `_html.py`, `_prebuild.py`, `_asgi.py` (continuing to accept only standard Python/primitive types from callers, with zero dependency on `webcompy_cli`).
- Documentation & tests: Unit tests, Chromium Playwright E2E tests (`prod`, `generate`, `prebuild`, `standalone=True`), `openspec/SPEC_INDEX.md`, API reference/skill docs, `docs_app/llms_preamble.md`, and `check_llms_docs.py`.

## Known Issues Addressed

None of the tracked known issues in project context are directly modified by this change.

## Non-goals

- Implementing `WorkerBuildConfig.package_path` for external or workspace worker packages (the field is added as a reserved placeholder that fails fast when non-`None`; full resolution, bundling, watch mode, and AST checks are deferred to Change 3 `feat-worker-external-package`).
- Supporting MicroPython (`type="mpy"`) on either the main thread or worker threads.
- Adding end-user tutorial guides or interactive matplotlib worker demo applications in `docs_app/` (deferred to Change 4 `docs-worker-dependency-isolation`, except keeping existing API reference summaries accurate).
