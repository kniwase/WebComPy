# Proposal

## Why

Teams using multi-package repositories or `uv` workspaces should be able to implement a Web Worker in its own separate Python package with dedicated source code and an independent `pyproject.toml`, rather than keeping worker modules inside the main application package. Enabling `WorkerBuildConfig.package_path` completes per-worker dependency and entrypoint isolation so external worker packages are validated, locked, bundled, and watched cleanly without exposing worker-only code or dependencies to the main thread.

## What Changes

- Enable `WorkerBuildConfig.package_path: str | Path | None = None` in `webcompy_cli.config` (replacing the fail-fast placeholder) with deterministic resolution relative to `build_config.app_package_path`, automatic package layout discovery (direct package directory, `src/<pkg>`, or flat `<pkg>`), pure-Python validation, ancestor/self-overlap rejection, and package-name collision checks against `"webcompy"` and the main application package name.
- Resolve external worker dependencies from the worker's own `pyproject.toml` (`[project.dependencies]` by default, `[project.optional-dependencies.<group>]` when `dependencies_from` is specified, or explicit `dependencies=[...]` override), automatically filtering `"webcompy"`, the main app package name, and the worker package's own package/distribution name when reading worker `pyproject.toml` metadata, and update `webcompy lock --sync` to inspect each external worker's `pyproject.toml`.
- Bundle external worker package directories into deterministic `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip` archives (even when the worker has zero third-party dependencies) alongside deduplicated worker pure-Python dependencies so main-thread archives retain zero-`micropip` startup without changing `PrebuildManifest` `schema_version = 1` or `<meta name="webcompy-worker-configs">`.
- Extend `resolve_worker_scripts()` with external worker entrypoint path validation and static `ast.parse()` verification (syntax validity, static attribute export checks, and unguarded top-level `run_worker()` call rejection) without importing or executing external worker modules on CPython.
- Extend `webcompy start --dev` (`run_server()`) to add resolved external worker package directories to `uvicorn` `reload_dirs` alongside `app_package_path`.

## Capabilities

### New Capabilities

*(none)*

### Modified Capabilities

- `config-separation`: Enable `WorkerBuildConfig.package_path` with layout resolution, overlap/name-clash validation, and pure-Python checks while preserving package boundaries.
- `dependency-resolver`: Resolve external worker dependencies from the worker package's `pyproject.toml` (with self/main/framework filtering and optional-group or explicit override support).
- `lockfile`: Support locking external worker manifests cleanly (omitting empty worker entries) and comparing against each external worker's `pyproject.toml` during `webcompy lock --sync`.
- `cli`: Bundle external worker packages into `worker_{slug}_deps-*.zip` (including zero-dependency workers), validate external entrypoints via static `ast.parse()` checks without CPython import, and watch external worker directories during `webcompy start --dev`.
- `web-workers`: Execute external worker package entrypoints end-to-end across live SSR, SSG, prebuild, and `standalone=True` deployments with isolated zero-`micropip` main startup.

## Impact

- `packages/webcompy-cli`: `config/_build_config.py`, `_lockfile_sync.py`, `_lock.py`, `_workers.py`, `_build.py`, `_server.py` (with `_wheel_builder.py`, `_prebuild.py`, and `_pwa.py` reusing existing `worker_{slug}_deps-*.zip` and `worker_dep_archives` pipelines without schema changes).
- `packages/webcompy` and `packages/webcompy-server`: No runtime or manifest schema changes required.
- Documentation & tests: Unit tests, Chromium Playwright E2E tests (`prod`, `generate`, `prebuild`, `standalone=True`), auto-generated API reference docs, `docs_app/llms_preamble.md`, `openspec/SPEC_INDEX.md`, and `.agents/skills/webcompy-review/SKILL.md`.

## Known Issues Addressed

None of the tracked known issues in project context are directly modified by this change.

## Non-goals

- Spawning nested `uv` / `pip` subprocesses per worker or resolving arbitrary `[tool.uv.sources]` path/git tables outside the active Python environment (workspace sibling pure-Python packages installed editable in the active environment resolve normally via `LOCAL_PURE_PYTHON`; other dependencies resolve via Pyodide lock or active site-packages).
- Bundling compiled C-extension binaries (`.so`, `.pyd`, `.dylib`) directly inside `package_path` (external worker packages must be pure Python; native/WASM packages are declared via `dependencies` / `pyproject.toml`).
- Supporting MicroPython (`type="mpy"`) runtimes on main or worker threads.
- Writing end-user tutorial guides or interactive matplotlib worker demos in `docs_app/` (deferred to follow-up documentation change, except syncing generated API reference and `llms_preamble.md`).
