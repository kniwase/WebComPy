# Tasks

## 1. Build Configuration & Worker Dependency Validation (`webcompy-cli.config`)

- [ ] 1.1 Add `WorkerBuildConfig(dependencies, dependencies_from, package_path=None)` and `WebComPyBuildConfig.workers` in `packages/webcompy-cli/src/webcompy_cli/config/_build_config.py`, export `WorkerBuildConfig` from `packages/webcompy-cli/src/webcompy_cli/config/__init__.py`, add fail-fast validation helpers (rejecting mutual `dependencies` + `dependencies_from`, non-`None` `package_path`, and unknown worker keys absent from `app._worker_registry`), and verify with `uv run pytest` unit tests.
- [ ] 1.2 Document `WorkerBuildConfig` and `WebComPyBuildConfig.workers` with Google-style docstrings and verify `python3 scripts/check-docstrings.py` and `python3 scripts/check-browser-imports.py` pass.

## 2. Per-Worker Dependency Classification, Lockfile v2 Schema, & `lock` Commands

- [ ] 2.1 Implement independent per-worker dependency resolution in `_dependency_resolver.py` and `_lockfile_sync.py` (supporting `dependencies` and `dependencies_from` `[project.optional-dependencies.<group>]` against the shared `pyodide-lock-{version}.json` without polluting main `ClassifiedDependency` results) and verify with unit tests covering WASM, CDN pure-Python, and local pure-Python worker packages.
- [ ] 2.2 Extend `packages/webcompy-cli/src/webcompy_cli/_lockfile.py` (`LOCKFILE_VERSION = 2`) with an optional `"workers"` section (omitted when empty), update `validate_lockfile()` for bidirectional set equality across main and worker scopes (detecting additions, removals, and main-vs-worker moves), update `validate_local_environment()` to warn rather than fail on missing worker-only `CDN_PURE_PYTHON` while failing on missing `LOCAL_PURE_PYTHON`, and verify with unit tests.
- [ ] 2.3 Update `export_requirements()`, `sync()`, `install_requirements()` in `_lockfile_sync.py`, and `lock_command()` in `_lock.py` to export, inspect (including worker `dependencies` and `dependencies_from` groups on `--sync`), and install the deduplicated main+worker union, and verify with CLI lock unit tests.

## 3. Worker Archive Bundling, Bootstrap `sys.path`, Local WASM/CDN Assets, & SSR Routes

- [ ] 3.1 Add `make_worker_deps_zip()` in `packages/webcompy-cli/src/webcompy_cli/_wheel_builder.py` to build deterministic content-hashed `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip` archives excluding packages already present in the main bundle, and verify determinism and deduplication with unit tests.
- [ ] 3.2 Update `generate_worker_bootstrap_source()` and `resolve_worker_scripts()` in `packages/webcompy-cli/src/webcompy_cli/_workers.py` to prepend `"./_wc_worker_deps"` to `sys.path[:0]` when a worker has a dependency archive, and verify bootstrap generation with unit tests.
- [ ] 3.3 Update `_runtime_downloader.py` (`_get_cdn_package_files` / `download_runtime_assets`) so `runtime_serving="local"` mirrors worker `CDN_PURE_PYTHON` wheels into local `pyodide/` assets, update `_build.py` (`BuildArtifacts` + `resolve_build_artifacts`) to isolate `use_files_zip` to main dependencies, download the deduplicated main+worker local WASM wheel union, populate `worker_packages` and `worker_dep_archives`, and warn when `WebWorker.config["packages"]` is set under `wasm_serving="local"` or `standalone=True`; verify with unit tests.
- [ ] 3.4 Update `packages/webcompy-cli/src/webcompy_cli/_output.py`, `_generate.py`, and `_server.py` to write worker archives into SSG/SSR outputs and register `{base_url}`-prefixed live SSR routes for `/_webcompy-app-package/*`, `/_webcompy-assets/packages/*`, and local runtime assets alongside `/`, verifying with ASGI `TestClient` tests at `/` and `/sub/`.

## 4. `webcompy-server` HTML Metadata, Prebuild Manifest v1, & PWA Precaching

- [ ] 4.1 Update `generate_html()` and `_generate_html_impl()` in `packages/webcompy-server/src/webcompy_server/_html.py` to accept primitive `worker_packages`, `worker_dep_archives`, and `worker_lockfile_url`, emit `<meta name="webcompy-worker-configs">` (including workers with explicit `script=`), and keep main `<script type="py" config>` and `<link rel="preload">` free of worker payloads; verify with HTML unit tests.
- [ ] 4.2 Extend `PrebuildManifest` (`schema_version = 1`), `validate_prebuild_manifest()`, `_build_prebuilt_asset_routes()`, and `_build_prebuilt_serving_components()` in `packages/webcompy-server/src/webcompy_server/{_prebuild.py,_asgi.py}` and `_emit_python_manifest()` / `prebuild_app()` in `packages/webcompy-cli/src/webcompy_cli/_prebuild.py` to serialize, O(1)-validate, and serve `worker_packages` and `worker_dep_archives` (via `allowed_wheels` ONLY, excluding `extra_wheel_filenames`), and verify with prebuild unit and ASGI tests.
- [ ] 4.3 Update `build_precache_entries()` and `precache_entries_for_artifacts()` in `packages/webcompy-cli/src/webcompy_cli/_pwa.py` to retain `/_webcompy-worker/*.py` under `precache="auto"` while excluding `worker_*_deps-*.zip` and worker-only local WASM `.whl` files unless `precache_runtime=True` (adding them to the runtime size warning when enabled), and verify with PWA unit tests.

## 5. End-to-End Browser Verification (Chromium SSR, SSG, Prebuild, Standalone, & Non-Root Base URL)

- [ ] 5.1 Add Playwright Chromium E2E tests across live `prod` SSR, `generate` SSG, and `prebuild` confirming main-thread startup retains `.zip` zero-`micropip` mode (`"packages"` omitted, `"micropip" not in sys.modules`), worker dependencies are absent from initial page network traffic, and clicking to invoke `use_worker()` loads the isolated worker package and returns results/binary buffers.
- [ ] 5.2 Add Playwright Chromium E2E tests confirming `standalone=True` (`wasm_serving="local"` + `runtime_serving="local"`) with a worker WASM package (exercising transitive `CDN_PURE_PYTHON` resolution) and non-root `base_url="/sub/"` succeeds with zero external CDN network requests, and run the full unit and browser test suites.

## 6. Documentation, Spec Index, Review Skill Sync, & Verification Checks

- [ ] 6.1 Run `python3 scripts/generate_api_reference.py` (or `--check`), review and update `docs_app/documents/api_server_cli.md` and `docs_app/llms_preamble.md` for `WorkerBuildConfig` / `WebComPyBuildConfig.workers`, and verify `python3 scripts/check_llms_docs.py` and `python3 scripts/check-doc-spec-refs.py` pass.
- [ ] 6.2 Update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` so file-to-spec mappings, Current Specs list, and Critical Framework Invariants reflect all modified specs, and verify clean status with tests and OpenSpec validation.

## Workflow follow-up

- Run repository review cycles (`webcompy-review` / `openspec-verify-change`) until no findings remain.
- Sync delta specs to `openspec/specs/` and archive `feat-worker-per-worker-dependencies` once all checks pass.
