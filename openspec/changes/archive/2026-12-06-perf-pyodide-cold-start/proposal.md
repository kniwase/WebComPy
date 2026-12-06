# Proposal

## Why

Timeline analysis of PyScript/Pyodide browser startup shows that as long as application components run inside the main-thread Pyodide interpreter, reducing real-world browser Time-to-Interactive requires directly cutting bottlenecks on the Pyodide boot critical path. Even in lightweight apps or apps that offload heavy packages to Web Workers, every cold start currently pays four compounding stalls:

1. **Serial network waterfall**: `webcompy_server._html.generate_html()` emits only `<script type="module" src=".../core.js">` without `<link rel="modulepreload">` or `<link rel="preload">` hints, so Chromium discovers hashed core JS chunks, `pyodide.mjs`, `pyodide.asm.mjs`/`pyodide.asm.js`, `pyodide.asm.wasm`, `python_stdlib.zip`, and application archives sequentially after prior fetches execute.
2. **Unconditional `micropip` boot tax**: `generate_html()` passes the application archive through `py-config.packages` even when `pyodide_package_names` is empty, forcing PyScript/Pyodide to download, initialize, and execute `micropip` and `packaging` for pure-Python packages that PyScript (`2026.7.3`) can extract directly into the Emscripten VFS via `py-config.files` `.zip` archives.
3. **279 eager module imports on `import webcompy`**: Importing `webcompy` eagerly imports 130 `webcompy.*` submodules and 149 standard library modules (including unused `rpc`, `realtime`, `forms`, `ajax`, `storage`, `ast`, `tokenize`, `decimal`, `uuid`, and `zlib`), while `BrowserRenderContext._register_ports()` eagerly imports and instantiates optional ports (`DefaultMarkdownParser`, `BrowserWebSocketPort`, `BrowserEventSourcePort`, `BrowserTransitionPort`, `BrowserMediaQueryPort`, `BrowserCustomElementPort`, `BrowserCookiePort`, `BrowserResourcePort`, and `BrowserFetchPort`).
4. **Import-time `dir(js)` FFI sweep**: `_PyScriptBrowserModule.__init__` in `packages/webcompy/src/webcompy/ports/_browser/_pyscript.py` loops over `dir(js)` and copies over 1,000 `window` properties across the FFI bridge before any application code runs.

Resolving all four bottlenecks cuts network wait, eliminates unnecessary `micropip` initialization when no external Pyodide packages are needed, and trims startup Python import and FFI overhead with zero breaking changes to application code.

## What Changes

- **PEP 562 Lazy Top-Level Imports (`architecture`)**:
  - Replace eager top-level imports in `packages/webcompy/src/webcompy/__init__.py` with PEP 562 `__getattr__` and `__dir__` backed by an `if TYPE_CHECKING:` block preserving static typing (`pyright`), docstring validation (`scripts/check-docstrings.py`), and API reference extraction (`scripts/_api_surface.py`).
  - Prune unnecessary eager cross-module imports along the initial `app.run()` path while preserving every `from webcompy import ...` and submodule import contract without circular-import regressions.
- **Lazy Browser Global Proxy (`browser-api`, `browser-probes`)**:
  - Replace the eager `for name in dir(js):` loop in `_PyScriptBrowserModule` (`packages/webcompy/src/webcompy/ports/_browser/_pyscript.py`) with on-demand `__getattr__` and `__dir__` delegation against `js`, omitting caching of mutable `window` globals so late-loaded scripts remain visible.
  - Add a browser probe under `tests/browser/probes/` codifying live `window` global resolution and `dir(browser)` parity across PyScript version sweeps.
- **Lazy Render-Context Port Provisioning (`port-provisioning`)**:
  - Register optional/non-boot-critical ports in `BrowserRenderContext._register_ports()` (and optional ports in `ServerRenderContext._register_ports()`) via `DIScope` callable factories that import and instantiate at most once on first `inject()`.
  - Defer `FETCH_PORT_KEY` instantiation and middleware wrapping in `BrowserRenderContext` when hydration `fetches` is empty so static pages avoid importing `BrowserFetchPort` at boot while preserving plugin port override precedence.
- **`<head>` Asset Preload & Modulepreload Hints (`pyscript-bundle`, `prebuild`)**:
  - Inject `<link rel="modulepreload">` and `<link rel="preload">` hints into `<head>` in `generate_html()` for critical PyScript/Pyodide runtime assets (version-aware `pyodide.asm.mjs` vs `pyodide.asm.js`, local hashed `core-*.js` chunks forwarded from build artifacts and `PrebuildManifest`) and `/_webcompy-app-package/` archives with credentials matching runtime `fetch()` (`crossorigin="anonymous"` on `as="fetch"`).
- **Deterministic `.zip` Archive Builder & Zero-`micropip` `files` Boot Path (`wheel-builder`, `cli`, `prebuild`, `demo-iframe-isolation`)**:
  - Add deterministic content-hashed `.zip` archive builders (`make_browser_webcompy_zip`, `make_webcompy_app_zip`, `get_zip_filename`) emitting `{normalized_name}-0+sha.{hash8}.zip` without `.dist-info/` when `pyodide_package_names` is empty, while keeping PEP 427 `.whl` output via `make_browser_webcompy_wheel` / `make_webcompy_app_package` when external Pyodide packages are present.
  - Switch `generate_html()` to PyScript `files` extraction (omitting `packages` so `micropip` is skipped) when `wheel_filename` ends with `.zip` and `pyodide_package_names` is empty—targeting `"./*"` in `bundled` mode and unique `"./_wc_fw/*"` + `"./_wc_app/*"` destinations with `sys.path[:0] = ["./_wc_app", "./_wc_fw"]` in `split` mode—while updating `/_webcompy-app-package/*` serving, `PrebuildManifest` validation, and `docs_app/static/_demos/standard.html` demo iframe bootstrapping so both `.zip` and `.whl` archives receive identical cache headers and iframe inheritance.

## Capabilities

### New Capabilities

(None)

### Modified Capabilities

- `architecture`: Support deterministic `.zip` archive browser delivery via PyScript `files` when `pyodide_package_names` is empty alongside `.whl` `packages` delivery, and enforce PEP 562 lazy top-level imports in `webcompy`.
- `browser-api`: Resolve JS `window` attributes on demand through `_PyScriptBrowserModule.__getattr__` and `__dir__` without import-time `dir(js)` iteration or stale caching.
- `port-provisioning`: Allow optional render-context ports to register via lazy callable DI factories that instantiate once on first `inject()` while preserving plugin override precedence.
- `wheel-builder`: Produce single-pass content-hashed `.zip` archives (`get_zip_filename`, `make_browser_webcompy_zip`, `make_webcompy_app_zip`) for `files`-mode browser loading alongside existing PEP 427 `.whl` builders.
- `pyscript-bundle`: Emit `<head>` `modulepreload` and `preload` hints in `generate_html()` for critical PyScript/Pyodide runtime assets (including local hashed core chunks) and application archives.
- `cli`: Emit `.zip` archives and `files`-mode `py-config` (omitting `packages` to skip `micropip`, with unique split destinations and `sys.path` setup) when `pyodide_package_names` is empty, and apply immutable/dev cache headers uniformly to `.zip` and `.whl` archives under `/_webcompy-app-package/`.
- `prebuild`: Support `.whl` and `.zip` package archives in `PrebuildManifest` (`schema_version = 1`) validation/serving and forward `runtime_asset_files` to `generate_html()` for preload generation.
- `demo-iframe-isolation`: Update `docs_app/static/_demos/standard.html` to inherit the parent `webcompy-` archive URL from `files` or `packages` and boot lightweight demos via `files` without `micropip`.
- `browser-probes`: Expand the required initial probe set in `tests/browser/probes/` to codify lazy `browser` proxy live `window` global resolution and `dir(browser)` behavior.

## Known Issues Addressed

- **Tracked issues**: None of the open items under `openspec/config.yaml` Known Issues are resolved by this change (`SwitchElement` / general virtual DOM diffing, reactive collection element-level granularity, MD5 component IDs, `BrowserHistoryPort.__del__`, binary browser detection, and module-level multi-app fallback references remain out of scope).

## Non-goals

- Replacing Pyodide with MicroPython on the main thread or in workers.
- Custom-building Pyodide binaries or repacking `python_stdlib.zip`.
- Introducing breaking changes to any public `from webcompy import ...` symbol path, signature, or runtime behavior.
- Implementing the Web Worker runtime/offloading abstraction itself (covered by separate changes).
- Skipping `.whl` / `py-config.packages` when `pyodide_package_names` is non-empty (where `micropip` runs regardless and expects `.dist-info` metadata to avoid redundant PyPI/CDN downloads).

## Impact

- **Core Package (`packages/webcompy/src/webcompy/`)**: `__init__.py`, `ports/_browser/_pyscript.py`, `app/_render_context.py`, and internal import paths audited along `app.run()`.
- **Server Package (`packages/webcompy-server/src/webcompy_server/`)**: `_html.py`, `_asgi.py`, `_prebuild.py`, `_context.py`.
- **CLI Package (`packages/webcompy-cli/src/webcompy_cli/`)**: `_wheel_builder.py`, `_build.py`, `_server.py`, `_prebuild.py`, `_pwa.py`.
- **Docs App & Static Demo Shell (`docs_app/`)**: `static/_demos/standard.html`, `documents/server_serving_modes.md`, regenerated `documents/api_server_cli.md` / search index, and `llms_preamble.md` review.
- **Tests (`tests/`, `tests/browser/probes/`, `e2e/`)**: Lazy-import and circular-import unit tests, port lazy-instantiation tests, HTML preload/`files`-mode tests, wheel-builder `.zip` determinism tests, `tests/browser/probes/test_probe_lazy_browser_proxy.py`, and E2E archive/preload assertions in `e2e/core/`.
