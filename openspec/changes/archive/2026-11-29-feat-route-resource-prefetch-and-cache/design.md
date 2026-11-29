# Design

## Context

See `proposal.md` (`Why`) for motivation. Measurements and code inspection on `main` show three gaps along the resource fetch path:

1. **Prefetch coverage**: `TypedRouterLink` (`packages/webcompy/src/webcompy/router/_link.py`) currently binds `"mouseenter": self._on_mouseenter`, which resolves only `LazyComponentGenerator._preload()`. Neither keyboard `focus` nor page-required resources (`docs_app/documents/*.md`) are prefetched before click. Meanwhile, `BrowserResourcePort` (`packages/webcompy/src/webcompy/ports/_browser/_resource.py`) stores `_preloaded: dict[str, bytes]` after completion, but does not deduplicate concurrent in-flight fetches if `preload()` and `load_text()` run concurrently (hover immediately followed by click).
2. **Cache lifetime & versioning**: `docs_app/static/_headers` configures `immutable` caching only for `/_webcompy-assets/*` and `/_webcompy-app-package/*`. Unversioned `/_webcompy-resource/*` files therefore serve with `Cache-Control: public, max-age=0, must-revalidate` on Cloudflare Pages (observed 220–250 ms on edge misses, up to 372 ms on production) and `max-age=3600` in `_server.py` without content hashes. Crucially, `generate_app_version()` in `packages/webcompy-cli/src/webcompy_cli/_utils.py:69-72` defaults to `"0.0.0"`, so `app_version` cannot be used as a cache buster.
3. **Coordination note**: Both this change and `fix-router-view-async-swap` touch `packages/webcompy/src/webcompy/router/_router.py` and `openspec/specs/router/spec.md`. Recommended landing order is `fix-router-view-async-swap` first, then rebase `feat/route-resource-prefetch-and-cache` onto updated `main` before implementation and spec sync.

## Goals / Non-Goals

**Goals:**
- Deduplicate concurrent `BrowserResourcePort` fetches per path so hovering or focusing a link and clicking milliseconds later issues at most one HTTP GET.
- Allow any WebComPy application to declare `resources: Sequence[str]` on `RouterPage` entries (including nested parent/child chain entries) and preload both lazy modules and declared resources on `RouterLink` hover (`mouseenter`) and focus (`focus`).
- Provide a real content-derived SHA-256 version digest (`resource_version`) for production/SSG builds, propagate it cleanly to `BrowserResourcePort` without altering `TransferPayload` schema v3 or triggering hydration mismatches, and enable `public, max-age=31536000, immutable` on versioned resource requests and `docs_app/static/_headers`.

**Non-Goals:**
- Shipping per-file resource hash maps inside every generated HTML file (~3 KB × 80 pages).
- Modifying `AppDocumentRoot._init_node()` attribute-filtering rules or polluting `AppDocumentRoot`'s VDOM attributes.
- Adding `?v=` to user-facing URLs such as `/llms.txt` or `/documents/<category>/<slug>.md`.

## Decisions

### 1. In-Flight Fetch Deduplication in `BrowserResourcePort`
- **Decision**: Add `self._inflight: dict[str, _InflightFetch] = {}` to `BrowserResourcePort.__init__` (`packages/webcompy/src/webcompy/ports/_browser/_resource.py`), where `_InflightFetch` holds an `asyncio.Event`, result bytes, optional `ResourceNotFoundError`, and a `cancelled` flag. Both `_fetch_bytes(path)` and `preload(paths)` route through this leader/follower singleflight path without spawning bare `asyncio.create_task()` / `ensure_future()` tasks (complying with `async-scheduler/spec.md`):
  1. Return `self._preloaded[path]` immediately if already cached.
  2. Look up `existing = self._inflight.get(path)`. If present, `await existing.event.wait()`: if `existing.cancelled` is `True`, loop and retry as a fresh leader; if `existing.error` is set, re-raise it; otherwise return `existing.content`.
  3. Otherwise register a new `_InflightFetch` entry as leader, validate `FETCH_PORT_KEY` (raising `ResourceNotFoundError` if absent), and `await fetch_port.fetch(self._resource_url(path))`. Validate `response.ok` (populating `entry.error` and raising `ResourceNotFoundError` on error/non-2xx), store `self._preloaded[path] = response.content` and `entry.content = response.content`, and in `finally` pop `self._inflight[path]` (if still matching `entry`) and call `entry.event.set()`.
  4. `preload(paths)` validates each path, skips if `_decode_payload(path) is not None` or `path in self._preloaded`, and awaits `_fetch_bytes(path)` inside `try ... except Exception as exc: _logger.warning(...)` (preserving spec guarantees: non-fatal on missing resources, while `load_text`/`load_bytes` await `_fetch_bytes(path)` directly and propagate `ResourceNotFoundError`).
  5. Cancellation safety: Because followers only await `entry.event.wait()`, cancelling a follower (e.g., superseded route cancellation) never aborts the active `fetch_port.fetch()` leader request priming `_preloaded`; if a leader is itself cancelled, `entry.cancelled = True` + `entry.event.set()` immediately wakes any waiting followers so they can retry cleanly.
- **Alternatives rejected**:
  - *`asyncio.create_task()` + `asyncio.shield()`*: Violates the framework `No bare asyncio scheduling` invariant outside `AsyncSchedulerPort` and risks unhandled-task-exception warnings if not carefully drained.
  - *Relying solely on browser HTTP cache*: Fails when concurrent Python awaits call `FetchPort.fetch()` before the first HTTP response headers arrive, issuing 2 real HTTP requests.

### 2. Declarative `RouterPage.resources` & `Router.preload_route(path)`
- **Decision**:
  - Extend `RouterPage` in `packages/webcompy/src/webcompy/router/_pages.py` (`total=False`) with `resources: Sequence[str]` (or `list[str] | tuple[str, ...]`, keeping typing consistent with `children: list["RouterPage"]` — `Sequence[str]` is covariant-friendly for callers).
  - Update `Router` (`packages/webcompy/src/webcompy/router/_router.py`):
    - Add a helper `_resolve_chain_for_path(self, path: str) -> tuple[RouteNode, ...] | None` (normalizing `base_url` if in history mode and matching `self.__routes__` / `self.__chains__`, returning the full chain so parent layout AND child page lazy modules/resources are included).
    - Implement `preload_route(self, path: str) -> None` (with public docstring per `api-docstrings/spec.md`):
      - Match the chain for `path`. Return early on no match.
      - For each `node` in chain: if `isinstance(node.component, LazyComponentGenerator)` and not resolved/errored, call `node.component._preload()`. Collect `node.page.get("resources", ())`, deduplicating order-preservingly.
      - If collected resources is non-empty: inject `RESOURCE_PORT_KEY` and `ASYNC_SCHEDULER_PORT_KEY` with `default=None`; in browser runtime (`ENVIRONMENT == "pyscript"` or when port + scheduler exist — note: check how `ResourcePort.preload()` behaves on server: `ServerResourcePort.preload()` is a spec-defined no-op, and checking `scheduler` avoids unnecessary server tasks in SSR! Even cleaner: gate background resource preload scheduling to `ENVIRONMENT == "pyscript"` so SSR static link rendering never schedules dummy resource preload tasks, while unit tests can either test `preload_route` with fake `ENVIRONMENT` / port or explicitly inject browser-like conditions; verify test strategy clearly in `tasks.md`).
      - Keep `_get_component_for_path(path)` working unchanged for backward compatibility (documented in `router/spec.md` L154).
  - Update `TypedRouterLink` (`packages/webcompy/src/webcompy/router/_link.py`):
    - Bind `events={"click": self._on_click, "mouseenter": self._on_preload_trigger, "focus": self._on_preload_trigger}` in both `__init__` and `_refresh`.
    - `_on_preload_trigger` reads `to_path` (resolving `path_params` if present via `self._target_path()`!), strips query/hash, and calls `self._router.preload_route(path)`. Note: using `self._target_path()` (with `path_params` formatted) instead of raw `to` also fixes dynamic routes like `to="/users/{id}"`!
- **Alternatives rejected**:
  - *`docs_app`-only DOM event delegation*: Misses non-sidebar links (`RouterLink` inside Markdown/cards/Next-Prev pager/DocsSearch), duplicates manifest lookup logic outside the router, and leaves other WebComPy apps without link-level resource prefetching.

### 3. Aggregate Resource Version Digest (`?v=<hash>`) & HTML Transport
- **Decision**:
  - In `packages/webcompy-cli/src/webcompy_cli/_build.py`, add `_compute_resource_version(app_package_path: pathlib.Path, resource_allow_list: frozenset[str]) -> str | None`:
    - If `resource_allow_list` is empty, return `None`.
    - Hash sorted `(rel_path, sha256(file_bytes).hexdigest())` pairs with `hashlib.sha256` and take `[:8]` (same 8-char lowercase hex convention as `_compute_asset_hashes()`). Deterministic across rebuilds when content is unchanged, invalidates whenever any allow-listed resource file is added, removed, renamed, or modified.
    - Populate `BuildArtifacts.resource_version` only when `not dev_mode` (`None` in `dev_mode=True`).
  - Pass `resource_version=None if artifacts.dev_mode else artifacts.resource_version` from `_server.py` (`html_generator` `partial`) into `generate_html()` / `_generate_html_impl()` (`packages/webcompy-server/src/webcompy_server/_html.py`).
  - Inside `_generate_html_impl`, when `resource_version` is non-empty (`not dev_mode` and non-`None`), append `_HtmlElement("meta", {"name": "webcompy-resource-version", "content": resource_version})` inside `<head>` alongside `<meta name="color-scheme" content="light dark">` (`_html.py:843`).
    - Why `<head><meta name="webcompy-resource-version" ...>` instead of `#webcompy-app` attribute or `TransferPayload`?
      1. `AppDocumentRoot._init_node()` strips attributes outside `("id", "aria-busy", "inert", "webcompy*")` on the mount node during hydration, whereas static `<meta>` elements in `_generate_html_impl` are untouched by `AppDocumentRoot` and `HeadElement`.
      2. Works identically for BOTH `prerender=True` and `prerender=False` (`<script id="__webcompy_data__">` is only emitted when `prerender=True`).
      3. Preserves `TransferPayload` `CURRENT_TRANSFER_VERSION = 3` untouched and adds only ~62 bytes to HTML.
  - In `BrowserRenderContext._register_ports()` (`packages/webcompy/src/webcompy/app/_render_context.py`), query `meta[name="webcompy-resource-version"]` via `DOM_PORT_KEY` (only when `dom_port` is present; use `getattr(meta_el, "getAttribute", None)` / `content` attribute safely), strip whitespace, and pass `resource_version=version` to `BrowserResourcePort(self._config.base_url, resource_version=version)`.
  - In `BrowserResourcePort(base_url: str, *, resource_version: str | None = None)`:
    - Optional keyword-only `resource_version: str | None = None` preserves 100% backward compatibility with existing callers/tests constructing `BrowserResourcePort(base_url)`.
    - `_resource_url(path)` returns `f"{self._base_url}/_webcompy-resource/{path}?v={self._resource_version}"` when `self._resource_version` is a non-empty string, else `f"{self._base_url}/_webcompy-resource/{path}"`.

### 4. Server & Static Hosting Cache Headers (`_server.py` & `docs_app/static/_headers`)
- **Decision**:
  - In `packages/webcompy-cli/src/webcompy_cli/_server.py` (`send_resource`):
    - `artifacts.dev_mode == True`: `Cache-Control: no-cache, must-revalidate` (unchanged).
    - `artifacts.dev_mode == False` AND `request.query_params.get("v")`: `Cache-Control: public, max-age=31536000, immutable`.
    - `artifacts.dev_mode == False` AND no `v` query param: keep `Cache-Control: public, max-age=3600` (safe fallback for unversioned manual requests and existing tests).
  - In `docs_app/static/_headers`:
    - Add `/_webcompy-resource/*` rule with `Cache-Control: public, max-age=31536000, immutable`. Because Cloudflare Pages / `docs_app` SSG always builds in `dev_mode=False` (`webcompy generate`), every browser fetch from `BrowserResourcePort` carries `?v=<8char-hash>`, making `immutable` completely safe across deployments while keeping root HTML / `/llms.txt` / `/documents/*.md` revalidated!

### 5. `docs_app` Manifest Wiring (`docs_app/docs_manifest.py`)
- **Decision**:
  - Add `resources: NotRequired[list[str]]` to `DocsPageEntry`.
  - Add `"resources": ["documents/ui_primitives.md"]`, `"resources": ["documents/overlay.md"]`, `"resources": ["documents/disclosure.md"]` to the 3 component-backed doc entries in `DOCS_SECTIONS`.
  - In `route_children()` (`docs_app/docs_manifest.py`), populate `"resources"` on each generated `RouterPage` from `[entry["source"]]` (when `"source"` is set) and/or `list(entry["resources"])` (when `"resources"` is set). Leave `DOCS_INDEX` (`/documents`) unchanged (it renders `DocumentHomePage` with zero `.md` loads).
  - Note: Check `docs_app/_llms.py` compatibility (`_extract_page_sources` resolves `source` first and falls back to AST — unaffected by adding `resources` on component entries; keep `"source"` omitted on those 3 entries if existing manifest tests assert `xor("source", "component")` in `docs-site-documents/spec.md`!). Reading `docs-site-documents/spec.md:11`: *"exactly one of `source` (Markdown resource path, relative to the app package) or `component` (`"module:Attr"` lazy reference)"* — adding an optional `resources` list preserves that `xor("source", "component")` rule!

## Risks / Trade-offs

- **[Any resource edit changes the aggregate `resource_version` digest across all resource URLs]** → Since resources are fetched individually on demand (and typically small text/assets cached per path), invalidating the 8-char query tag per deployment cleanly guarantees zero stale reads while costing 0 extra HTML bytes compared to an 80-entry per-file map.
- **[Cloudflare Pages `_headers` matches `/_webcompy-resource/*` regardless of query string]** → In production (`docs_app`), `BrowserResourcePort` is the consumer of `/_webcompy-resource/*` and always appends `?v=<hash>`. Direct document URLs for humans/LLMs are `/documents/<category>/<slug>.md`, NOT `/_webcompy-resource/*`, so clean `.md` URLs remain unaffected by `_headers`.
- **[Hovering rapidly over sidebar lists could trigger extra small fetches]** → Only `RouterLink` hover/focus triggers `preload_route`, fetching a few KB of Markdown lazily per focused/hovered link rather than all 79 at boot. In-flight deduplication prevents duplicate requests.
- **[Merge coordination with `fix-router-view-async-swap`]** → Both touch `router/spec.md` and `webcompy/router/_router.py`. Rebase `feat/route-resource-prefetch-and-cache` onto `main` after `fix-router-view-async-swap` lands before implementing/syncing.
