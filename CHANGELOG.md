# Changelog

All notable changes to WebComPy are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
and [PEP 440](https://peps.python.org/pep-0440/) (including pre-releases such as
`0.0.14rc1`); while the major version is `0`, breaking changes increment the minor version.

Each released version gets one dated section (`## [X.Y.Z] - YYYY-MM-DD`, newest
first) added by its release pull request (`chore/release-<version>`). Combined
with tag absence on `origin`, the section acts as the Release Intent Gate for
automated PyPI publication and `v<version>` tagging; GitHub Release pages are
authored manually from those tags. Merging commits without a new untagged
version section performs no release.

## [Unreleased]

## [0.0.23] - 2027-01-02

### Breaking Changes

- Replaced the legacy `scoped_style` / `reactive_scoped_style` / `css_text` / `webcompy-cid-*` styling infrastructure and `class_name` / `class_<part>` UI props with pure-Python `webcompy.css` (`css()`, `css.raw()`, `CssClass`, `StyleSheet`, `GlobalStyleSheet`, `keyframes()`), per-`RenderContext` Critical CSS (`<style data-webcompy-css>`), a fixed 6-layer CSS cascade (`reset, tokens, layout, components, prose, app`), and unified `cls` / `cls_<part>: ClassValue` styling hooks (#396).
- Removed the legacy `polyscript.xworker` / `"wc_init"` fallback from `webcompy.worker.run_worker()`; browser Web Workers now require `globalThis.__webcompy_worker_host__` and its `controlPort` and fail closed with `WebComPyException` when absent (#415).

### Added

- Added 2nd-generation design tokens, theme presets, `layout.css`, and expanded `webcompy.ui` to 84 headless/themed components spanning foundational controls, interactive parameter inputs (`ClipboardPort`, numeric/range `:bind` fixes), workbench overlays, `SplitPane`, `DataTable`, `Pagination`, `Stat`, `KeyValue`, `EmptyState`, `Chip`, `Figure`, `Math`, `Markdown`, `JsonViewer`, `StatusBox`, advanced navigation/input controls, streaming chat UI, XML namespace propagation with SVG chart components and media players, `DataEditor`, `Pills`, temporal inputs, `Feedback`, `LinkButton`, and `MenuButton` (#398, #399, #400, #402, #403, #404, #405).
- Added the lazily loaded imperative UI builder `webcompy.flow` via PEP 562 (`@define_flow_component`, flow widgets, layout primitives, and reactive session rerun) (#406).
- Added bundled, content-hashed UI and static CSS assets with immutable HTTP caching (#411).
- Added the UI Components documentation showcase covering all 84 components and two live demos, the two-track Guides hub, Basic Usage Flow UI guide, and four-step Flow UI tutorial (#408, #412, #413).

### Changed

- Refreshed front-door READMEs (`README.md`, `README.ja.md`, package READMEs), positioning guides (`What is WebComPy?`, `Why WebComPy?`, `Installation`, `Quickstart`), `llms_preamble.md`, contributor docs, and Pyodide terminology, and cleaned up obsolete PyScript/PyWorker test helpers (#414, #415).
- Stabilized CI E2E runs with hybrid local/routed Pyodide caching and download retries (#397).

### Fixed

- Resolved UI QA and visual layout issues across form controls, overlays, styles, `ajax.Response`, table wrapping, Streamlit demo ordering, collapsed sidebar toggling, and showcase demos (#407, #409, #410).

## [0.0.22] - 2026-12-27

### Breaking Changes

- Consolidated the six workspace distributions down to four (`webcompy`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`): absorbed `webcompy-data` into lazy `webcompy.data` (`webcompy_data` → `webcompy.data`, `webcompy_data.testing` → `webcompy.data.testing`) and `webcompy-data-server` into `webcompy_server.data` (`webcompy_data_server` → `webcompy_server.data`, `webcompy_data_server.testing` → `webcompy_server.data.testing`, `webcompy-data-server[arrow]` → `webcompy-server[arrow]` / `webcompy[arrow]`), renamed the connector entry-point group from `webcompy_data.connectors` to `webcompy_server.data.connectors`, and retired separate `webcompy_data.zip` demo/build archives (#390).
- Unified the lowercase Python HTML DSL (`ElementFactory`, lowercase tag factories, `slot`, `SlotEntry`) in `webcompy.elements` and removed `webcompy.html`, `webcompy.elements.html`, and the `"html"` export from `webcompy`; moved uppercase HTML tag factories (`A`–`WBR`, `BR`, `TEXT`) and raw element helpers (`create_element`, `event`, `noderef`, `break_line`, `EventKey`, `DomNodeRefKey`, `PreserveChildrenKey`, `preserve_children_key`) into lazily loaded `webcompy.elements.raw` (#391).

### Changed

- Pruned `webcompy/ui/` from non-UI worker framework archives (`worker_fw_archives`) via static AST inspection in split-zip builds, and migrated scaffolding templates, deployment blueprints, demos, docs, API reference, and `llms.txt` to the 4-package layout and unified `webcompy.elements` DSL (#390, #391).

### Fixed

- Fixed a demo iframe boot race in `docs_app/static/_demos/standard.html` by waiting for both `#wc-manifest` and the parent runtime module script before booting (#390).

## [0.0.21] - 2026-12-26

### Added

- Added the expression-based Python HTML DSL (`webcompy.html` and lowercase `webcompy.elements.html` factories) with `tag(**attrs)[children]` construction, void factories, reactive `cls`/`style` dicts, directive keywords (`on_*`, `bind=`, `ref=`, `preserve_children=`, `key=`), recursive child flattening, unified `slot()` projection, deferred component setup, and static `.pyi` stubs (#383).
- Added `with reactive_view:` / `with reactive_view() as h:` / `@reactive_view` AST desugaring for reactive conditionals and list comprehensions in component render functions (#384).
- Added the optional `on_click=` side-effect hook parameter on `RouterLink` (`TypedRouterLink`) with sync/async handler support and framework event-error routing, and declared an explicit public `TEXT` stub in `elements/html/__init__.pyi` (#388).

### Changed

- Adopted `webcompy.html` and `reactive_view` across project scaffolding templates (`webcompy init`), runnable demos, deployment templates, guides, API reference, and `llms.txt` documentation (#385, #386).

### Fixed

- Guarded hydration node adoption against already-claimed DOM nodes and adopted prerendered anchors / claimed SSR blocks in async component `Teleport` elements (#387).
- Hardened mutation testing gates, resolved core/CLI bugs, and removed remaining legacy PyScript terminology (#381).

## [0.0.20] - 2026-12-22

### Added

- Added the decorator-based router API with `SubRouter`, lazy route compilation, path-derived custom element naming, `not_found` fallback, and verb-named navigation hook registration (#373).
- Added the TypeScript host runtime foundation under `runtime/` with prebuilt `pre-paint.js`, `main.js`, and `worker-entry.js` bundles, the `#wc-manifest` v2 contract, and a dedicated Pyodide worker host (#376).
- Added opt-in self-contained single-file HTML output (`WebComPyBuildConfig.single_file = True` / `webcompy generate --single-file`) that embeds runtime JS, `@import`-expanded framework CSS, `#wc-manifest`, and Base64 `inline:` archives into a single standalone `dist/index.html` backed by CDN Pyodide (#378).

### Changed

- Cut over from PyScript bootstrapping to direct Pyodide `314.0.3` loading via the TypeScript host runtime, introduced the three-value `ENVIRONMENT` API (`browser-main` / `browser-worker` / `server`), bumped lockfile/prebuild schemas, and preserved Strict CSP for standard builds (#377).

### Removed

- Removed the experimental `runtime_mode="micropython-worker"` hybrid runtime, the MicroPython main-thread renderer, the Remote DOM protocol, and worker-hosted app rendering (#375).

## [0.0.19] - 2026-12-19

### Added

- Added the `webcompy-data` package with declarative data contracts, `DataSource` DI, L1/L2 SWR cache, `SqliteWorkerConnection` backed by IndexedDB persistence, `TableSyncSpec`, and fake/test utilities (#369).
- Added the `webcompy-data-server` package with `connections.toml` 3-tier configuration, `ServerCacheStore`, `DataServerPlugin`, PEP 249 `DBAPIConnection`, and `AsyncClientConnection` (#370).
- Added local-first Blob object URL, file reading, and download client ports plus `use_indexed_db` with main-thread and worker-native binary `IndexedDBPort` support (#365, #366).
- Added WCPB v1 binary RPC transport, binary streaming, and network port extensions (#367).
- Added server RPC request context, hierarchical DI, subscription isolation, and CLI secret guard support (#364).
- Added headless and themed `FileInput` and `FileDropzone` components (#368).
- Added `webcompy-data` and `webcompy-data-server` guides, a live local SQLite analytics showcase, dual-mode E2E coverage, and FastAPI/Aurora, Cloudflare D1, and Snowpark Container Services deployment templates (#371).

## [0.0.18] - 2026-12-14

### Added

- Added `WorkerPoolExecutor`, `WorkerFuture`, `as_completed`, and `use_worker_executor()` backed by the built-in `"__webcompy_executor__"` worker for parallel CPU tasks in Web Workers (#357).
- Added hierarchical `WorkerServer` DI scopes, multi-channel multiplexing, and `inject_worker_peer()` P2P `MessageChannel` worker-to-worker transport (#353).
- Added experimental opt-in `runtime_mode="micropython-worker"` pairing a MicroPython main-thread renderer (`webcompy._mpy_renderer`) with a Dedicated Pyodide App Worker (`WorkerAppRenderContext`), UI IR / JSONL v1 DOM protocol, advanced browser port parity (storage, cookies, media queries, scroll restoration, transitions, custom elements, async `DomNodeRef.get_bounding_client_rect()`, clipboard, and `File`/download bridges), CLI/server/`prebuild` integration, Hybrid Runtime guide, and `/documents/examples/hybrid-runtime` showcase (#354, #355, #356, #358, #359, #360, #361).

### Changed

- Separated `ContextVar`-scoped live-client detection (`webcompy.utils.is_live_client()` / `RenderContext.is_live_client`) from main-thread PyScript FFI detection (`ENVIRONMENT == "pyscript"`) and worker runtime detection (`IS_WORKER`) (#352).

## [0.0.17] - 2026-12-10

### Added

- Added layered Web Worker PyScript configuration merging (`WebWorker(..., inherit_config=True)`), `<meta name="webcompy-worker-configs">` metadata delivery, and lazy/eager split-entrypoint resolution helpers (`InProcessWorkerPort(resolve_entrypoints=True)`, `register_entrypoint`) (#347).
- Added per-worker dependency isolation via `WebComPyBuildConfig.workers` and `WorkerBuildConfig(dependencies=..., dependencies_from=...)`, generating `worker_{slug}_deps-*.zip` archives, lockfile v2 `"workers"` sections, `PrebuildManifest` worker fields, and PWA precache deferral while preserving zero-`micropip` main-thread startup (#348).
- Added `WorkerBuildConfig.package_path` for external pure-Python worker packages (including `uv` workspaces), with non-importing `pyproject.toml` dependency extraction, static AST entrypoint validation, and `webcompy start --dev` directory watching (#349).
- Added worker dependency isolation guides, the live `/documents/examples/worker-matplotlib` demo (zero-`micropip` main thread with Matplotlib running in a `PyWorker`), and E2E coverage (#350).

## [0.0.16] - 2026-12-08

### Added

- Added first-party PyScript Web Workers support (`webcompy.worker`: `WebWorker`, `WorkerRegistry`, `WorkerClient`, `WorkerServer`, `use_worker`, `run_worker`, and `IS_WORKER`) with typed JSON-RPC 2.0 (`Procedure`, `StreamingProcedure`, `batch`, `notify`), zero-copy Transferable binary framing (`bytes` / `bytearray` / `memoryview`), DI-scoped pooling, and headless `InProcessWorkerPort` / `TestRenderer.worker_port` testing (#339, #342).
- Added CLI, dev/prod server, SSG, `prebuild`, and PWA integration for Web Workers via `app.workers.register(...)` and automatic `/_webcompy-worker/` bootstrap generation and packaging (#343).
- Added the Web Workers conceptual guide, live Pyodide Web Worker Showcase example, updated server/CLI/PWA/RPC documentation, and E2E coverage (#344).

### Performance

- Optimized the Pyodide cold-start boot path to reduce browser initialization latency (#337).

### Fixed

- Fixed `Teleport` live DOM anchoring, proxy-safe DOM node equality (`JsProxy` / `JsNull` / falsy live elements), and remote-target foreign sibling preservation so opening overlays targeting `document.body` never removes `<script type="py" config="...">` (#345).

## [0.0.15] - 2026-12-04

### Fixed

- Fixed borrowed-proxy errors in standalone PyScript apps by proxying browser timer and animation-frame callbacks.
- Fixed `webcompy init` creating `static/` at the project root instead of `app/static/`.
- Updated the standalone PyScript HTML example in `README.md` and `README.ja.md`.

## [0.0.14] - 2026-12-04

Major release introducing a four-package architecture, modernized Signal reactivity and component APIs, full SSR/SSG hydration, and first-party UI, RPC, and testing tooling. See https://webcompy.net/documents/ for full documentation.

### Breaking Changes

- **Runtime requirements**: Raised minimum Python version to 3.12+ (supporting through 3.14) and migrated from PyScript `alpha` to PyScript `2026.7.3` (Pyodide `314.0.3`).
- **Four-package split**: Split server, CLI, and testing tools out of `webcompy` into lockstep packages `webcompy-server`, `webcompy-cli`, and `webcompy-testing` (also available as `webcompy[server]`, `webcompy[cli]`, and `webcompy[testing]`).
- **Signals & components**: Replaced `webcompy.reactive` (`Reactive`) and `AsyncComputed` with `webcompy.signal` (`Signal`, `Computed`, `effect`, `snake_case` setup composables) and `AsyncResult`; removed class-style components in favor of `@define_component()` custom elements.
- **Configuration**: Replaced `WebComPyConfig` with separated `WebComPyAppConfig` (browser) and `WebComPyBuildConfig` / `WebComPyServerConfig` (build and server).

### Highlights

- **Fine-grained reactivity & hydration**: Push/pull `Signal` graph with direct DOM updates, SSR-to-browser state transfer (`use_state`, `use_async_result`), and full DOM hydration.
- **Core architecture**: Scoped dependency injection (`provide`/`inject`), plugin system (`WebComPyPlugin`), keyed list reconciliation (`repeat`), `ErrorBoundary`, `Suspense`, `ClientOnly`, `Teleport`, and `Transition`.
- **Templates, routing & data**: HTML and CommonMark/GFM Markdown templates, nested/lazy routing with guards, reactive forms (`use_form`, `:bind`), browser storage, typed `HttpClient` with middleware, SSE/WebSocket composables, typed JSON-RPC 2.0, and i18n.
- **UI toolkit & styling**: First-party headless and themed UI components with CSS design tokens, nested scoped CSS, and zero-FOIT theme persistence.
- **Server, CLI & testing**: `prebuild`, `lock`, and `inspect` CLI commands, FastAPI/Starlette ASGI integration, standalone offline builds, PWA support, `llms.txt` documentation endpoints, and `webcompy-testing` (`TestRenderer`, ASGI client, PyScript browser test runner).
