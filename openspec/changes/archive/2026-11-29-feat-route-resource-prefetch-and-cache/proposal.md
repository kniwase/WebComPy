# Proposal

## Why

After `docs_app` switched to `resource_transfer="used"` to keep static HTML compact, navigating client-side to any unvisited documentation page requires an on-demand `fetch()` to `/_webcompy-resource/documents/<name>.md`. Today, `RouterLink` only preloads lazy Python modules on `mouseenter` (ignoring keyboard `focus` and declarative route resources), `BrowserResourcePort` lacks in-flight request deduplication (so hovering immediately before clicking issues duplicate network fetches), and `/_webcompy-resource/*` responses are neither content-versioned nor configured for `immutable` edge caching in `docs_app/static/_headers` (producing `max-age=0, must-revalidate` and 200–370 ms cold edge hits on Cloudflare Pages).

## What Changes

- **Route Resource Preloading on Link Hover & Focus (`router`, `docs-site-documents`)**:
  - Extend `RouterPage` with an optional `resources: Sequence[str]` field declaring package-relative resource paths needed by the route.
  - Add `Router.preload_route(path)` (preloading both matching `LazyComponentGenerator` chain nodes and declared `resources` via `ResourcePort.preload()` and `AsyncSchedulerPort` in browser environments) and update `RouterLink` to trigger preloading on both `mouseenter` and `focus`.
  - Wire `docs_app/docs_manifest.py` so every documentation route (both Markdown-sourced entries and the 3 component-backed UI doc entries) declares its Markdown resource path in `resources`.
- **In-Flight Fetch Deduplication (`resource-port`)**:
  - Track active fetch tasks per resource path in `BrowserResourcePort` (`_inflight`) so concurrent `preload()` and `load_text()` / `load_bytes()` calls share a single HTTP request and populate `_preloaded` once resolved.
- **Aggregate Resource Content Versioning & Immutable Caching (`cli`, `resource-port`, `docs-site-documents`)**:
  - Compute a deterministic 8-character lowercase hexadecimal SHA-256 digest across all allow-listed resources when building production/SSG artifacts (`dev_mode=False`), emit `<meta name="webcompy-resource-version" content="<hash>">` in generated HTML (omitted in `dev_mode=True`), and pass `resource_version` to `BrowserResourcePort`.
  - Append `?v=<resource_version>` in `BrowserResourcePort` when `resource_version` is present so versioned fetches cleanly bust CDN/browser caches across deployments.
  - Serve `Cache-Control: public, max-age=31536000, immutable` from `_server.py` for `/_webcompy-resource/{path}` requests carrying a non-empty `v` query parameter in `mode="prod"` (preserving `max-age=3600` for unversioned `prod` requests and `no-cache, must-revalidate` in `dev` mode), and configure `/_webcompy-resource/*` as `public, max-age=31536000, immutable` in `docs_app/static/_headers`.

## Capabilities

### New Capabilities

(None)

### Modified Capabilities

- `router`: Support optional `RouterPage.resources` declarations and preload both lazy components and route resources on `RouterLink` hover (`mouseenter`) and keyboard focus (`focus`).
- `resource-port`: Deduplicate concurrent in-flight fetches in `BrowserResourcePort` across `load_text`/`load_bytes`/`preload`, and support optional `resource_version` query parameter (`?v=<version>`) appending.
- `cli`: Compute a deterministic aggregate digest for production/SSG application resources, emit `webcompy-resource-version` metadata in generated HTML, and serve versioned `/_webcompy-resource/*` responses with `immutable` cache headers in prod mode.
- `docs-site-documents`: Declare route Markdown resources in `docs_app/docs_manifest.py` for link prefetching and mark `/_webcompy-resource/*` as `immutable` in `docs_app/static/_headers`.

## Known Issues Addressed

- **Tracked issues**: None of the open items under `openspec/config.yaml` Known Issues are resolved by this change.

## Non-goals

- Prefetching external third-party URLs or `<a href="/llms*.txt">` non-router static download links.
- Eagerly preloading all 79 Markdown documents on initial page mount (which would negate the bandwidth savings of `resource_transfer="used"`).
- Modifying `TransferPayload` schema version (`CURRENT_TRANSFER_VERSION = 3`) or embedding per-file resource hash maps into HTML.
- Eliminating `RouterView` blank frames during async setup (`fix-router-view-async-swap`) or optimizing Markdown/element rendering (`perf-markdown-and-element-rendering`).

## Impact

- **Core Runtime (`packages/webcompy`)**: `webcompy/ports/_browser/_resource.py`, `webcompy/app/_render_context.py`, `webcompy/router/{_pages.py,_router.py,_link.py}`.
- **Server & CLI (`packages/webcompy-server`, `packages/webcompy-cli`)**: `webcompy_server/_html.py`, `webcompy_cli/_build.py`, `webcompy_cli/_server.py`.
- **Docs App (`docs_app`)**: `docs_manifest.py`, `static/_headers`, generated `documents/api_*.md` if public docstrings change.
- **Tests**: `tests/test_browser_resource_port.py`, `tests/test_router_link.py`, `tests/test_build_artifacts.py`, `tests/test_docs_page.py`, `e2e/docs/test_resource_transfer.py`.
