# Design

## Context

See `proposal.md` (`Why`) for background. Auditing `webcompy-cli`, `webcompy-server`, `webcompy-testing`, `e2e/`, and `offline_2026.7.3.zip` against `v0.0.17` surfaced six concrete engineering constraints that shape this design:

1. **`webcompy/__init__.py` Cannot Be Imported on MicroPython**: `packages/webcompy/src/webcompy/__init__.py` begins with `from __future__ import annotations`, `import importlib`, and `from typing import TYPE_CHECKING, Any`—all unsupported in MicroPython `v1.28.0`. Therefore, the `<script type="mpy">` main-thread archive MUST NOT be the full `webcompy-*.zip` or `{app}-*.zip` archive; it must be a dedicated `webcompy_mpy-0+sha.{hash8}.zip` (`< 20 KB`) bundling only `webcompy/_mpy_renderer/*.py` under a minimal MicroPython-safe `webcompy/__init__.py` stub (`"""MicroPython main-thread package stub."""\n`).
2. **`offline_2026.7.3.zip` Layout & Cache Upgrade Safety**: `offline_2026.7.3.zip` already contains `offline/pyscript/mpy-BC-zLHrK.js` (`2.8 KB`, already extracted into `pyscript/`) and `offline/pyscript/micropython/{micropython.mjs,micropython.wasm}` (`108 KB` and `446 KB`, currently skipped by `_EXCLUDED_ZIP_NAMES`). Because `pyscript-bundle/spec.md` explicitly excludes `micropython/` in default Pyodide builds—and existing project caches in `.webcompy_modules/runtime-assets/2026.7.3/pyscript/` may have been populated without `micropython/`—`download_pyscript_bundle(..., include_micropython=True)` must keep `micropython/` excluded when `include_micropython=False` and automatically backfill `micropython/` from `offline_{pyscript_version}.zip` if missing when `include_micropython=True`.
3. **Layer-1 Worker Config Inheritance Without `<script type="py" config>`**: In `v0.0.17`, Compute Workers with `inherit_config=True` inherit Layer 1 (`files` or `packages`, local `interpreter`, and `lockFileURL`) from `<script type="py" config>`. In `runtime_mode="micropython-worker"`, `<script type="py" config>` is absent (`<script type="mpy" config>` points to `micropython.mjs` and `webcompy_mpy-*.zip`). Embedding the resolved Pyodide base config in `<script id="wc-manifest" type="application/json">` under `manifest["app_worker"]["config"]` gives `MainThreadWorkerBroker` the exact Pyodide Layer-1 config for both the App Worker and all `inherit_config=True` Compute Workers while keeping `<meta name="webcompy-worker-configs">` compact and identical across modes.
4. **Separate `app_worker_script` vs. User `<meta name="webcompy-workers">`**: Emitting the generated App Worker bootstrap script (`/_webcompy-worker/_wc_app_worker-{hash8}.py`) in `BuildArtifacts.app_worker_script` / `PrebuildManifest.app_worker_script` (and serving it from `/_webcompy-worker/`) while keeping it out of `worker_script_map` prevents an internal `"__app__"` entry from leaking into `<meta name="webcompy-workers">` on zero-worker apps.
5. **Hydration Attribute Parity for `data-wc-id`**: `ElementBase._adopt_node()` (`webcompy/elements/types/_element.py:95-102`) records an `"attribute"` hydration mismatch and calls `removeAttribute()` on any DOM attribute not in `current_attrs` or `_WEBCOMPY_INTERNAL_ATTRS`. Adding `"data-wc-id"` to `_WEBCOMPY_INTERNAL_ATTRS` ensures server-stamped `data-wc-id` attributes on `wc-manifest` elements adopt cleanly with `0` mismatches.
6. **Zero Regression on Default `pyodide` Builds & `PrebuildManifest` `schema_version == 1`**: Existing E2E assertions (such as `e2e/core/conftest.py:312` checking `len(wheel_files) == 2` in `split` mode) and `prebuild.json` schema tests require `runtime_mode="pyodide"` to emit zero extra archives, zero extra manifest keys, and byte-identical HTML.

## Goals / Non-Goals

**Goals:**
- Enable full hybrid runtime deployment (`dev` server, `prod` SSR server, `generate` SSG, `prebuild` + `create_prebuilt_asgi_app()` / `--emit-python`, `standalone=True`, and `PWA`) via a single configuration line `runtime_mode="micropython-worker"` or CLI flag `--runtime-mode micropython-worker`.
- Guarantee 100% backward compatibility and byte-identical build outputs when `runtime_mode="pyodide"` (default).
- Reuse `v0.0.17`'s per-worker dependency archives, external `package_path` AST validation, local WASM/CDN wheel mirroring, and PWA precache deferral without duplicating dependency-resolution pipelines.
- Enable dual-mode execution in both `webcompy_cli._browser_test_harness` (`browser-dualrun`) and `e2e/core/`.

**Non-Goals:**
- Peripheral browser ports (`Storage`, `Cookie` write-back, `MediaQuery` events, `ScrollRestoration`, `Transition`, `Resource` prefetch, bidirectional `CustomElement` callbacks, `FilePort`/`DownloadPort` — Change 6).
- Documentation site guides and tutorials (Change 7).

## Decisions

### 1. Configuration Ownership & CLI Override Plumbing (`config-separation`)
- **Decision**:
  - Add `runtime_mode: Literal["pyodide", "micropython-worker"] = "pyodide"` to `WebComPyBuildConfig` (`webcompy_cli/config/_build_config.py`). Validate in `__post_init__` that `self.runtime_mode in ("pyodide", "micropython-worker")`, raising `WebComPyException` naming valid values otherwise.
  - Add `--runtime-mode` (`choices=["pyodide", "micropython-worker"]`, `default=None`) to `_add_shared_build_args()` in `webcompy_cli/_argparser.py` (shared by `start`, `generate`, and `prebuild`) and to `inspect serve` in `webcompy_cli/_inspect.py`.
  - Include `("--runtime-mode", args.get("runtime_mode") is not None)` in `--prebuilt` incompatibility checks in both `_argparser.py` and `_server.py`, and include `"runtime_mode": args.get("runtime_mode")` in `_DEV_SERVER_ARGS_ENV` reload payloads and `_apply_cli_overrides()`.
- **Rationale**: Preserves strict package-level config separation (`WebComPyAppConfig` has zero build/packaging concerns) while giving developers and CI matrices ergonomic `--runtime-mode` switching on every CLI entrypoint.

### 2. Dual-Archive Packaging: Main-Thread `webcompy_mpy-*.zip` + Worker App Bundle
- **Decision**:
  - **`make_mpy_renderer_zip(webcompy_package_dir: Path, dest: Path) -> Path`** in `webcompy_cli._wheel_builder`:
    - Collects `("webcompy/__init__.py", b'"""MicroPython main-thread package stub."""\n')` plus all `.py` files under `webcompy_package_dir / "_mpy_renderer"` mapped to `webcompy/_mpy_renderer/<name>.py` in sorted POSIX path order.
    - Computes single-pass `_compute_canonical_zip_hash("webcompy_mpy", payload_entries)` and writes deterministic `webcompy_mpy-0+sha.{hash8}.zip` via `_write_zip_archive()`.
  - **App Worker Bootstrap (`run_app_worker` & `generate_app_worker_bootstrap_source`)**:
    - `packages/webcompy/src/webcompy/ports/_remote/_boot.py` exposes `run_app_worker(app: WebComPyApp) -> None`: installs a one-shot `wc_init` listener on the Pyodide worker global (`xworker.onmessage` with `js.self` fallback), receives the transferred control `MessagePort`, wraps it in `MessagePortRemoteTransport`, replies `{"type": "__webcompy_ready__"}`, awaits `{"type": "boot_app", ...}`, constructs `WorkerAppRenderContext(app, transport=transport, boot_payload=msg)`, awaits initial render/hydration + `transport.flush()`, and posts `{"type": "hydrated", "mismatches": ...}` (reporting uncaught boot failures via `{"type": "worker_error", "error": ...}`).
    - `webcompy_cli._workers.generate_app_worker_bootstrap_source(app_package_name, app_var, *, use_files_zip, extra_wheel_filenames, profile)` emits deterministic UTF-8 Python source configuring `sys.path[:0]` (for `.zip` / `split` mode), importing `getattr(importlib.import_module(f"{app_package_name}.app"), app_var)`, and calling `run_app_worker(app)`, saved as `_wc_app_worker-{hash8}.py` in `worker_script_files` and `BuildArtifacts.app_worker_script`.
    - Also reject `worker.name == "__app__"` or generated filename collisions if a user registers a `WebWorker` colliding with `_wc_app_worker-*`.
  - **Zero `pyodide`-Mode Overhead**: `make_mpy_renderer_zip` and `generate_app_worker_bootstrap_source` run **only** when `build_config.runtime_mode == "micropython-worker"`. Meanwhile, the Pyodide App Worker bundle (`wheel_filename` and optional `extra_wheel_filenames`) continues to be built by the exact existing `bundled` / `split` `.zip` or `.whl` pipeline!

### 3. Opt-In Local MicroPython Runtime Assets (`_runtime_downloader.py`, `_lockfile.py`)
- **Decision**:
  - Add `MICROPYTHON_RUNTIME_ASSETS: tuple[str, ...] = ("micropython/micropython.mjs", "micropython/micropython.wasm")`.
  - Update `_should_extract(member_name: str, *, include_micropython: bool = False) -> bool`:
    - When `include_micropython=True`, accept `offline/pyscript/micropython/micropython.mjs` and `offline/pyscript/micropython/micropython.wasm` (preserving their `micropython/<filename>` relative path under `cache_dir`).
    - In `download_pyscript_bundle(pyscript_version, modules_dir, *, include_micropython: bool = False)`, treat the cache as warm only when `has_full_bundle` is `True` AND (`not include_micropython` or both `(cache_dir / rel).is_file()` for `rel` in `MICROPYTHON_RUNTIME_ASSETS`). When `include_micropython=False`, exclude `micropython/*` from the returned dictionary even if already present on disk in a shared cache directory!
  - Thread `include_micropython=(build_config.runtime_mode == "micropython-worker")` through `download_runtime_assets()`, `generate_lockfile()`, and `verify_and_update_runtime_assets()`. Because `"micropython.mjs"` and `"micropython.wasm"` have distinct basenames from Pyodide assets, `lockfile.runtime_assets` records and verifies their SHA-256 hashes cleanly without changing `LOCKFILE_VERSION = 2`.

### 4. Hybrid HTML, `<head>` Preloads, `wc-manifest` & Strict-CSP Gate (`webcompy_server/_html.py`)
- **Decision**:
  - Extend `generate_html()` with keyword-only/defaulted parameters `runtime_mode: Literal["pyodide", "micropython-worker"] = "pyodide"`, `mpy_wheel_filename: str | None = None`, and `app_worker_script: str | None = None`.
  - **`<head>` Preload Links (`_build_runtime_preload_links`)** when `runtime_mode == "micropython-worker"`:
    - `runtime_serving == "local"`: `modulepreload` `{base_runtime_url}/core.js`, all top-level `core-*.js`/`.mjs` and `mpy-*.js`/`.mjs` chunks in `runtime_asset_files`, and `{base_runtime_url}/micropython/micropython.mjs`; `preload` (`as="fetch" crossorigin="anonymous"`) `{base_runtime_url}/micropython/micropython.wasm` and `{base_url}_webcompy-app-package/{mpy_wheel_filename}`.
    - `runtime_serving == "cdn"`: `modulepreload` `{PYSCRIPT_BASE_URL}/core.js`; `preload` (`as="fetch" crossorigin="anonymous"`) `{base_url}_webcompy-app-package/{mpy_wheel_filename}` (without fabricating `{PYSCRIPT_BASE_URL}/micropython/*` URLs, since CDN PyScript resolves MicroPython externally).
    - Pyodide's 12+ MB WASM/stdlib archives and the App Worker's `{app}-*.zip`/`.whl` are **not** preloaded in `<head>`, keeping 100% of initial bandwidth focused on Phase 1 (`< 300 ms`).
  - **Declarative `wc-manifest` Extraction**:
    - Before serializing `app_root` in `runtime_mode == "micropython-worker"`, `_extract_wc_manifest(app_root_node, ...)` walks `ServerDOMPort` element nodes under `app_root` in deterministic preorder:
      - Elements carrying `data-wc-state`, `data-wc-bind-attr`, `data-wc-bind-class`, `data-wc-bind-text`, `data-wc-local`, or `data-wc-replay` receive a deterministic `data-wc-id` (`"wc-1"`, `"wc-2"`, ... if not already set) and contribute normalized entries to `states`, `bindings`, and `listeners`.
      - `"app_worker"` embeds `{"script": f"{base_url}_webcompy-worker/{app_worker_script}", "selector": ctx.config.selector, "config": py_config_dict, "app_var": app_var}` where `py_config_dict` is the exact Pyodide `files`/`packages`/`interpreter`/`lockFileURL` dictionary that `<script type="py" config>` would have used!
      - `"loading"` embeds `{"stages": loading_config["stages"], "timeout_seconds": loading_config["timeout_seconds"], "fade_out_ms": loading_config["fade_out_ms"], "selector": ctx.config.selector, "mode": loading_mode, "interaction": loading_config["interaction"], "messages": resolved_messages}` matching `LoadingController`.
  - **Strict-CSP Gate & `<script type="mpy">` Loader**:
    - In `<body>`, omit `_loading_controller_script`, emit the 5-line `window.__wcp_js_gate` script (try/catch `[true, val, "", ""]` / `[false, null, name, msg]` helper without `eval`), emit `<script type="application/json" id="wc-manifest">...</script>`, and emit `<script type="mpy" config="{mpy_config}">import asyncio\nfrom webcompy._mpy_renderer.boot import boot_hybrid_main\nasyncio.create_task(boot_hybrid_main())\n</script>` where `mpy_config` sets `{"files": {f"{base_url}_webcompy-app-package/{mpy_wheel_filename}": "./*"}}` plus `"interpreter": f"{base_url}{runtime_prefix}/micropython/micropython.mjs"` when `runtime_serving == "local"`.

### 5. Backward-Compatible `PrebuildManifest` (`schema_version = 1`)
- **Decision**:
  - Add `runtime_mode: Literal["pyodide", "micropython-worker"] = "pyodide"`, `mpy_wheel_filename: str = ""`, and `app_worker_script: str = ""` to `PrebuildManifest` (`webcompy_server/_prebuild.py`).
  - `to_dict()` and `_emit_python_manifest()` omit all three fields whenever `self.runtime_mode == "pyodide"` and `not self.mpy_wheel_filename` and `not self.app_worker_script`, keeping `prebuild.json` and `--emit-python` outputs 100% unchanged for existing Pyodide builds.
  - When `runtime_mode == "micropython-worker"`, `from_dict()` and `validate_prebuild_manifest()` validate safe filenames (`_is_safe_worker_archive_filename(mpy_wheel_filename)` and `_is_safe_worker_filename(app_worker_script)`) and verify file presence in `public/_webcompy-app-package/` and `public/_webcompy-worker/` in O(1) when `serve_assets=True`.
  - `_build_prebuilt_asset_routes()` includes `manifest.mpy_wheel_filename` in `allowed_wheels` and `manifest.app_worker_script` in `allowed_workers`, and `_build_prebuilt_serving_components()` forwards `runtime_mode`, `mpy_wheel_filename`, and `app_worker_script` into `partial(generate_html, ...)`.

### 6. Dual-Mode Browser Test Harness, Dual-Run & E2E Architecture
- **Decision**:
  - **Browser Test Harness (`_browser_test_harness.py` & `webcompy_testing.browser_runner`)**:
    - Accept `runtime_mode: Literal["pyodide", "micropython-worker"] | None = None` on `create_harness_app()`, defaulting to `os.environ.get("WEBCOMPY_BROWSER_RUNTIME_MODE", "pyodide")`.
    - When `runtime_mode == "micropython-worker"`:
      1. Pass `include_micropython=True` to `download_runtime_assets()`.
      2. Build `webcompy_mpy-0+harness.zip` in `wheel` mode (or mount `webcompy/_mpy_renderer/*.py` + a virtual `/_webcompy-test/mpy_stub_init.py` -> `./webcompy/__init__.py` in `source` mode).
      3. Serve `/_webcompy-test/worker_runner.py` which calls `webcompy_testing.browser_runner.bootstrap_worker()`.
      4. Render `/testharness` with `<script type="mpy">` booting `webcompy._mpy_renderer`, spawning `/_webcompy-test/worker_runner.py` with the full `py_config`, exposing `window.__webcompy_test__.run_one(test_id)` / `evaluate(code)` as JS `Promise`-returning proxies forwarded over the control `MessagePort` to the Pyodide Worker, and setting `<html data-webcompy-test-ready="1">` once the worker reports ready.
      5. Inside the Pyodide Worker, `run_one()` creates a fresh `WorkerAppRenderContext` bound to a per-test sub-container under `#webcompy-app` over the live MicroPython `RemoteTransport`, awaits pending render tasks and `RemoteDOMPort.flush()`, and returns the standard `{status, duration_ms, exc_type, traceback, stdout, stderr, console_error_delta}` JSON payload.
  - **Dual-Run (`_browser_probes.py` & `scripts/run-browser-tests.sh`)**:
    - `scripts/run-browser-tests.sh` accepts `--runtime-mode {pyodide,micropython-worker}` (exporting `WEBCOMPY_BROWSER_RUNTIME_MODE`), and `write_dualrun_artifact()` records `"runtime_mode"` in `artifacts/browser-dualrun.json`.
  - **E2E Suite (`e2e/core/conftest.py` & `scripts/run-e2e-tests.sh`)**:
    - Add `--runtime-mode` (`choices=["pyodide", "micropython-worker"]`, defaulting to `os.environ.get("WEBCOMPY_E2E_RUNTIME_MODE", "pyodide")`) to `e2e/core/conftest.py` and `scripts/run-e2e-tests.sh`, forwarding `--runtime-mode <mode>` to `webcompy start` (`prod_server`) and `webcompy generate` (`static_site`, `split_static_site`), and add `e2e/core/test_hybrid_runtime.py` verifying SSR Phase 0 -> Phase 1 local UI + Event Replay -> Phase 2 hydration -> reactive updates -> `RouterLink` navigation -> browser `popstate` back/forward -> `use_worker` P2P RPC in real Chromium across both `prod` and `static` modes.

## Risks / Trade-offs

- **[Risk] Switching `runtime_mode` on a project with an existing `.webcompy_modules/` cache or `webcompy-lock.json`** → **Mitigation**: `download_pyscript_bundle(..., include_micropython=True)` checks for `micropython/micropython.mjs` and `micropython/micropython.wasm` specifically and re-extracts `offline_{pyscript_version}.zip` if absent; `verify_and_update_runtime_assets()` updates `lockfile.runtime_assets` cleanly when `runtime_serving == "local"`.
- **[Risk] Tests under `tests/browser/` that directly import `js` and inspect `js.document` in the test body cannot access `js.document` inside a Web Worker** → **Mitigation**: `WEBCOMPY_BROWSER_RUNTIME_MODE` defaults to `"pyodide"` for DOM-direct `tests/browser/` unit probes, while dual-run eligible tests (which forbid top-level `js` imports) and `e2e/core/` (which inspect real DOM via Playwright from outside) run cleanly under `runtime_mode="micropython-worker"`—and tests explicitly needing main-thread `js.document` skip cleanly when `IS_WORKER` is `True`.
