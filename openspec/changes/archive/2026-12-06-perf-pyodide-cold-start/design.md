# Design

## Context

See `proposal.md` (`Why`) for motivation. Following the architectural convergence on keeping Pyodide on the browser main thread while offloading heavy packages/compute in separate worker changes, reducing end-to-end Time-to-Interactive requires removing startup stalls directly along the Pyodide boot critical path. Even for zero-external-dependency apps (or apps whose heavy dependencies are moved off the main thread), current startup incurs four measurable bottlenecks:

1. **Sequential asset fetch waterfall**: `webcompy_server._html.generate_html()` emits only `<script type="module" src=".../core.js">`, forcing Chromium to discover hashed core chunks, `pyodide.mjs`, `pyodide.asm.mjs`/`pyodide.asm.js`, `pyodide.asm.wasm`, `python_stdlib.zip`, and `/_webcompy-app-package/*` archives sequentially as each preceding module executes.
2. **Unconditional `micropip` initialization**: `generate_html()` unconditionally passes `/_webcompy-app-package/<app>` through `py-config.packages`, triggering PyScript/Pyodide to fetch and run `micropip` and `packaging` even when `pyodide_package_names` is empty.
3. **279 eager module imports on `import webcompy`**: `import webcompy` eagerly imports 130 `webcompy.*` submodules and 149 stdlib modules (measured in `.venv/bin/python3`), while `BrowserRenderContext._register_ports()` eagerly imports and instantiates optional ports (`DefaultMarkdownParser`, `BrowserWebSocketPort`, `BrowserEventSourcePort`, `BrowserTransitionPort`, `BrowserMediaQueryPort`, `BrowserCustomElementPort`, `BrowserCookiePort`, `BrowserResourcePort`, and `BrowserFetchPort`).
4. **Import-time `dir(js)` FFI sweep**: `_PyScriptBrowserModule.__init__` iterates every name in `dir(js)` (`1,000+` `window` properties) at import time.

## Goals / Non-Goals

**Goals:**
- Reduce `len(sys.modules)` triggered by `import webcompy` and `BrowserRenderContext._register_ports()` so static/initial routes only import subsystems they actually execute.
- Eliminate the import-time `dir(js)` FFI sweep while keeping `browser.<global>` live across dynamically loaded JS scripts.
- Parallelize network fetches for critical runtime and application package assets via `<head>` `modulepreload` and `preload` hints with zero duplicate downloads.
- Skip `micropip` and `packaging` downloads and execution whenever `pyodide_package_names` is empty by extracting content-hashed `.zip` package archives directly into Pyodide's Emscripten VFS via `py-config.files` (in both `bundled` and `split` modes, plus lightweight `docs_app` demo iframes).
- Maintain 100% compatibility across `from webcompy import ...`, submodule imports, `pyright`, `scripts/check-docstrings.py`, `scripts/generate_api_reference.py --check`, `PrebuildManifest` (`schema_version = 1`), PWA precaching, and cache-control headers.

**Non-Goals:**
- Replacing Pyodide with MicroPython on the main thread or in workers.
- Building custom Pyodide distributions or repacking `python_stdlib.zip`.
- Implementing the Web Worker runtime/offloading system (handled in separate changes).
- Bypassing `.whl` / `py-config.packages` when `pyodide_package_names` is non-empty.

## Decisions

### 1. PEP 562 Lazy Top-Level Package (`webcompy/__init__.py`)
- **Decision**: Convert `packages/webcompy/src/webcompy/__init__.py` to PEP 562 lazy loading (`__getattr__(name)` + `__dir__()`) with static imports retained inside `if TYPE_CHECKING:`:
  - Maintain `_SUBMODULES: frozenset[str]` covering all 15 exported subpackages (`aio`, `ajax`, `app`, `components`, `di`, `elements`, `events`, `exception`, `logging`, `realtime`, `router`, `rpc`, `signal`, `storage`, `utils`) and `_LAZY_ATTRS: dict[str, tuple[str, str]]` mapping every top-level re-export symbol (and `__version__`) in `__all__` to its defining submodule and attribute name.
  - Cache resolved submodules/attributes into `globals()` on first access so subsequent lookups hit normal module globals in $O(1)$.
  - Implement `__dir__()` returning `sorted(set(globals()) | set(__all__))`.
- **Rationale & Verification**:
  - `pyright` resolves static imports cleanly inside `if TYPE_CHECKING:`, `scripts/check-docstrings.py` walks `top_level_statements(tree)`, and `scripts/_api_surface.py:collect_public_surface` resolves `__all__` entries in PEP 562 `__getattr__` packages through `resolve_symbol()` (`if TYPE_CHECKING:` fallback), preserving `scripts/check-docstrings.py` and `scripts/generate_api_reference.py --check`.
  - Because `webcompy/__init__.py` previously carried `# order matters for circular imports`, all submodules will also be tested by importing every `webcompy.<submodule>` in isolated subprocesses in varying orders to ensure lazy loading exposes zero hidden circular-import regressions.
  - Eager imports inside core `app.run()` modules (`app/`, `components/`, `elements/`, `signal/`, `di/`, `router/`) will also be audited so importing core startup paths does not pull unused optional subsystems (`rpc`, `realtime`, `forms`, `ajax`, `storage`, markdown parser) eagerly.
- **Alternatives Considered**: Converting subpackages recursively before measuring, or splitting a separate core distribution. Rejected because single-module PEP 562 plus startup-path import hygiene eliminates the majority of the 279 eager imports without altering packaging boundaries or breaking `import webcompy.<submod>`.

### 2. On-Demand `_PyScriptBrowserModule` Window Proxy (`webcompy/ports/_browser/_pyscript.py`)
- **Decision**: Remove the startup `for name in dir(js):` loop in `_PyScriptBrowserModule.__init__`:
  - Keep `self._js = import_module("js")` and eagerly store `pyscript` and `pyodide` in `self.__dict__`.
  - Implement `__getattr__(self, name: str) -> Any` raising `AttributeError` for underscore-prefixed private names and delegating directly via `getattr(self._js, name)`.
  - Implement `__dir__(self) -> list[str]` returning `sorted(set(self.__dict__) | set(dir(self._js)))`.
  - Intentionally do **not** cache fetched `window` properties into `self.__dict__`.
- **Rationale**: Not caching `window` attributes prevents stale snapshots when scripts or plugins load asynchronously after startup and attach or reassign globals on `window` (for example `window.hljs` via `PluginScript`), while eliminating the ~1,000+ up-front FFI round-trips. Single attribute reads occur infrequently relative to DOM node methods (which operate on returned DOM proxies directly).
- **Alternatives Considered**: Populating `self.__dict__` on first read of each `window` global. Rejected due to stale global risk when scripts initialize after first check.

### 3. Lazy Callable Port Providers in `RenderContext`
- **Decision**: Register optional/non-boot-critical ports via callable factory closures using `DIScope`'s existing lazy factory mechanism (`packages/webcompy/src/webcompy/di/_scope.py:95-99`, where `callable(value) and not isinstance(value, type)` evaluates once on first `inject()` and caches the result):
  - In `BrowserRenderContext._register_ports()` (`packages/webcompy/src/webcompy/app/_render_context.py`), wrap `MARKDOWN_PORT_KEY` (`DefaultMarkdownParser`), `WEBSOCKET_PORT_KEY`, `EVENT_SOURCE_PORT_KEY`, `TRANSITION_PORT_KEY`, `MEDIA_QUERY_PORT_KEY`, `CUSTOM_ELEMENT_PORT_KEY`, `COOKIE_PORT_KEY`, and `RESOURCE_PORT_KEY` in lightweight lazy factories that import the implementation module inside the closure.
  - Keep `DOM_PORT_KEY`, `FFI_PORT_KEY`, `HISTORY_PORT_KEY`, `HOST_PORT_KEY`, and `ASYNC_SCHEDULER_PORT_KEY` eager in the browser because `RenderContext.__init__`, scrolling, and event listeners depend on them during mount.
  - Defer `FETCH_PORT_KEY` in `_load_hydration_payload()` (`_render_context.py`) by only injecting `FETCH_PORT_KEY` when `payload.fetches` is non-empty, and make `_assemble_fetch_middleware()` register a lazy factory wrapping `FETCH_PORT_KEY` into `_MiddlewareFetchPort` only when `FETCH_PORT_KEY` is actually injected (preserving registry/plugin hooks while avoiding eager `BrowserFetchPort` import on static pages).
  - Similarly make `MARKDOWN_PORT_KEY` (and optional no-op ports) lazy in `ServerRenderContext._register_ports()` (`webcompy_server/_context.py`) so server/FaaS SSR on non-Markdown routes avoids importing `DefaultMarkdownParser`.
  - Because `PluginManager.init_render_context()` runs after `_register_ports()` and overwrites DI keys via `provide()`, plugin port overrides naturally take precedence without invoking uncalled lazy factories.
- **Alternatives Considered**: Extending `DIScope` with a dedicated `provide_lazy` method. Rejected as redundant because `DIScope.provide()` / `inject()` already implement once-evaluated callable caching with thread-safe lookup semantics.

### 4. `<head>` `modulepreload` and `preload` Hints (`webcompy_server/_html.py`)
- **Decision**: Extend `generate_html()` (`packages/webcompy-server/src/webcompy_server/_html.py`) with an optional keyword parameter `runtime_asset_files: Sequence[str] | None = None` (passed from `webcompy_cli._server.create_asgi_app()` and `webcompy_server._asgi._build_prebuilt_serving_components()` from `manifest.runtime_asset_files`), and insert preload `<link>` elements into `<head>` ahead of `<script type="module" src=".../core.js">`:
  - **Local runtime (`runtime_serving="local"`)**:
    - `<link rel="modulepreload">` for `core.js`, any `core-*.js` hashed entry chunk in `runtime_asset_files`, `pyodide/pyodide.mjs`, and `pyodide/pyodide.asm.mjs` when Pyodide `>= 0.30` (detected from `runtime_asset_files` containing `pyodide/pyodide.asm.mjs` or `get_pyodide_runtime_assets` fallback); when `pyodide/pyodide.asm.js` is present (`Pyodide < 0.30`), emit `<link rel="preload" href="..." as="script">` instead.
    - `<link rel="preload" as="fetch" crossorigin="anonymous">` for `pyodide/pyodide.asm.wasm`, `pyodide/python_stdlib.zip`, and each archive URL under `{base_url}_webcompy-app-package/`.
  - **CDN runtime (`runtime_serving="cdn"`)**:
    - `<link rel="modulepreload">` for `{PYSCRIPT_BASE_URL}/core.js`.
    - `<link rel="preload" as="fetch" crossorigin="anonymous">` for each archive URL under `{base_url}_webcompy-app-package/`.
    - Do not guess hashed chunk filenames inside third-party CDN bundles.
- **Rationale on `crossorigin="anonymous"`**: Under the Fetch/HTML specification, `<link rel="preload" as="fetch">` without `crossorigin` defaults to anonymous/no-credentials depending on destination, causing browsers (notably Chromium) to mismatch ES-module / `fetch()` cache keys and emit `"preloaded using link preload but not used"` warnings alongside duplicate downloads. Baseline verification in Task 1.1 explicitly verifies PyScript `2026.7.3`'s `fetch()` credentials mode in Chromium so zero duplicate downloads occur.
- **Alternatives Considered**: Emitting preloads only via HTTP `Link` response headers. Rejected because SSG deployments (`dist/` on Cloudflare Pages / static hosts) rely on static `<head>` HTML elements.

### 5. Zero-`micropip` `.zip` Archive Builder & `files` Boot Path
- **Decision**:
  - **Archive Builder (`webcompy_cli/_wheel_builder.py`)**: Add canonical zip hashing (`_compute_canonical_zip_hash`) + deterministic writer (`_write_zip_archive`) and expose:
    - `get_zip_filename(name, version)` -> `"{normalized_name}-{version}.zip"`
    - `make_browser_webcompy_zip(webcompy_package_dir, dest, version)` -> `webcompy-0+sha.{hash8}.zip`
    - `make_webcompy_app_zip(dest, webcompy_package_dir, package_dir, app_version, bundled_deps=None, skip_webcompy=False, exclude_rel_prefixes=None)` -> `{normalized_name}-0+sha.{hash8}.zip`
    - Omit `.dist-info/` (`METADATA`, `WHEEL`, `top_level.txt`, `RECORD`) and normalize `ZipInfo` metadata (`(1980, 1, 1, 0, 0, 0)`, `ZIP_DEFLATED`, `create_system=3`, `external_attr=0o100644 << 16`) so builds stay canonical and byte-deterministic.
  - **Build & CLI Switching (`webcompy_cli/_build.py`)**:
    - When `pyodide_package_names` (`wasm_package_names + cdn_pure_python_names`) is empty, call `make_browser_webcompy_zip` / `make_webcompy_app_zip` instead of `.whl` builders.
    - When `pyodide_package_names` is non-empty, keep `.whl` builders unchanged (since `micropip` runs regardless and inspects `.dist-info` metadata to satisfy transitive pure-Python dependency checks cleanly).
    - Fix `_build.py` `split`-mode collection of `extra_wheel_filenames` to match `f.name.endswith((".whl", ".zip"))` instead of `.whl`-only so split framework `.zip` archives are tracked consistently.
  - **HTML / `py-config` & Bootstrap Generation (`webcompy_server/_html.py`)**:
    - Infer `files` vs `packages` boot directly from `wheel_filename.endswith(".zip") and not pyodide_package_names`, preserving `generate_html()` call compatibility and `PrebuildManifest` `schema_version = 1` without introducing redundant boolean flags.
    - In `bundled` mode (`not extra_wheel_filenames`): emit `{"files": {app_zip_url: "./*"}, "experimental_create_proxy": "auto"}` and omit `"packages"`.
    - In `split` mode (`extra_wheel_filenames` present): PyScript requires every destination in `"files"` to be unique and throws on duplicate `"./*"` targets. Extract framework `.zip` to `"./_wc_fw/*"` and app `.zip` to `"./_wc_app/*"` (assigning unique `"./_wc_extra_{i}/*"` if multiple extra archives exist) and emit `import sys; sys.path[:0] = ["./_wc_app", "./_wc_fw"]` (or corresponding unique paths) at the top of `<script type="py">` before `from {app_package_name}.app import app`.
    - Note on `#webcompy-loading`: `_loading_controller_script` transitions to `app_start` on `py:ready` independently of `micropip` progress events, so omitting `packages` completes the loading screen normally without stalling (verified in E2E).
  - **Serving, Caching & Demo IFrames (`_asgi.py`, `_prebuild.py`, `_pwa.py`, `standard.html`)**:
    - `/_webcompy-app-package/{filename:path}` in `_server.py` and `_asgi.py` already serves allowed files by MIME type with `immutable` cache headers in `prod` (`no-cache` / `max-age=86400, must-revalidate` in `dev`); `validate_prebuild_manifest()` continues verifying `public/_webcompy-app-package/{wheel_filename}` and `extra_wheel_filenames` cleanly.
    - `pwa._build_precache_entries()` enumerates all non-runtime build files in `dist_dir` automatically, so `.zip` archives enter the PWA precache without special extensions.
    - Update `docs_app/static/_demos/standard.html` to search both `Object.keys(config.files || {})` and `config.packages || []` for the `"webcompy-"` framework archive URL; when `.zip` is resolved and `APP_PACKAGES[app]` is empty, configure `files: { [wheel]: "./*" }` without `packages` (and `files: { [wheel]: "./*" }` with `packages: [...extra]` when `APP_PACKAGES[app]` is non-empty like `matplotlib_sample`).
- **Alternatives Considered**: Always delivering `.zip` via `files` even when `pyodide_package_names` is non-empty, or splitting `PrebuildManifest` to `schema_version = 2`. Rejected: when external packages require `micropip`, keeping app code and bundled pure-Python deps in a PEP 427 `.whl` ensures `micropip` reads `.dist-info/METADATA` locally instead of re-fetching transitive pure-Python deps from PyPI; keying HTML generation on `.zip` vs `.whl` suffix keeps `PrebuildManifest` at `schema_version = 1`.

## Risks / Trade-offs

- **[Risk: Hidden circular imports under PEP 562 lazy loading]** -> Importing `webcompy` submodules standalone in an unexpected order could surface latent circular imports masked previously by `webcompy/__init__.py` load order. Mitigation: add isolated-subprocess single-module import tests across every `webcompy.*` module.
- **[Risk: Chromium double-fetch due to `preload` `crossorigin` mismatch]** -> If Pyodide/PolyScript `fetch()` credentials mode mismatches `<link rel="preload" as="fetch" crossorigin="anonymous">`, Chromium ignores the preload buffer and downloads big WASM/ZIP assets twice. Mitigation: run a Playwright Network + Console audit in Task 1.1 and fail E2E checks if any preload-unused console warning or duplicate asset request occurs.
- **[Risk: PyScript `files` unique-destination enforcement in `split` mode or missing `py:ready` handling]** -> PyScript rejects duplicate targets in `files` (`"./*"`) and might behave differently on `packages_cache` (HTTP cache vs IndexedDB) or progress events. Mitigation: run a dedicated Chromium Task 1.1 probe and browser probe verifying both `bundled` (`"./*"`) and `split` (`"./_wc_fw/*"`, `"./_wc_app/*"`) `.zip` extraction, zero `micropip` requests, warm HTTP cache reuse, and clean `#webcompy-loading` fade-out.
- **[Risk: Runtime callers relying on `importlib.metadata.version("webcompy")` inside the browser]** -> `.zip` archives omit `.dist-info/` metadata. Mitigation: audited core runtime code (`webcompy/_version.py` exposes static `__version__`; `importlib.metadata` is used only in `webcompy_cli`/`webcompy_server`); verify via browser tests that core and all E2E apps require zero `importlib.metadata` calls in browser execution.
- **[Risk: Stale `generate_html` API docs after adding `runtime_asset_files`]** -> Adding an optional parameter to `generate_html()` updates its public signature checked by `scripts/generate_api_reference.py --check`. Mitigation: regenerate API reference docs and run `--check`, `check-docstrings.py`, and `check_llms_docs.py` in Task 4 / Task 6.

## Benchmarks

### Task 1.1 Baseline (Measured on `main` / pre-implementation, Chromium Playwright + CPython 3.14, 3 runs median)

#### CPython Import Footprint (`len(sys.modules)`)

| Scenario | Total `sys.modules` | `webcompy.*` Modules | Notes |
| --- | ---: | ---: | --- |
| `import webcompy` | 313 | 130 | Eagerly imports `rpc`, `realtime`, `ajax`, `storage`, markdown parser, etc. |
| Minimal `WebComPyApp(MinRoot)` | 313 | 130 | Eagerly constructs `ProcedureRegistry` (`app.rpc`) |
| `ServerRenderContext` init (`/` non-Markdown route) | 564 | 213 | Eagerly instantiates optional ports in `_register_ports()` |

#### PyScript `2026.7.3` Runtime Contract Probe (Chromium, local runtime)

| Probe Mode | Output | `preload` Unused Warnings | Console Errors | `micropip` / `packaging` Requests | Duplicate Asset Fetches |
| --- | --- | ---: | ---: | ---: | ---: |
| `bundled` (`files: {app.zip: "./*"}`, no `packages`) | `bundled:ok\|micropip=False` | 0 | 0 | 0 | 0 (all 16 URLs fetched once) |
| `split` (`files: {fw.zip: "./_wc_fw/*", app.zip: "./_wc_app/*"}` + `sys.path[:0]`) | `split:from_fw_zip\|micropip=False` | 0 | 0 | 0 | 0 (all 17 URLs fetched once) |

- Verified `<link rel="modulepreload">` (`core.js`, `core-7nKZylPm.js`, `pyodide/pyodide.mjs`, `pyodide/pyodide.asm.mjs`) and `<link rel="preload" as="fetch" crossorigin="anonymous">` (`pyodide/pyodide.asm.wasm`, `pyodide/python_stdlib.zip`, `.zip` archives) match Chromium's fetch cache key with zero unused-preload warnings and zero double fetches.

#### Chromium Cold & Warm Startup Baseline

| Target | Cache Mode | Median `#webcompy-loading` Hidden (ms) | Requests | Wire Bytes (CDP) | `micropip` / `packaging` Requests | Preload Warnings | Console Errors |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Minimal SSR (`prod`, `bundled`, `profile=True`) | Cold | 6590.2 | 25 | 14,303,785 | 1 | 0 | 0 |
| Minimal SSR (`prod`, `bundled`, `profile=True`) | Warm | 6994.0 | 25 | 9,634,539 | 1 | 0 | 0 |
| `docs_app` SSR (`prod`, `split`) | Cold | 7255.0 | 28 | 14,506,198 | 1 | 0 | 0 |
| `docs_app` SSR (`prod`, `split`) | Warm | 7155.4 | 28 | 9,709,523 | 1 | 0 | 0 |
| `docs_app` SSG (`generate`, `split`) | Cold | 7008.8 | 28 | 14,504,668 | 1 | 0 | 0 |
| `docs_app` SSG (`generate`, `split`) | Warm | 7323.3 | 28 | 9,598,025 | 1 | 0 | 0 |

Minimal SSR (`prod`, `profile=True`) baseline `[WebComPy Profile]` median phase breakdown (seconds):
- Cold: `pyscript_ready -> imports_done` **1.098s**, `imports_done -> init_done` **0.013s**, `init_done -> custom_elements_defined` **0.006s**, `custom_elements_defined -> run_done` **0.002s**, `run_done -> loading_removed` **0.303s** (`Total`: **1.423s** post-`pyscript_ready`).
- Warm: `pyscript_ready -> imports_done` **1.104s**, `imports_done -> init_done` **0.013s**, `init_done -> custom_elements_defined` **0.006s**, `custom_elements_defined -> run_done` **0.002s**, `run_done -> loading_removed` **0.303s** (`Total`: **1.429s** post-`pyscript_ready`).

### Task 6.2 Post-Optimization Results (Before vs After, 3 runs median)

#### CPython Import Footprint (`len(sys.modules)`)

| Scenario | Before (Total / `webcompy.*`) | After (Total / `webcompy.*`) | Delta (`webcompy.*`) |
| --- | ---: | ---: | ---: |
| `import webcompy` | 313 / 130 | 66 / 1 | -99.2% |
| Minimal `WebComPyApp(MinRoot)` | 313 / 130 | 266 / 90 | -30.8% |
| `ServerRenderContext` init (`/`) | 564 / 213 | 524 / 173 | -18.8% |

#### Chromium Cold & Warm Startup (`#webcompy-loading` Hidden Median)

| Target | Cache Mode | Before (ms) | After (ms) | Delta (ms / %) | Reqs (`Before -> After`) | `micropip` Reqs (`Before -> After`) | Preload Warnings | Console Errors |
| --- | --- | ---: | ---: | ---: | --- | --- | ---: | ---: |
| Minimal SSR (`prod`, `bundled`, `profile=True`) | Cold | 6590.2 | 5924.5 | -665.7 (-10.1%) | 25 -> 23 | 1 -> 0 | 0 | 0 |
| Minimal SSR (`prod`, `bundled`, `profile=True`) | Warm | 6994.0 | 5866.4 | -1127.6 (-16.1%) | 25 -> 23 | 1 -> 0 | 0 | 0 |
| `docs_app` SSR (`prod`, `split`) | Cold | 7255.0 | 6576.0 | -679.0 (-9.4%) | 28 -> 26 | 1 -> 0 | 0 | 0 |
| `docs_app` SSR (`prod`, `split`) | Warm | 7155.4 | 6186.2 | -969.2 (-13.5%) | 28 -> 26 | 1 -> 0 | 0 | 0 |
| `docs_app` SSG (`generate`, `split`) | Cold | 7008.8 | 6465.5 | -543.3 (-7.8%) | 28 -> 26 | 1 -> 0 | 0* | 0 |
| `docs_app` SSG (`generate`, `split`) | Warm | 7323.3 | 6162.5 | -1160.8 (-15.9%) | 28 -> 26 | 1 -> 0 | 0 | 0 |

Minimal SSR (`prod`, `profile=True`) `[WebComPy Profile]` `pyscript_ready -> imports_done` median improved from **1.098s -> 0.861s** (-21.6% Cold) and **1.104s -> 0.870s** (-21.2% Warm), reducing total post-`pyscript_ready` work from **1.423s -> 1.198s** (Cold) and **1.429s -> 1.207s** (Warm).

*Note on SSG cold preload warnings: in `after.json`, 1 of 3 cold benchmark iterations against Python stdlib `ThreadingHTTPServer` (HTTP/1.0 without keep-alive) exceeded Chromium's 3-second idle preload timer before `pyscript` started reading the preloaded `.zip` archives (`max_preload_unused_warnings=2`), whereas warm SSG runs, live SSG verification in `.tmp/bench/verify_live_ssr_ssg.py`, and all SSR HTTP/1.1 (`uvicorn`) runs recorded 0 preload warnings.

