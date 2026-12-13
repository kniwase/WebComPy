# Proposal

## Why

Changes 1 through 4 establish live-client environment separation (`is_live_client()`), multi-channel `WorkerServer` DI and `wc_peer_*` P2P `MessageChannel` brokering, the UI IR / JSONL v1 protocol with `WorkerAppRenderContext` (`RemoteDOMPort`, `RemoteHistoryPort`, `RemoteCustomElementPort`, `BrokeredWorkerPort`), and the MicroPython `v1.28+` main-thread renderer (`webcompy._mpy_renderer`). However, developers cannot yet activate this hybrid runtime through project configuration, CLI commands, SSR/SSG/prebuild pipelines, or automated test harnesses:

1. **No Opt-In Configuration or CLI Override**: `WebComPyBuildConfig` (`webcompy_cli.config`) and CLI subcommands (`start`, `generate`, `prebuild`, `inspect serve`) currently only emit main-thread Pyodide (`<script type="py" config="...">`) builds. Developers need a single opt-in `runtime_mode: Literal["pyodide", "micropython-worker"] = "pyodide"` setting (respecting `config-separation` by keeping build/packaging flags out of `WebComPyAppConfig`) that preserves 100% byte-identical behavior when left at `"pyodide"`.
2. **Main-Thread vs. App-Worker Bundle & Preload Separation**: In `runtime_mode="micropython-worker"`, `<script type="mpy">` must boot exclusively from a tiny (`< 20 KB`), zero-user-code `webcompy_mpy-0+sha.{hash8}.zip` archive (with a MicroPython-safe `webcompy/__init__.py` namespace stub so CPython-only `from __future__ import annotations` and `typing` in `webcompy/__init__.py` are never imported on MicroPython) and `<head>` preload hints for `core.js`, `micropython.mjs`, and `micropython.wasm`, while the full application and framework bundle (`{app}-*.zip`/`.whl` plus `v0.0.17` worker dependency archives and WASM packages) loads off the main thread in the Pyodide App Worker (`/_webcompy-worker/_wc_app_worker-{hash8}.py`).
3. **Local Runtime Bundling & Prebuild Persistence**: `webcompy_cli._runtime_downloader` currently excludes `offline/pyscript/micropython/` from `offline_{pyscript_version}.zip`, and `PrebuildManifest` (`schema_version = 1`) does not yet persist `runtime_mode`, `mpy_wheel_filename`, or `app_worker_script` for zero-build `create_prebuilt_asgi_app()` / `--emit-python` deployments.
4. **Dual-Mode Browser & E2E Verification**: Both the in-page browser test harness (`_browser_test_harness.py` / `browser-dualrun`) and the Playwright E2E suite (`e2e/core/`) need opt-in `runtime_mode="micropython-worker"` execution so framework invariants, SSR hydration, routing, and worker RPC are continuously verified across both runtime modes.

## What Changes

- **Opt-In `WebComPyBuildConfig.runtime_mode` & CLI `--runtime-mode` Flag**:
  - Add `runtime_mode: Literal["pyodide", "micropython-worker"] = "pyodide"` to `WebComPyBuildConfig` (`packages/webcompy-cli/src/webcompy_cli/config/_build_config.py`) with `__post_init__` validation raising `WebComPyException` on unsupported values, leaving `WebComPyAppConfig` untouched.
  - Add `--runtime-mode {pyodide,micropython-worker}` to `webcompy start`, `webcompy generate`, `webcompy prebuild`, and `webcompy inspect serve` (forwarding through dev-reload `_DEV_SERVER_ARGS_ENV` and rejecting `--prebuilt --runtime-mode` combinations alongside existing build-override flags).
- **Isolated MicroPython Main-Thread Archive & App Worker Bootstrap (`_wheel_builder.py`, `_workers.py`, `_build.py`)**:
  - Add `make_mpy_renderer_zip(webcompy_package_dir, dest) -> pathlib.Path` in `webcompy_cli._wheel_builder`, emitting deterministic content-hashed `webcompy_mpy-0+sha.{hash8}.zip` containing only a MicroPython-safe `webcompy/__init__.py` stub and `webcompy/_mpy_renderer/*.py`.
  - Add `generate_app_worker_bootstrap_source(...)` in `webcompy_cli._workers` and `run_app_worker(app)` in `webcompy.ports._remote._boot`, emitting deterministic `/_webcompy-worker/_wc_app_worker-{hash8}.py` (`BuildArtifacts.app_worker_script`) when `runtime_mode == "micropython-worker"` without polluting `<meta name="webcompy-workers">`.
  - Reuse `v0.0.17` worker infrastructure (`<meta name="webcompy-worker-configs">`, `worker_packages`, `worker_dep_archives`, `webcompy-lock.json` v2 `"workers"`, local WASM/CDN wheel mirroring, and PWA `precache="auto"` worker-archive deferral) unchanged.
- **Opt-In Local MicroPython Runtime Asset Extraction (`_runtime_downloader.py`, `_lockfile.py`)**:
  - Extend `download_pyscript_bundle()` and `download_runtime_assets()` with `include_micropython: bool = False` (enabled when `runtime_mode == "micropython-worker"`). When `False` (default), `micropython/` remains excluded for 100% backward compatibility; when `True`, `micropython/micropython.mjs` and `micropython/micropython.wasm` are extracted from `offline_{pyscript_version}.zip` (automatically backfilling existing Pyodide-only `.webcompy_modules/` caches), served under `/_webcompy-assets/{PYSCRIPT_VERSION}/micropython/`, and SHA-256-verified in `webcompy-lock.json`.
- **Hybrid HTML Generation & `wc-manifest` Emission (`webcompy_server/_html.py`, `elements/types/_element.py`)**:
  - When `runtime_mode == "pyodide"`, `generate_html()` produces byte-identical output to `v0.0.17`.
  - When `runtime_mode == "micropython-worker"`, `generate_html()`:
    - Emits `<head>` `modulepreload`/`preload` hints targeting `core.js` (plus local `core-*.js` and `mpy-*.js` chunks), `micropython/micropython.mjs`, `micropython/micropython.wasm`, and `_webcompy-app-package/{mpy_wheel_filename}` without preloading `pyodide.asm.wasm` on the critical Phase 1 path.
    - Preserves synchronous pre-paint FOUC prevention (`PrePaintStyle`, theme attributes) and `#webcompy-loading` DOM/CSS while omitting the inline classic JS `_loading_controller_script` (delegated to `webcompy._mpy_renderer` before `reveal_delay_ms`) and installing the 5-line strict-CSP `window.__wcp_js_gate` helper.
    - Extracts explicit `data-wc-state`, `data-wc-bind-*`, `data-wc-local`, and `data-wc-replay` SSR declarations into `<script id="wc-manifest" type="application/json">` alongside `"app_worker"` (`script` URL + Pyodide base `config` used both to spawn the App Worker and as Layer 1 inheritance for `inherit_config=True` Compute Workers when `<script type="py" config>` is absent) and resolved `"loading"` parameters.
    - Adds `"data-wc-id"` to `_WEBCOMPY_INTERNAL_ATTRS` in `webcompy/elements/types/_element.py` so server-stamped `data-wc-id` attributes on `wc-manifest` elements never trigger hydration attribute-mismatch warnings or `removeAttribute` churn.
    - Emits `<script type="mpy" config="...">` booting `webcompy._mpy_renderer.boot.boot_hybrid_main()`.
- **Backward-Compatible `PrebuildManifest` (`schema_version = 1`) & ASGI Prebuilt Serving (`webcompy_server/_prebuild.py`, `_asgi.py`, `webcompy_cli/_prebuild.py`)**:
  - Add `runtime_mode`, `mpy_wheel_filename`, and `app_worker_script` to `PrebuildManifest` (defaulting to `"pyodide"`, `""`, `""` and omitted from `to_dict()` / `--emit-python` when `runtime_mode == "pyodide"`), validate artifact existence in O(1) inside `validate_prebuild_manifest()`, admit `mpy_wheel_filename` and `app_worker_script` to prebuilt asset allowlists, and forward them to `generate_html()`.
- **Dual-Mode Browser Test Harness, Dual-Run & E2E Integration (`_browser_test_harness.py`, `_browser_probes.py`, `browser_runner`, `e2e/core/conftest.py`)**:
  - Support `runtime_mode="micropython-worker"` (`WEBCOMPY_BROWSER_RUNTIME_MODE=micropython-worker` / `--runtime-mode micropython-worker` in `scripts/run-browser-tests.sh` and `scripts/run-e2e-tests.sh`) so both the eligible dual-run unit suite and the Playwright E2E suite (`prod` and `static`) run end-to-end through the real MicroPython main-thread + Pyodide App Worker pipeline.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `app-config`: Add `WebComPyBuildConfig.runtime_mode: Literal["pyodide", "micropython-worker"] = "pyodide"` and `--runtime-mode` CLI override support.
- `config-separation`: Keep `runtime_mode` strictly in `WebComPyBuildConfig` (`webcompy_cli.config`) and serialized deployment metadata in `PrebuildManifest` (`webcompy_server`), preserving `WebComPyAppConfig` purity.
- `project-config`: Support single-line `runtime_mode="micropython-worker"` opt-in in `webcompy_config.py` with CLI `--runtime-mode` override.
- `cli`: Support `--runtime-mode` across `start`, `generate`, `prebuild`, and `inspect serve` (rejecting `--prebuilt --runtime-mode`), package `mpy_wheel_filename` and `app_worker_script`, emit hybrid `<script type="mpy">` + `<script id="wc-manifest">`, and omit the inline JS loading controller in hybrid mode.
- `pyscript-bundle`: Extract, cache, hash-verify, and locally serve `micropython/micropython.mjs` and `micropython/micropython.wasm` when `runtime_mode == "micropython-worker"`, and emit Phase 1 MicroPython `<head>` `modulepreload`/`preload` hints.
- `wheel-builder`: Add `make_mpy_renderer_zip()` producing deterministic single-pass `webcompy_mpy-0+sha.{hash8}.zip` archives isolated from CPython-only modules and user code.
- `prebuild`: Persist, O(1)-validate, emit (`--emit-python`), and serve `runtime_mode`, `mpy_wheel_filename`, and `app_worker_script` backward-compatibly under `PrebuildManifest` (`schema_version = 1`).
- `ssg-via-ssr`: Carry `runtime_mode`, `mpy_wheel_filename`, and `app_worker_script` on `BuildArtifacts` so dev SSR, prod SSR, SSG, and prebuilt servers share identical hybrid outputs.
- `browser-test-harness`: Add opt-in `micropython-worker` harness boot mode bridging `window.__webcompy_test__.run_one` / `evaluate` over `MessageChannel` to a Pyodide App Worker backed by live MicroPython DOM rendering.
- `browser-dualrun`: Support `--runtime-mode micropython-worker` / `WEBCOMPY_BROWSER_RUNTIME_MODE` on dual-run sweeps and record `runtime_mode` in `artifacts/browser-dualrun.json`.
- `e2e-testing`: Add `--runtime-mode` (`pyodide` / `micropython-worker`) support to `e2e/core/` and `scripts/run-e2e-tests.sh` across `prod` and `static` serving modes.

## Impact

- **`packages/webcompy`**: `elements/types/_element.py` (`"data-wc-id"` in `_WEBCOMPY_INTERNAL_ATTRS`), `ports/_remote/_boot.py` (`run_app_worker` Pyodide App Worker bootstrap entrypoint).
- **`packages/webcompy-server`**: `_html.py` (hybrid `<head>` preloads, `wc-manifest`, `window.__wcp_js_gate`, `<script type="mpy">`, JS loading-controller omission), `_prebuild.py` (`PrebuildManifest` optional hybrid fields & O(1) validation), `_asgi.py` (prebuilt allowlists and `generate_html` forwarding).
- **`packages/webcompy-cli`**: `config/_build_config.py`, `_argparser.py`, `_wheel_builder.py`, `_workers.py`, `_runtime_downloader.py`, `_lockfile.py`, `_build.py`, `_server.py`, `_generate.py`, `_prebuild.py`, `_inspect.py`, `_browser_test_harness.py`, `_browser_probes.py`.
- **`packages/webcompy-testing`**: `browser_runner/_runner.py` (worker-mode test runner entrypoint for hybrid harness sessions).
- **`tests/`, `e2e/`, `scripts/`**: Unit tests for config/CLI/HTML/wheel/prebuild/downloader, `e2e/core/conftest.py` + `e2e/core/test_hybrid_runtime.py`, `scripts/run-browser-tests.sh`, `scripts/run-e2e-tests.sh`.

## Known Issues Addressed

- Partially mitigates the `Module-level fallbacks (_app_di_scope, _app_instance) hold only one app reference in browser environment` impact on main-thread UI responsiveness and isolation by running the application inside an isolated Dedicated Web Worker (`WorkerAppRenderContext`) under `runtime_mode="micropython-worker"`.

## Non-goals

- Changing the default `runtime_mode` from `"pyodide"` (hybrid mode is strictly opt-in in this change so existing projects experience zero behavior change).
- Automatic AST compiler extraction of arbitrary Python event handlers into `wc-manifest` Phase 1 rules (`wc-manifest` generation in this change is intentionally scoped to explicit declarative `data-wc-*` attributes plus framework boot/worker metadata).
- Advanced browser peripheral ports (`RemoteCookiePort` write-back, `RemoteStoragePort` cross-tab sync, `RemoteMediaQueryPort` live change events, `ScrollRestoration`, `RemoteTransitionPort`, `RemoteResourcePort` prefetching, bidirectional `CustomElementPort` lifecycle callbacks, and Local-First `FilePort` / `DownloadPort` integration — deferred to Change 6 `feat-hybrid-runtime-advanced-ports`).
- End-user architecture guides, migration tutorials, and docs site pages for hybrid mode (deferred to Change 7 `feat-docs-hybrid-runtime-mode`).
