# Design

## Context

`WebComPy` enforces a three-package boundary across `webcompy` (browser core), `webcompy-server` (lightweight Starlette runtime with zero `webcompy-cli` dependency), and `webcompy-cli` (build toolchain, dependency resolution, wheel/zip bundling, prebuild, and SSG). Change 1 (`feat-worker-config-merge`) introduced `WebWorker.inherit_config: bool = True`, `<meta name="webcompy-worker-configs">` parsing, and three-layer runtime configuration merging in `BrowserWorkerPort.spawn()`.

On the build side, `resolve_build_artifacts()` computes `use_files_zip = not pyodide_package_names` from `WebComPyBuildConfig.dependencies`, `download_runtime_assets()` only mirrors top-level `pure_python_packages` CDN wheels into local `pyodide/` runtime storage, `PrebuildManifest` (`schema_version = 1`) carries `worker_scripts` without per-worker package metadata, and live SSR routes in `webcompy_cli._server` register `/_webcompy-worker/` under `{base_url}` prefixes while leaving `/_webcompy-app-package/` and `/_webcompy-assets/packages/` unprefixed. For motivation, see [proposal.md](./proposal.md).

## Goals / Non-Goals

**Goals:**
- Provide `WorkerBuildConfig` and `WebComPyBuildConfig.workers` in `webcompy_cli.config` with fail-fast validation and explicit-config conflict warnings.
- Isolate worker dependency classification, lockfile persistence, pure-Python `.zip` bundling, bootstrap `sys.path` wiring, local WASM/CDN asset delivery, HTML `<meta name="webcompy-worker-configs">` output, `PrebuildManifest` persistence, and PWA precaching so main-thread builds preserve zero-`micropip` `.zip` startup whenever main `dependencies` permit.
- Ensure live SSR, prebuilt ASGI, SSG, and `standalone=True` offline execution work uniformly across root and non-root `base_url` deployments.

**Non-Goals:**
- Supporting `WorkerBuildConfig.package_path` external/workspace package discovery and static AST checks (the field exists only as a fail-fast placeholder; full implementation belongs to Change 3 `feat-worker-external-package`).
- Supporting MicroPython (`type="mpy"`) runtimes.
- Authoring end-user worker dependency guides or a new `docs_app/` matplotlib interactive sample (deferred to Change 4 `docs-worker-dependency-isolation`).

## Architecture & Data Flow

```text
  [webcompy_config.py]
    WebComPyBuildConfig(
        dependencies=[...],                       # Main-thread dependencies only
        workers={
            "chart": WorkerBuildConfig(
                dependencies=["numpy", ...],      # Or dependencies_from="..."
            ),
        },
    )
        │
        ▼ resolve_dependencies() / resolve_lockfile()
  [webcompy-lock.json (version = 2)]
    - top-level: main wasm_packages & pure_python_packages
    - optional "workers": { "<name>": { "wasm_packages": ..., "pure_python_packages": ... } }
        │
        ▼ resolve_build_artifacts()
    ├─ Main bundle:
    │    pyodide_package_names empty -> app-*.zip [+ webcompy-*.zip] (zero micropip)
    ├─ Worker bundle ("chart"):
    │    - Worker-specific pure-Python deps -> _webcompy-app-package/worker_chart_deps-0+sha.<hash8>.zip
    │    - Bootstrap script -> _webcompy-worker/chart-<hash8>.py (prepends "./_wc_worker_deps" to sys.path)
    │    - Packages -> ["numpy", ...] (or {base_url}_webcompy-assets/packages/*.whl) + lockFileURL if needed
    │    - Local runtime CDN mirror -> includes worker CDN_PURE_PYTHON wheels in pyodide/
    ├─ PrebuildManifest (schema_version = 1):
    │    worker_scripts, worker_packages, worker_dep_archives (+ wasm_asset_files, lockfile_url)
    └─ PWA build_precache_entries():
         _webcompy-worker/*.py stays precached; worker-only WASM & worker_*_deps.zip gated on precache_runtime
        │
        ▼ generate_html() (webcompy-server)
    ├─ <script type="py" config='{"files": {".../app-*.zip": ...}}'>   (zero packages)
    ├─ <meta name="webcompy-workers" content='{"chart": "<base_url>_webcompy-worker/chart-<hash8>.py"}'>
    └─ <meta name="webcompy-worker-configs" content='{"chart": {"packages": [...], "files": {...}, "lockFileURL": ...}}'>
```

## Decisions

### 1. Declaring Worker Dependencies in `WebComPyBuildConfig.workers` via `WorkerBuildConfig`
Add `WorkerBuildConfig(dependencies: list[str] | None = None, dependencies_from: str | None = None, package_path: str | Path | None = None)` and `WebComPyBuildConfig.workers: dict[str, WorkerBuildConfig] | None = None` in `webcompy_cli.config`.
- **Rationale**: Keeps dependency resolution strictly within `webcompy-cli` (`config-separation`), supports `pyproject.toml` `[project.optional-dependencies.<group>]`, avoids rewriting raw dependency names inside `WebWorker.config` when `wasm_serving="local"` resolves packages to local wheel URLs, and prepares the dataclass shape for Change 3's `package_path`.
- **Validation**: Fail fast with `WebComPyCliException` when both `dependencies` and `dependencies_from` are provided on a `WorkerBuildConfig`, when `package_path is not None` in this change, or when `WebComPyBuildConfig.workers` keys reference workers absent from `app._worker_registry`. Emit a warning in `resolve_build_artifacts()` when a registered worker specifies `"packages"` inside `WebWorker.config` while `wasm_serving="local"` or `standalone=True`.
- **Alternatives rejected**:
  - Declaring `dependencies` directly on `WebWorker` leaks build configuration into `webcompy` core and collides with resolved local URLs in `<meta name="webcompy-worker-configs">`.
  - Dual flat dicts (`worker_dependencies` and `worker_dependencies_from`) become asymmetric once `package_path` is added.

### 2. Backwards-Compatible v2 Lockfile Extension & Bidirectional Validation
Keep `LOCKFILE_VERSION = 2` and add an optional `"workers"` key mapping worker name to `{"wasm_packages": ..., "pure_python_packages": ...}` (omitted completely from `Lockfile.to_dict()` when empty).
- **Bidirectional check in `validate_lockfile()`**: Compare exact normalized package-name sets (`explicit` top-level packages vs main configured dependencies; `set(lockfile.workers.keys())` vs configured worker keys with dependencies; and each worker's `explicit` packages vs that worker's configured dependencies) in addition to `pyscript_version` / `pyodide_version`. Moving `"numpy"` from main to `"workers.chart"` or removing a worker triggers automatic lockfile regeneration instead of leaving stale top-level entries behind.
- **`validate_local_environment()` severity**: Missing worker-only `LOCAL_PURE_PYTHON` raises an error (cannot build the worker archive); missing worker-only `CDN_PURE_PYTHON` logs a warning (SSR workers are no-ops, while `InProcessWorkerPort` tests need the package locally) and allows build/lock to continue.
- **`lock` subcommands**: `export_requirements()`, `sync()`, and `install_requirements()` deduplicate packages across main and worker scopes, with `--sync` checking each worker against its configured `dependencies` or `dependencies_from` optional group.
- **Alternative rejected**: Bumping to `LOCKFILE_VERSION = 3` would unnecessarily invalidate lockfiles of applications without worker dependencies.

### 3. Per-Worker Pure-Python `.zip` Archives & Bootstrap `sys.path` Injection
Build deterministic `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip` archives via `_write_zip_archive` / `_compute_canonical_zip_hash` containing worker pure-Python packages (`LOCAL_PURE_PYTHON`, plus `CDN_PURE_PYTHON` when `serve_all_deps=True`) excluding any top-level package already shipped in the main thread's archive.
- When a worker receives an archive, `generate_worker_bootstrap_source()` injects `sys.path[:0]` for `"./_wc_worker_deps"` alongside `"./_wc_app"` / `"./_wc_deps"` (when main uses split `.zip` mode) before importing the worker entrypoint module and calling `run_worker()`.
- `use_files_zip` continues to depend solely on main-thread `pyodide_package_names`.
- **Alternatives rejected**:
  - Packing worker pure-Python dependencies into the main `app.zip` inflates initial main-thread downloads.
  - Emitting per-worker `.whl` files triggers expensive `micropip` initialization even for pure-Python workers.

### 4. Local WASM Union, Worker `lockFileURL`, and `standalone=True` CDN Mirroring
- **WASM deduplication**: When `wasm_serving="local"`, download the deduplicated union of main and worker `wasm_packages` into `_webcompy-assets/packages/{file_name}` and map each worker's package list to `{base_url}_webcompy-assets/packages/{file_name}`.
- **Worker `lockFileURL` & `PyWorker` `version`**: Even when main uses zero-`micropip` `.zip` mode and `runtime_serving="cdn"`, a worker resolving local WASM wheels receives `lockFileURL` pointing to `PYODIDE_LOCK_URL_TEMPLATE` (via `worker_configs` in `<meta name="webcompy-worker-configs">`), while main's `<script type="py" config>` omits `"lockFileURL"` and `"packages"`. When launching `pyscript.PyWorker`, `BrowserWorkerPort.spawn()` forwards the resolved `"version"` or `"interpreter"` URL via `version=...` so PyScript initializes the worker runtime from local storage in `runtime_serving="local"` and `standalone=True` deployments.
- **Offline CDN pure-Python transitive wheels**: When `runtime_serving="local"`, `_get_cdn_package_files(lockfile)` collects `in_pyodide_cdn=True` entries from both top-level `pure_python_packages` and `workers[*].pure_python_packages` so `download_runtime_assets()` mirrors any WASM transitive CDN pure-Python wheel (such as `cycler`, `pyparsing`, `python-dateutil`) into local `pyodide/` runtime storage alongside `pyodide-lock.json`.

### 5. `webcompy-server` HTML / `PrebuildManifest` Boundary & Non-Root `base_url` Routes
Keep `webcompy-server` free of any `webcompy-cli` dependency:
- `generate_html()` and `_generate_html_impl()` accept optional `worker_packages: Mapping[str, Sequence[str]] | None`, `worker_dep_archives: Mapping[str, str] | None`, and `worker_lockfile_url: str | None`, assembling `<meta name="webcompy-worker-configs">` JSON entries for every worker having packages or a dependency archive (including workers registered with explicit `script=` that lack `<meta name="webcompy-workers">` entries) without adding those fields to main `<script type="py" config>`.
- `PrebuildManifest` (`schema_version = 1`) adds optional `worker_packages: Mapping[str, tuple[str, ...]] = {}` and `worker_dep_archives: Mapping[str, str] = {}` (normalized with empty-omission semantics in `to_dict()` and deterministic `--emit-python` output). `validate_prebuild_manifest()` checks safe single-segment archive filenames (`_is_safe_worker_filename`) and O(1) presence in `public/_webcompy-app-package/`.
- `_build_prebuilt_asset_routes()` adds `manifest.worker_dep_archives.values()` to `allowed_wheels` ONLY — keeping them strictly separate from `manifest.extra_wheel_filenames` so they never appear in main `<link rel="preload">` links or main `py-config`.
- `_server.py` aligns live SSR routes for `/_webcompy-app-package/*`, `/_webcompy-assets/packages/*`, and local runtime assets with `{base_url}` prefixing matching prebuilt ASGI routing.

### 6. PWA `precache="auto"` Filtering
In `build_precache_entries()` (`_pwa.py`), keep `/_webcompy-worker/*.py` bootstrap files in automatic precaching, and exclude `worker_*_deps-*.zip` archives and worker-only local WASM `.whl` files (assets in `wasm_asset_files` absent from main `pyodide_package_names`) whenever `precache_runtime=False`. Enablement of `precache_runtime=True` includes those worker assets in the precache list and summed size warning.

## Risks / Trade-offs

- **[Risk] PyScript `micropip` resolution of transitive `CDN_PURE_PYTHON` deps under `standalone=True`** → `download_runtime_assets()` mirrors `workers[*].pure_python_packages` into local `pyodide/`, and a Chromium Playwright E2E test with external request assertions validates real worker WASM initialization offline.
- **[Risk] Leaking worker dependency `.zip` files into main HTML preload or unpacking** → `BuildArtifacts` and `PrebuildManifest` track `worker_dep_archives` completely separately from `extra_wheel_filenames`, sharing only the ASGI `allowed_wheels` allowlist.
- **[Risk] Non-root `base_url` route mismatch between live SSR and SSG/Prebuild** → Live SSR routes in `_server.py` explicitly register `{base_url}`-prefixed routes alongside `/` routes and Playwright tests exercise non-root `base_url` (`"/sub/"`).

## Migration Plan

1. Non-breaking for existing applications: lockfiles (`version = 2`), `PrebuildManifest` (`schema_version = 1`), and HTML without worker dependencies serialize identically to v0.0.16.
2. Applications moving heavy worker packages out of `WebComPyBuildConfig.dependencies` into `WebComPyBuildConfig.workers` re-run `webcompy lock` (or rely on automatic invalidation via `validate_lockfile()`).
