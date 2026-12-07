# Design

## Context

Change 2 (`feat-web-workers-core`) delivered the `webcompy.worker` runtime (`WebWorker`, `WorkerRegistry`, `WorkerClient`, `WorkerServer`, `run_worker`, `use_worker`), `WorkerPort` abstractions, `BrowserWorkerPort`, and `InProcessWorkerPort`, but deferred all CLI build/packaging/serving integration. Currently, `BrowserWorkerPort.spawn()` requires every `WebWorker` to carry a pre-hosted `script` URL, and any split-mode `.zip` app must hand-wire `sys.path` inside custom bootstrap scripts. See `proposal.md` for motivation and scope boundaries.

## Goals / Non-Goals

**Goals:**
- Allow applications to declare `WebWorker("name", entrypoint="myapp.workers.calc:worker")` once and have `webcompy start [--dev]`, `webcompy generate`, and `webcompy prebuild` automatically validate, generate, serve, materialize, and wire HTML metadata for worker scripts.
- Preserve zero startup/build overhead and zero HTML output diff when an application registers no workers.
- Maintain full compatibility with `wheel_mode="bundled"|"split"`, `.zip` `files` mode vs `.whl` `packages` mode, non-root `base_url`, PWA precaching, Emscripten threadless servers, and `PrebuildManifest` `schema_version = 1`.
- Verify bundled `entrypoint` workers end-to-end in Chromium Playwright across `prod`, `static`, and `prebuild` serving modes.

**Non-Goals:**
- Creating `docs_app` conceptual guides or interactive demos (deferred to Change 4 `docs-web-workers`).
- Separate per-worker lockfiles, wheels, or isolated dependency sets; MicroPython workers; `SharedWorker` support.
- Changing `PrebuildManifest` `schema_version` away from `1`.

## Decisions

### 1. Lazy Discovery, Safe Entrypoint Validation & Deterministic Codegen (`webcompy-cli`)
- **Lazy discovery**: `resolve_build_artifacts()` checks `app._worker_registry` directly (mirroring `app._rpc_registry`) and exits early when `None` or empty, ensuring non-worker apps never initialize `WorkerRegistry` or import `webcompy.worker`.
- **Entrypoint validation without executing worker modules**: An `entrypoint` worker is validated against `^module:attr$` syntax where every dotted segment in `module` and `attr` passes `str.isidentifier()` (preventing code injection into generated bootstrap Python). Rather than importing `module` inside the CPython CLI process (where a worker module might import Pyodide-only packages such as `numpy` compiled for WASM or `js`), the build validates that `<module_path>.py` or `<module_path>/__init__.py` exists on disk when `module` starts with `app_package_path.name` (supporting bundled-dependency module names as well, failing cleanly at import time inside PyWorker if missing). Every registered worker must define either `script` or `entrypoint` (else raise `WebComPyException`). If `script` is already non-empty, codegen is skipped so explicit overrides remain authoritative.
- **Deterministic `{slug}-{hash8}.py` bootstrap**: For each auto-bundled worker, generate UTF-8 Python source whose filename is `{slug}-{sha256[:8]}.py` (safe ASCII slug derived from `worker.name`, deduplicating/rejecting filename collisions):
  1. When `use_files_zip and extra_wheel_filenames` (mirroring `_html.py` lines 878-884), prepend `import sys; sys.path[:0] = [...]` for `["./_wc_app", "./_wc_fw", ...]`.
  2. Import `importlib`, resolve `mod = importlib.import_module(<module>)`, walk dotted `<attr>` segments via `getattr`, validate that `_target` is a `WebWorker`, and call `from webcompy.worker._runtime import run_worker; run_worker(_target)`.
- **Alternative rejected**: Bundling a second Pyodide entrypoint scanner or executing AST/import discovery on user modules during CLI startup. Requiring explicit `WebWorker(..., entrypoint="pkg.mod:attr")` mirrors ASGI/WSGI (`module:attr`) conventions and avoids importing browser-only dependencies on CPython.

### 2. HTML Worker Metadata & `BrowserWorkerPort` Auto-Resolution
- `generate_html(..., worker_scripts: Mapping[str, str] | None = None)` accepts an optional mapping `{worker_name: filename}` (forwarding from `BuildArtifacts.worker_script_map` in `create_asgi_app` and `PrebuildManifest.worker_scripts` in `_build_prebuilt_serving_components`).
- When non-empty, `_generate_html_impl()` appends `_HtmlElement("meta", {"name": "webcompy-workers", "content": json.dumps({name: f"{base_url}_webcompy-worker/{fn}" for name, fn in sorted(...)}, separators=(",", ":"))})` to `meta_elements`. `ServerDOMPort.render_html()` escapes HTML attributes cleanly (`html.escape(..., quote=True)`). When empty or `None`, nothing is emitted.
- Inside `BrowserWorkerPort.spawn(worker)`, resolution follows strict precedence:
  1. Non-empty `worker.script` → use as-is (`window.URL.new(worker.script, location.href).href`).
  2. Empty/`None` `worker.script` → query `self._browser.document.querySelector('meta[name="webcompy-workers"]')`, parse its `content` JSON mapping, look up `worker.name`, and raise an actionable `WebComPyException` if missing or malformed.
- **Alternative rejected**: Injecting `config` overrides inside `BrowserWorkerPort` separately from `<script type="py" config>`. Reusing the page's `<script type="py" config>` fallback (with automatic `files`/`packages`/`interpreter`/`lockFileURL` inheritance already added in Change 2) guarantees main-thread and worker runtimes share identical wheel URLs and local runtime/WASM assets in `standalone`, `local`, `cdn`, `split`, and `bundled` modes.

### 3. Unified Serving, SSG Materialization, Cache Headers & PWA Integration
- `BuildArtifacts` gains:
  - `worker_script_files: dict[str, tuple[bytes, str]] | None = None` (`filename -> (utf8_bytes, "text/x-python; charset=utf-8")`)
  - `worker_script_map: dict[str, str] | None = None` (`worker.name -> filename`)
- `_server.py` registers `/_webcompy-worker/{filename:path}` (and `{base_url_prefix}/_webcompy-worker/{filename:path}` when non-root) when `serve_assets` and `worker_script_files` are present: `Cache-Control: no-cache` in `dev` mode (so `uvicorn` reload rebuilds fresh hashed scripts and invalidates caches cleanly), and `public, max-age=31536000, immutable` in `prod` mode (matching `_webcompy-app-package/` content-hashed archives).
- `_output.py` (`materialize_build_assets`) writes `out_dir / "_webcompy-worker" / filename` only when `artifacts.worker_script_files` is non-empty, keeping zero-worker `dist/` and `public/` trees untouched. Because `precache_entries_for_artifacts()` enumerates `dist_dir.rglob("*")` (excluding `PWA_OUTPUT_NAMES` and runtime assets unless `precache_runtime=True`), materialized `_webcompy-worker/*.py` files are automatically precached for offline PWA support.

### 4. Backward-Compatible `PrebuildManifest` (`schema_version = 1`)
- Add `worker_scripts: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))` to `PrebuildManifest` before the `compare=False` runtime-only fields (`prebuilt_dir`, `embedded_resources`), wrapped as `MappingProxyType(dict(self.worker_scripts))` in `__post_init__`.
- **Schema compatibility**: `from_dict()` reads optional `"worker_scripts"` (defaulting to `{}` when omitted), rejecting non-mapping or invalid filenames (`"/"` / `"\\"` / `".."` / non-`.py`). `to_dict()` omits `"worker_scripts"` when empty so existing `schema_version == 1` manifest golden dicts stay byte-for-byte identical.
- `prebuild_app()` populates `worker_scripts=dict(artifacts.worker_script_map or {})`, writes `public/_webcompy-worker/` via `materialize_build_assets()`, and emits `worker_scripts=...` in `_emit_python_manifest()`.
- `validate_prebuild_manifest(..., serve_assets=True)` checks in O(1) that `public/_webcompy-worker/{filename}` exists for every entry.
- `_build_prebuilt_asset_routes()` registers `/_webcompy-worker/{filename:path}` (and `base_url_stripped` variant) backed by `_file_response(..., media_type="text/x-python; charset=utf-8", headers={"Cache-Control": "public, max-age=31536000, immutable"})`, preserving Emscripten zero-thread compliance.

### 5. Isolated E2E Coverage (`e2e/core/`)
- Add an isolated app package `e2e/core/worker_app/` (`app.py`, `workers.py`) and `e2e/core/worker_config.py` (modeled after `e2e/core/prebuild_app/` / `e2e/core/pwa_app/` so existing core E2E apps retain zero worker overhead) declaring a `WebWorker("math", entrypoint="worker_app.workers:worker")` without manual `script`, exercising unary `Procedure`, zero-copy `Transferable` `bytes`/`bytearray`, `StreamingProcedure`, `batch`, and `notify` from a mounted page across `prod`, `static` (`webcompy generate`), and `prebuild` (`prebuild_app` + `create_prebuilt_asgi_app`).
- Register a dedicated `web-workers` group in `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml`.

## Risks / Trade-offs

- **Worker module calling `run_worker()` at top level** → Mitigation: Document clearly in the `web-workers` spec and generated error/validation guidance that CLI-bundled modules export `WebWorker` only (avoiding double `run_worker()` execution), while standalone `script`-mode modules continue calling `run_worker()`.
- **`sys.path` drift between main thread and worker bootstrap in `split` `.zip` mode** → Mitigation: Extract or share the `files` path calculation between `_html.py` and worker bootstrap codegen so main thread and worker import paths cannot diverge.
- **`generate_static_site(app)` custom module discovery** → Mitigation: `WebComPyBuildConfig` already derives `app_package_path` from the app module; testing programmatic `generate_static_site(app)` alongside `--config` ensures both paths find worker entrypoints accurately.
