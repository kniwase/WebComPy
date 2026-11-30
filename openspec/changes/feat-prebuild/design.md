# Design

## Context

See `proposal.md` for motivation and scope. On current `main` (`9504535c`, incorporating PRs #321–#325):

- `webcompy_cli._server.create_asgi_app()` synchronously runs `webcompy_cli._build.resolve_build_artifacts()` on every server boot, performing filesystem writes (`app_package_path/.webcompy_modules/`, `webcompy-lock.json` via `verify_and_update_runtime_assets` and `resolve_lockfile`), `pyproject.toml` ancestor traversal (`_lockfile_sync.py`), environment checks calling `sys.exit(1)` on mismatches, double-ZIP browser wheel compilation (`_wheel_builder.py`), full recursive resource/static/WASM/runtime SHA-256 hashing (`_compute_asset_hashes`, `_compute_resource_version`), and per-request disk reads for file-backed loading templates (`_resolve_loading_template`).
- `webcompy_cli` depends on development and process-runner tooling (`uvicorn`, `sse-starlette`, `aiofiles`), whereas FaaS and edge runtimes such as AWS Lambda, Google Cloud Run, and Cloudflare Workers Python (`workerd`/Pyodide) require only request-time SSR, RPC, and ASGI routing over prebuilt artifacts.
- On Cloudflare Workers Python, `platform.system()` is `"Emscripten"` while `pyscript` is absent:
  1. `webcompy/utils/_environment.py` treats `platform.system() == "Emscripten"` as `ENVIRONMENT = "pyscript"`, causing immediate `ModuleNotFoundError: No module named 'pyscript'` and browser DOM/hydration branches.
  2. Merely flipping `ENVIRONMENT` to `"other"` is insufficient because `_dynamic.py` (`_run_refresh_sync`) and `aio/_aio.py` (`_resolve_async_callback`) currently fall into `nest_asyncio2.apply(loop)` + `loop.run_until_complete()` whenever `ENVIRONMENT != "pyscript"`, raising `RuntimeError: Cannot stack switch` on Pyodide's `WebLoop`.
  3. `workerd`/Pyodide disallows OS threads (`pthread`), so Starlette `FileResponse` (`anyio.to_thread.run_sync`) and `asyncio.to_thread` raise `RuntimeError: can't start new thread`, and bundled Workers cannot read external `public/` directories off disk at runtime.
- Meanwhile, PR #325 enabled zero-FOIT pre-paint cookie/storage style resolution even on pre-rendered static HTML, and PR #323 added `RouterPage.resources`, `resource_version`, and `?v=`-conditional immutable headers—creating the foundation to unify dynamic SSR, hybrid static+SSR, and full SSG + live API/RPC under a single `prerender` depth setting.

## Goals / Non-Goals

**Goals:**
- Separate build-time artifact materialization (`webcompy-cli`) from an O(1) FaaS-ready prebuilt runtime loader and ASGI builder (`webcompy-server`) with zero dependency on `webcompy-cli`, `uvicorn`, `sse-starlette`, or `aiofiles`.
- Run safely on both CPython FaaS containers (AWS Lambda, Cloud Run, FastAPI hosts) and Emscripten/Pyodide edge runtimes (Cloudflare Workers Python), including zero-filesystem deployment via `--emit-python` (`PREBUILD`) + CDN / Workers Static Assets offloading (`serve_assets=False`).
- Unify dynamic SSR (`prerender="none"`), hybrid static+SSR (`prerender="static"` + `RouterPage.prerender`), and pre-rendered SSG + live API/RPC (`prerender="all"`) cleanly using `<prebuilt_dir>/public/` and `<prebuilt_dir>/prebuild.json`.
- Preserve 100% backward compatibility for `webcompy start`, `webcompy start --dev`, `webcompy generate`, uncached default `ServerResourcePort`, and existing test mocks (such as `patch("webcompy_cli._server.resolve_build_artifacts")`).

**Non-Goals:**
- Cross-origin `asset_base_url` asset serving in v1 (`serve_assets=False` relies on same-origin CDN/Static Assets path routing).
- Exposing a `--prebuilt` CLI option on `webcompy generate` in v1 (though internal materialization helpers are shared).
- Bundling vendor-specific ports (Cloudflare R2 `ResourcePort` or Workers JS `fetch` clients) into `webcompy-server`.
- Runtime re-hashing of application `.py` modules or built wheels on cold start.

## Decisions

### 1. Hybrid Package Split and Legacy Mock Preservation

```text
+-------------------------------------------------------------------+
| webcompy (core: browser + server, 0 external deps)                |
|   - utils/_environment.py : IS_EMSCRIPTEN, ENVIRONMENT            |
|   - elements/types/_dynamic.py, aio/_aio.py : branch on IS_EMSCRIPTEN |
|   - router/_pages.py, _router.py : RouterPage.prerender validation|
+-------------------------------------------------------------------+
                                  ^
                                  |
+-------------------------------------------------------------------+
| webcompy-server (SSR & Prebuilt runtime, dep: starlette)          |
|   - _prebuild.py      : PrebuildManifest, PrebuildStaticRouteMeta,|
|                         load_prebuild_manifest(), O(1) checks     |
|   - _static_route.py  : StaticRoute dataclass                     |
|   - _asgi.py          : _StaticMapRoute, assemble_ssr_asgi(),     |
|                         create_prebuilt_asgi_app()                |
|   - ports/_resource.py: ServerResourcePort(cache=bool),           |
|                         InMemoryServerResourcePort,               |
|                         _RecordingResourcePortAdapter             |
|   - _html.py          : preloaded_loading_template parameter      |
+-------------------------------------------------------------------+
                                  ^
                                  |
+-------------------------------------------------------------------+
| webcompy-cli (build & dev toolchain)                              |
|   - config/_build_config.py : StaticRoute re-export, prebuild_dir,|
|                               prerender                           |
|   - _prebuild.py      : prebuild_app(), --emit-python, staging    |
|   - _server.py        : --prebuilt / prebuilt_dir / dev reload    |
|   - _generate.py      : shares public/ asset & HTML helpers       |
|   - _argparser.py     : prebuild subcommand & start --prebuilt    |
+-------------------------------------------------------------------+
```

- **Rationale**: Keeping `webcompy-server` lightweight (`starlette` adds minimal overhead because `httpx` already pulls `anyio`) lets FaaS bundles drop `uvicorn`, `sse-starlette`, `aiofiles`, wheel-builders, and lockfile resolution completely. Keeping build logic in `webcompy-cli` avoids duplicating artifact resolution or pulling `webcompy-cli` dependencies into runtime deployments.
- **Test Compatibility**: Existing unit tests patch `webcompy_cli._server.resolve_build_artifacts`. Therefore `webcompy_cli._server.create_asgi_app(..., prebuilt_dir=None)` MUST still call `resolve_build_artifacts()` directly before delegating route construction to `webcompy_server._asgi.assemble_ssr_asgi(...)`, and only skip `resolve_build_artifacts()` when `prebuilt_dir` is provided.
- **Alternatives Considered**: Putting prebuilt serving inside `webcompy-cli` (forces heavy dev/build deps into Lambda and Workers bundles) or implementing a raw-ASGI router without Starlette in `webcompy-server` (unnecessary maintenance burden for `Mount`, `WebSocketRoute`, headers, and exceptions).

### 2. Separating `IS_EMSCRIPTEN` vs `ENVIRONMENT` and Threadless Emscripten Serving

```text
platform.system() == "Emscripten"  ---> IS_EMSCRIPTEN = True
   |
   +-- pyscript importable -------------> ENVIRONMENT = "pyscript" (Browser DOM + WebLoop)
   |
   +-- pyscript NOT importable ---------> ENVIRONMENT = "other"    (Workers Python: SSR + WebLoop)
```

- **`IS_EMSCRIPTEN` (`webcompy/utils/_environment.py`)**: Computed once as `platform.system() == "Emscripten"`. Controls:
  1. Async bridging (`_run_refresh_sync` in `_dynamic.py` and `_resolve_async_callback` in `aio/_aio.py`): when `IS_EMSCRIPTEN` is `True`, NEVER import or apply `nest_asyncio2` or call `loop.run_until_complete()`; instead schedule via `aio_run()`. On server-side Emscripten (`ENVIRONMENT == "other"` inside a `ServerRenderContext`), `aio_run()` forwards coroutines to `ServerAsyncSchedulerPort.schedule()`, and `generate_html()` / SSR route handlers await `scheduler.await_pending()` before `collect_transfer_data(root)` and HTML serialization—guaranteeing deterministic completion without stack switching.
  2. Server I/O (`webcompy_server/_asgi.py`): all route handlers are `async def`; when serving files under `IS_EMSCRIPTEN == True`, read bytes in-memory into `starlette.responses.Response` instead of `FileResponse`, and invoke synchronous `StaticRoute.handler()` callables directly instead of `asyncio.to_thread()`.
- **`ENVIRONMENT`**: Computed as `"pyscript" if (IS_EMSCRIPTEN and importlib.util.find_spec("pyscript") is not None) else "other"`. Gates all browser DOM, `pyscript`, hydration (`_hydrate`), `ClientOnly`, `Teleport`, `Router`, and `BrowserResourcePort` behavior so server-side Emscripten follows standard SSR code paths cleanly.

### 3. Artifact Layout, Output Path Resolution, and Atomic Staging

```text
<prebuilt_dir>/                           # default: <app_package_path>/.webcompy-build
  .gitignore                              # contents: "*\n"
  prebuild.json                           # schema_version=1 manifest (NOT HTTP-served; written last)
  public/                                 # 1:1 URL mirror (directly usable as Workers Static Assets / CDN root)
    _webcompy-app-package/*.whl
    _webcompy-assets/packages/*.whl       # when wasm_serving == "local"
    _webcompy-assets/<pyscript_ver>/...   # when runtime_serving == "local"
    _webcompy-resource/<relpaths...>
    _webcompy-ui/index.css                # @import rules rewritten with ?v=<hash8>
    _webcompy-ui/*.css
    manifest.webmanifest                  # when pwa.enabled
    sw.js                                 # when pwa.enabled
    <static_files_dir files>
    <materialized StaticRoute payloads>
    index.html                            # prerendered "/" (history or hash)
    <route>/index.html                    # prerendered history routes
    404.html                              # history mode with prerender in ("static", "all")
```

- **Path Resolution & Guardrails**: Relative `WebComPyBuildConfig.prebuild_dir` / `prebuild_app(..., output_dir=...)` resolves relative to `app_package_path` (matching `dist` and `static_files_dir`); `--out` and `webcompy start --prebuilt <dir>` CLI options resolve relative to `Path.cwd()`. Resolved targets matching `/`, `Path.cwd().resolve()`, `app_package_path.resolve()`, or any ancestor of `app_package_path` or CWD raise `WebComPyCliException` before modifying the filesystem.
- **Atomic Staging**: Build outputs write into a sibling hidden staging directory (e.g., `<parent>/.<name>.staging-<pid>`), writing `prebuild.json` last, then replace any previous `<prebuilt_dir>` atomically (removing old backup only after staging succeeds). On any build or prerender failure, only the staging directory is cleaned up.
- **Self-contained `.gitignore`**: `<prebuilt_dir>/.gitignore` (`"*\n"`) matches `.webcompy_modules/.gitignore`, prevents committing build artifacts to git, and avoids interfering with Cloudflare Workers `.assetsignore` (inside `public/`), Docker `.dockerignore`, Cloud Run `.gcloudignore`, or Vercel `.vercelignore` at the repository root.

### 4. Unified `prerender` Depth, Inheritance, and Runtime Route Precedence

- **Nested Inheritance**: For route `i`, walk `router.__chains__[i].chain` from outer layout to leaf page and take the last explicit `bool` `node.page.get("prerender")` (validated with `isinstance(..., bool)` during `Router` construction); `None` defers to `build_config.prerender`.
- **Enumerable Rule**: A route is enumerable when its path parameter list is empty OR `router.__route_variants__[i] is not None` (`path_params` supplied).
- **Resolution Matrix**:

| `router_mode` | `prerender` | Materialized HTML | Build Error Condition | `ssr_enabled` | `has_404_html` |
|---|---|---|---|---|---|
| `"history"` | `"none"` | Only `effective is True` routes | `effective is True` and non-enumerable | `True` | `False` |
| `"history"` | `"static"` | All enumerable routes with `effective is not False` + `404.html` | `effective is True` and non-enumerable | `True` if any route omitted, else `False` | `True` |
| `"history"` | `"all"` | All routes + `404.html` | Any `effective is False` or non-enumerable route | `False` | `True` |
| `"hash"` / no routes | `"none"` | None | None | `True` | `False` |
| `"hash"` / no routes | `"static"` / `"all"` | `public/index.html` | Any route has `effective is False` | `False` | `False` |

- **Error Policy & PWA Order**: Build-time prerendering temporarily applies `ERROR_POLICY_KEY = "ssg"` cleanly inside per-route rendering scopes (without mutating `app`), failing fast if any component or `ErrorBoundary` raises. When `build_config.pwa.enabled` is `True`, `precache_entries_for_artifacts()` enumerates `public/` AFTER all pre-rendered HTML and `StaticRoute` files are written (using `dist_dir=None` when no HTML or materialized static routes were written, preserving existing behavior for `"none"`).
- **Zero-FOIT Static Default Rationale**: Although PR #325 lets persisted cookies and `PrePaintStyle` render without FOIT on pre-rendered static pages, `prerender` still defaults to `"none"` so existing apps relying on per-request DOM structure differences (`i18n` locale cookies, auth headers, live DB queries on initial render) keep full dynamic SSR unless opting into `"static"` or `"all"`.
- **Runtime Route Registration Order**:
  1. *(Only `serve_assets=True`)* Framework assets: `/_webcompy-app-package/{filename:path}`, local `/_webcompy-assets/packages/{filename:path}` (`wasm_serving == "local"`), local `/_webcompy-assets/{pyscript_version}/{filename:path}` (`runtime_serving == "local"`), `/_webcompy-ui/{filename:path}`, `/_webcompy-resource/{path:path}` (+ `base_url` prefix), `/manifest.webmanifest` & `/sw.js` (+ `base_url` prefix).
  2. *(Only `serve_assets=True`)* `_StaticMapRoute` O(1) route for copied static files and materialized prebuild `StaticRoute` payloads (preserving `media_type` / `cache_control` metadata).
  3. Runtime `static_routes` overrides (if supplied to `create_prebuilt_asgi_app`).
  4. Validated user ASGI `mounts` (same conflict validation as live mode; mount paths never prefixed with `base_url`).
  5. JSON-RPC routes (`app.rpc.has_procedures`: `POST` and `WebSocket`, prefixed if `base_url != "/"`).
  6. Page routes (`/{path:path}` or `/`):
     - If `serve_assets=False` and `not manifest.ssr_enabled`: **no catch-all HTML route is registered**.
     - Otherwise serve matching `manifest.prerendered_routes` from `public/` when `serve_assets=True`; else dynamically SSR when `manifest.ssr_enabled=True` (using `preloaded_loading_template=manifest.loading_template_html`, `asset_hashes=manifest.asset_hashes`, `resource_version=manifest.resource_version`); else return `public/404.html` with HTTP 404 when `serve_assets=True`, `has_404_html=True`, and `"text/html"` in `Accept`.

### 5. `PrebuildManifest`, `--emit-python`, and O(1) Startup Checks

- **`PrebuildManifest` (`webcompy_server/_prebuild.py`)**: Frozen dataclass (`schema_version = 1`) holding all serialized fields plus optional runtime-only `prebuilt_dir: Path | None` and `embedded_resources: Mapping[str, bytes] | None` (never written into `prebuild.json`). Includes `resource_version: str | None` for `<meta name="webcompy-resource-version">` (PR #323), `asset_hashes`, `wasm_asset_files` (`{pkg_name: wheel_filename}` used both for `py-config` URLs and allow-list enforcement), `static_routes: tuple[PrebuildStaticRouteMeta, ...]`, and `loading_template_html: str | None`.
- **`--emit-python <path>`**: Rejects paths inside `app_package_path` with `WebComPyCliException` (prevents `_wheel_builder.py` from packing build manifests into browser wheels). Emits a single Ruff/Pyright-clean public symbol `PREBUILD: PrebuildManifest` (`__all__ = ["PREBUILD"]`, avoiding `_`-prefixed module or symbol names that trigger `PLC2701`/`reportPrivateUsage`, and avoiding split `MANIFEST` + `RESOURCE_PORT` exports that encourage sharing a mutable port across requests). With `embed_resources=True` (default), resource bytes are encoded via `base64` with `stderr` warnings above 256 KiB per file or 1 MiB total.
- **Startup Checks (`O(1)`)**: Reject with `WebComPyException` if `schema_version != 1`, `pyscript_version != PYSCRIPT_VERSION`, `base_url != app.config.base_url`, `serve_assets=True` without `public/` or expected `.whl` files, or invalid `loading_template_html`. Warn via `_logger.warning` on `webcompy_version` patch/minor mismatch. Never run SHA-256, lockfile generation, network calls, disk writes, or `sys.exit()`.

### 6. Request-Scoped `ResourcePort` Isolation

- `ServerResourcePort(..., cache: bool = False)` keeps `cache=False` default (`resource-port/spec.md` uncached guarantee). When `cache=True` (enabled automatically for disk-backed prebuilt servers), instances share a read-only/append byte cache `_shared_cache` while `.fresh()` constructs a fresh `_recorded: dict[str, bytes]` accumulator per request.
- `InMemoryServerResourcePort(resources, allow_list)` backs `PREBUILD.embedded_resources` with zero filesystem I/O and fresh `_recorded` per `.fresh()` clone.
- `_RecordingResourcePortAdapter(inner)` wraps user-supplied `resource_port` instances lacking `.fresh()` / `get_recorded_resources()` inside `ServerRenderContext` so `collect_transfer_data()` never drops or leaks recorded resources across requests.

## Risks / Trade-offs

- **[Large `--emit-python` bundles hitting Cloudflare Workers compressed worker limits]** -> Mitigation: Emit `stderr` warnings when embedded resources exceed 256 KiB individually or 1 MiB in aggregate, and support `--no-embed-resources` paired with custom `resource_port=...` (e.g., R2 / `env.ASSETS`).
- **[Runtime `base_url` immutability]** -> Trade-off: `PrebuildManifest` validates `manifest.base_url == app.config.base_url` strictly instead of rewriting HTML/PWA manifests/WASM links on the fly, avoiding hard-to-debug base-path skew. Mitigation: Error message instructs rebuilding per environment `base_url`.
- **[Default `httpx` external TCP fetch unavailable on Cloudflare Workers Python]** -> Mitigation: Self-site fetches use pure-Python `httpx.ASGITransport` and continue to work; documentation guides users performing external `https://` requests during SSR on Workers to pass `ServerFetchPort(external_client=...)` or `FetchMiddleware`.
- **[`prerender="none"` default preserves SSR safety]** -> Trade-off: Developers wanting pre-rendered static pages must explicitly configure `prerender="static"` or `"all"` (or `--prerender`), avoiding silent static freezing of `i18n` / auth / dynamic routes.
