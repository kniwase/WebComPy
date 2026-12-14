---
title: Serving Modes
description: Understand dependency classification, CDN vs local runtime/WASM serving, standalone builds, bundled vs split wheel modes, and offline deployments.
---

# Serving Modes

Every WebComPy deployment delivers three distinct runtime layers to the browser: the PyScript/Pyodide JavaScript and WebAssembly runtime, third-party Python dependencies (pure-Python or WASM-compiled), and your application plus `webcompy` core wheels.

Use `WebComPyBuildConfig` fields (or matching `start` / `generate` / `prebuild` CLI flags) to trade CDN caching speed during open-internet deployments against full self-hosting for firewalled, air-gapped, or offline environments, and pair with `webcompy prebuild` + `create_prebuilt_asgi_app()` when deploying to read-only containers or serverless runtimes.

## Dependency classification

When generating `webcompy-lock.json`, WebComPy inspects your declared dependencies against the pinned Pyodide package lock (`pyscript_version` / `pyodide_version`) and assigns each package to one of three mutually exclusive `PackageKind` categories:

| `PackageKind` | How it is detected | How it ships to the browser |
|---|---|---|
| `WASM` | Listed in the Pyodide lock with a `wasm32` wheel filename (for example `numpy`) | Loaded by Pyodide as a WASM wheel (from Pyodide CDN or `/_webcompy-assets/packages/`) |
| `CDN_PURE_PYTHON` | Listed in the Pyodide lock without `wasm32` (for example `packaging` or `httpx`) | Extracted and bundled into the app wheel when `serve_all_deps=True`, or loaded from CDN when `False` |
| `LOCAL_PURE_PYTHON` | Not in the Pyodide lock and contains no `.so`, `.pyd`, or `.dylib` native extensions | Always bundled from your local Python environment into the app wheel |

If an explicit dependency is missing from both the Pyodide lock and the local environment — or exists locally with compiled `.so` / `.pyd` / `.dylib` extensions and no Pyodide WASM build — lock resolution fails with an actionable error before any server starts or static site builds. Transitive dependencies are walked recursively across both the Pyodide lock and local package metadata.

## Runtime, WASM, and dependency serving matrix

Four options on `WebComPyBuildConfig` (all overridable on `python -m webcompy start` and `generate`) govern where browser assets load from:

| Option | Default | Effect |
|---|---|---|
| `runtime_serving` | `"cdn"` (or `"local"` under `standalone=True`) | `"cdn"` loads PyScript CSS/JS and Pyodide core from external CDN; `"local"` downloads, verifies, and serves them under `/_webcompy-assets/{pyscript_version}/` |
| `wasm_serving` | `"cdn"` (or `"local"` under `standalone=True`) | `"cdn"` fetches `WASM` wheels and `pyodide-lock.json` from CDN; `"local"` serves downloaded WASM wheels from `/_webcompy-assets/packages/` |
| `serve_all_deps` | `True` | `True` downloads, SHA-256 checks, and bundles `CDN_PURE_PYTHON` packages into the app wheel; `False` delegates them to `py-config.packages` on CDN |
| `standalone` | `False` | Convenience switch: forces `serve_all_deps=True` and sets any unset `wasm_serving` or `runtime_serving` field to `"local"` |

Explicitly passing `wasm_serving="cdn"` or `runtime_serving="cdn"` alongside `standalone=True` honors the explicit field override while keeping `serve_all_deps=True` (passing `standalone=True` with `serve_all_deps=False` forces `serve_all_deps=True` with a warning on `stderr`).

Common deployment profiles:

| Scenario | Recommended settings | External network requests at browser boot? |
|---|---|---|
| Standard web deploy (fast small app wheel, CDN runtime) | `standalone=False`, `runtime_serving="cdn"`, `wasm_serving="cdn"`, `serve_all_deps=True` | Yes (PyScript CDN + Pyodide WASM wheels if any) |
| Minimal app wheel (rely on Pyodide CDN for pure-Python deps) | `serve_all_deps=False` (`--no-serve-all-deps`) | Yes (PyScript CDN + Pyodide CDN pure-Python & WASM) |
| Full self-hosted / zero-CDN deploy | `standalone=True` (`--standalone`) | **No** (all HTML, runtime, WASM, UI CSS, and wheels served from same origin) |

In production mode (`mode="prod"`), locally served runtime assets carry `Cache-Control: public, max-age=31536000, immutable` keyed under the pinned `pyscript_version` prefix (`/_webcompy-assets/{pyscript_version}/`). Locally served WASM wheels (`/_webcompy-assets/packages/`) and content-hashed browser archives (`/_webcompy-app-package/`) also emit `Cache-Control: public, max-age=31536000, immutable` in production mode, while framework UI stylesheets (`/_webcompy-ui/`) and static files receive deterministic `?v=<hash>` cache-busting query parameters in production SSR and SSG HTML (and inside `/_webcompy-ui/index.css`'s `@import` rules).

To eliminate sequential runtime fetch waterfalls at startup, `generate_html()` automatically injects `<head>` preload hints ahead of PyScript initialization:
- When `runtime_serving="local"`, it emits `<link rel="modulepreload">` for `core.js`, any hashed `core-*.js` runtime entry chunks, `pyodide/pyodide.mjs`, and `pyodide/pyodide.asm.mjs` (or `<link rel="preload" as="script">` for `pyodide/pyodide.asm.js` on Pyodide below `0.30`), plus `<link rel="preload" as="fetch" crossorigin="anonymous">` for `pyodide/pyodide.asm.wasm`, `pyodide/python_stdlib.zip`, and each `/_webcompy-app-package/*` archive.
- When `runtime_serving="cdn"`, it emits `<link rel="modulepreload">` for `https://pyscript.net/releases/{pyscript_version}/core.js` alongside `<link rel="preload" as="fetch" crossorigin="anonymous">` hints for each `/_webcompy-app-package/*` archive.

## Package delivery: zero-`micropip` `.zip` `files` mode vs `.whl` wheels

When all browser dependencies are pure Python and bundled (so no external CDN/WASM packages remain in `pyodide_package_names`), WebComPy skips `micropip` initialization entirely by emitting deterministic content-hashed `.zip` archives (`0+sha.<hash8>.zip` without `.dist-info/`) and configuring PyScript's `files` mapping directly. Whenever external `WASM` or unbundled `CDN_PURE_PYTHON` packages are required, WebComPy emits PEP 427 `.whl` wheels via `py-config.packages` instead.

Set `wheel_mode` on `WebComPyBuildConfig` (or `--wheel-mode bundled|split`) to control how archives are emitted under `/_webcompy-app-package/`:

| Mode | Emitted archives | Trade-offs |
|---|---|---|
| `"bundled"` (default) | Single `<app>.zip` (extracted to `./*` via `files`) or `<app>.whl` containing your app, `webcompy` core, and bundled pure-Python dependencies | Single archive HTTP request at startup; any app code edit rebuilds and invalidates the full archive |
| `"split"` | Separate framework `webcompy-<version>.zip` / `.whl` (`extra_wheel_filenames`, extracted to `./_wc_fw/*`) and lighter `<app>.zip` / `.whl` (extracted to `./_wc_app/*` with `sys.path[:0]` bootstrap) | Better caching when application code changes more often than `webcompy`; during `webcompy start --dev`, the framework archive uses `Cache-Control: max-age=86400, must-revalidate` while the app archive uses `Cache-Control: no-cache` |

Static generation (`webcompy generate`) copies every `.zip` or `.whl` archive produced by either mode into `dist/_webcompy-app-package/`. Build-once prebuilding (`webcompy prebuild`) produces the same layout inside `<prebuilt_dir>/public/_webcompy-app-package/`. Only `webcompy` core and bundled browser dependencies enter browser archives — `webcompy-server`, `webcompy-cli`, and `webcompy-testing` remain server-only.

## Web Worker bootstrap scripts

Apps that register a [Web Worker](/documents/advanced/web-workers) with `entrypoint="<module>:<attr>"` get one generated bootstrap script per worker, named `{slug}-{hash8}.py` after the worker name and a content hash. Each script configures `sys.path` when packaged as a `.zip` archive (for the layout of the current `wheel_mode`), imports the entrypoint module, and calls `run_worker(...)`. Rendered pages list the script URLs in `<meta name="webcompy-workers">`, so the browser never needs a hard-coded worker URL.

| Mode | Where `_webcompy-worker/` scripts come from |
|---|---|
| `webcompy start` (dev and production) | Generated in memory at startup and served at `/_webcompy-worker/` (also under `base_url`) as `text/x-python` |
| `webcompy generate` | Written to `dist/_webcompy-worker/`; with PWA `precache="auto"` they are precached like other build output |
| `webcompy prebuild` | Written to `<prebuilt_dir>/public/_webcompy-worker/` and recorded in `PrebuildManifest.worker_scripts`; `create_prebuilt_asgi_app()` serves only the listed files with `Cache-Control: public, max-age=31536000, immutable` |

### Per-worker dependency archives

Workers listed in `WebComPyBuildConfig.workers` (see [`WorkerBuildConfig`](/documents/server/project-configuration#workerbuildconfig)) keep their third-party packages out of the main bundle:

- Pure-Python packages that are not in the Pyodide lock, plus any external `package_path` code of a worker, are always bundled into `_webcompy-app-package/worker_{slug}_deps-0+sha.<hash8>.zip`. Pyodide-CDN pure-Python packages are bundled too with `serve_all_deps=True` (the default); with `serve_all_deps=False` they are loaded from the Pyodide CDN through the worker's `packages` list. The worker maps the archive with PyScript `files` and extracts it into `./_wc_worker_deps/*`. The main page never preloads it.
- The per-worker PyScript configuration (`packages`, archive `files`, `lockFileURL`) is delivered in `<meta name="webcompy-worker-configs">`. `BrowserWorkerPort.spawn()` merges it with the page configuration and forwards a resolved runtime to `PyWorker`.
- The main thread keeps its zero-`micropip` `.zip` startup, and the archive and worker-only WASM packages are downloaded only when `use_worker()` first spawns the worker.
- `webcompy prebuild` records the generated archive names in `PrebuildManifest.worker_dep_archives` and each worker's packages in `PrebuildManifest.worker_packages`; `create_prebuilt_asgi_app()` serves only those files.
- With `standalone=True` (or local `wasm_serving` and `runtime_serving`), worker WASM packages and the transitive pure-Python wheels that would otherwise come from the Pyodide CDN are mirrored locally, so a worker spawns without any request to an external origin, including under a non-root `base_url`.

Workers declared with an explicit `script=` URL are not generated; serve that file yourself. Apps without registered workers emit neither the metadata tag nor the `_webcompy-worker/` directory.

## Hybrid Runtime artifacts (`runtime_mode="micropython-worker"`, experimental)

When the experimental `WebComPyBuildConfig.runtime_mode="micropython-worker"` (or `--runtime-mode micropython-worker`) is active, WebComPy emits a small main-thread MicroPython payload alongside the Dedicated Pyodide App Worker (see [Hybrid Runtime Mode](/documents/advanced/hybrid-runtime)):

| Artifact | Location | Purpose |
|---|---|---|
| MicroPython renderer archive | `/_webcompy-app-package/webcompy_mpy-*.zip` | Minimal `< 20 KB` main-thread UI IR patcher, Phase 1 `wc-manifest` runtime, and `MessageChannel` broker |
| App Worker bootstrap | `/_webcompy-worker/_wc_app_worker-*.py` | Generated Dedicated Pyodide Worker entrypoint calling `run_app_worker(app)` |
| Local MicroPython runtime | `/_webcompy-assets/{pyscript_version}/micropython/{micropython.mjs,micropython.wasm}` | Bundled automatically when `runtime_serving="local"` (including `standalone=True`) |

Phase 1 `<head>` preload hints prioritize `core.js`, `micropython/micropython.mjs`, `micropython/micropython.wasm`, and `webcompy_mpy-*.zip` so the main thread reaches Phase 1 interactivity before Pyodide downloads inside the worker. Static hosts should configure `Cache-Control: public, max-age=31536000, immutable` for `/_webcompy-worker/*` alongside `/_webcompy-assets/*` and `/_webcompy-app-package/*`.

## Prebuilt deployment & edge asset offload

Running `python -m webcompy prebuild` writes three things cleanly:

- `<prebuilt_dir>/.gitignore` (`*`) so build outputs stay untracked without editing project-root ignore rules.
- `<prebuilt_dir>/public/` mirroring URL paths 1:1 (`_webcompy-app-package/`, rewritten `_webcompy-ui/`, `_webcompy-resource/`, generated `_webcompy-worker/` scripts, copied static files, materialized `StaticRoute`s, pre-rendered HTML pages, and optional PWA outputs).
- `<prebuilt_dir>/prebuild.json` (`PrebuildManifest`) recording asset hashes, `resource_version`, resolved `loading_template_html`, `prerender` decisions, `ssr_enabled`, `worker_scripts`, `runtime_mode`, `mpy_wheel_filename`, and `app_worker_script`.

At startup, `create_prebuilt_asgi_app()` from `webcompy_server` (without importing `webcompy_cli`, `uvicorn`, `sse-starlette`, or `aiofiles`) validates `prebuild.json` in `O(1)` time without writing `.webcompy_modules/`, touching `webcompy-lock.json`, or hashing assets:

| Target environment | Prebuild command | Runtime entrypoint |
|---|---|---|
| Uvicorn / Docker container (`public/` served by Python) | `python -m webcompy prebuild --out .webcompy-build` | `python -m webcompy start --prebuilt .webcompy-build` or `create_prebuilt_asgi_app(app, ".webcompy-build")` |
| CPython FaaS (AWS Lambda, Cloud Run) | `python -m webcompy prebuild --out build --prerender static` | `create_prebuilt_asgi_app(app)` with `WEBCOMPY_PREBUILT_DIR=build` |
| Edge CDN + Workers Python / zero-filesystem (`Emscripten`) | `python -m webcompy prebuild --prerender all --emit-python prebuilt_manifest.py` | Deploy `public/` to Static Assets CDN and pass `create_prebuilt_asgi_app(app, PREBUILD, serve_assets=False)` |

When `serve_assets=False` and `ssr_enabled=False`, `create_prebuilt_asgi_app()` omits asset routes and the HTML catch-all completely, keeping only your `mounts`, runtime `static_routes` overrides, and `/_webcompy-rpc`. Under Emscripten runtimes (`IS_EMSCRIPTEN == True`), `webcompy_server` avoids Starlette `FileResponse` threads and `asyncio.to_thread()` while keeping `ENVIRONMENT == "other"` so SSR executes safely without `pyscript` or POSIX threads.

## Cache integrity and `.webcompy_modules/`

WebComPy caches downloaded Pyodide locks, CDN wheels, WASM wheels, and PyScript/Pyodide runtime assets inside `<app_package_path>/.webcompy_modules/`, automatically ensuring a `.gitignore` file ignores its contents.

When `runtime_serving="local"` runs, `verify_and_update_runtime_assets()` hashes every runtime file (`SHA-256`) and verifies it against hashes previously recorded under `runtime_assets` in `webcompy-lock.json` (raising `RuntimeDownloadError` on mismatch before writing any output). WASM wheels and `CDN_PURE_PYTHON` wheels are likewise verified against `pyodide_sha256` / `sha256` from the lockfile during download.

## Offline and firewall deployment checklist

Follow this checklist when deploying inside corporate firewalls, air-gapped networks, or offline-capable PWAs:

1. **Enable standalone delivery**: Set `standalone=True` in `webcompy_config.py` (or pass `--standalone` to `start`/`generate`). Combine with `wheel_mode="split"` and `PWAConfig(precache_runtime=True)` when browsers also need offline restarts:

```python
import my_app.app as app_module
from webcompy_cli.config import ManifestConfig, PWAConfig, WebComPyBuildConfig

config = WebComPyBuildConfig(
    app_module,
    standalone=True,
    wheel_mode="split",
    pwa=PWAConfig(
        enabled=True,
        manifest=ManifestConfig(name="Intranet Console"),
        precache_runtime=True,
    ),
)
```

2. **Generate lock and warm cache on a connected build machine**: Run `python -m webcompy lock` followed by `python -m webcompy generate` so `.webcompy_modules/` caches all runtime assets and `webcompy-lock.json` records `runtime_assets` SHA-256 checksums.
3. **Inspect generated `dist/` HTML**: Verify generated `<script>` and `<link>` tags point only to same-origin `/_webcompy-assets/...`, `/_webcompy-app-package/...`, and `/_webcompy-ui/...` paths (no external CDN URLs remain).
4. **Test offline boot in headless Chromium**: With `PWAConfig(enabled=True, precache_runtime=True)`, verify Service Worker registration and cached reload while disconnected (see [Progressive Web App](/documents/advanced/pwa)).

## Next steps

- See an isolated iframe loading NumPy and Matplotlib WASM wheels on demand in the [Matplotlib](/documents/examples/matplotlib) example.
- Pair self-hosted serving with precaching and runtime cache rules in [Progressive Web App](/documents/advanced/pwa).
- Declare background workers whose bootstrap scripts are generated for every serving mode in [Web Workers](/documents/advanced/web-workers).
- Opt into MicroPython main-thread rendering paired with a Pyodide App Worker in [Hybrid Runtime Mode](/documents/advanced/hybrid-runtime).
- Configure `standalone`, `wheel_mode`, `runtime_mode`, and `lockfile_sync_config` in [Project Configuration](/documents/server/project-configuration).
- Override serving flags per run from the CLI in [CLI Reference](/documents/server/cli-reference).
- Reduce initial page payload and navigation requests with `resource_transfer="all-text"` in [Hydration & Data Transfer](/documents/advanced/hydration-and-transfer).
- Full API: [Server, CLI, RPC & Ports API](/documents/api/server-and-cli).
