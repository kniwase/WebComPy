## Why

WebComPy currently serves `/_webcompy-ui/index.css` with seven `@import url("./...")` directives and rewrites framework and static CSS URLs using `?v=<hash>` query strings while shipping unhashed filenames under `/_webcompy-ui/` and `static/`. When a project upgrades WebComPy or rebuilds static assets, browsers and CDNs can mix stale cached CSS files with new HTML, causing broken layouts and multi-request render-blocking waterfalls.

Replacing unhashed CSS paths and `?v=` query strings with single bundled, content-hashed UI CSS files (`/_webcompy-ui/index.<hash>.css`, `/_webcompy-ui/prose.<hash>.css`) and content-hashed user static CSS (`/_webcompy-static/<path>.<hash>.css`) with `Cache-Control: public, max-age=31536000, immutable` structurally eliminates mixed-cache breakage and collapses the framework CSS waterfall from 8 requests to 1 (plus optional separate `prose` bundle enabled by default).

## What Changes

- **Single bundled, content-hashed framework UI CSS (`/_webcompy-ui/`)**:
  - Expand `index.css` `@import url("./...")` directives into one ordered CSS bundle keeping `@layer reset, tokens, layout, components, prose, app;` at the top.
  - Emit content-hashed filenames derived from SHA-256[:8] of the final bytes (`index.<hash8>.css`, `prose.<hash8>.css`) via a deterministic manifest API in `webcompy.ui._styles`.
  - Remove unhashed `/_webcompy-ui/index.css`, `/_webcompy-ui/prose.css`, and individual constituent CSS files from HTTP routes and build outputs (strict `404 Not Found` on unhashed/unlisted names).
  - Share the exact same bundled CSS output in `single_file=True` inline `<style>` tags.
- **Declarative `prose.css` configuration (`WebComPyAppConfig.use_prose_style`)**:
  - Add `use_prose_style: bool = True` (validated as `bool`) to `WebComPyAppConfig`.
  - Automatically emit `<link rel="stylesheet" href="{base_url}_webcompy-ui/prose.<hash>.css">` (or `<style data-webcompy-prose-css>` in `single_file=True`) when enabled, and omit it when `use_prose_style=False`.
- **Content-hashed user `static/**/*.css` (`/_webcompy-static/`)**:
  - Normalize relative `url(...)` references to original `static/`-rooted `{base_url}...` paths and resolve relative `@import` edges between `static/` CSS files in topological order (detecting cycles) to hashed `/_webcompy-static/...` URLs.
  - Emit hashed CSS files under `/_webcompy-static/<orig_dir>/<stem>.<hash8>.css` and exclude unhashed `.css` files from `static_files` copying and HTTP serving.
  - Rewrite `<head>` `<link href>` references to static CSS automatically and remove `?v=<hash>` query-string rewriting for assets (leaving `/_webcompy-resource/*` versioning untouched).
  - Expose dual-environment `resolve_static_asset_url(path)` backed by DI / `#wc-manifest.static_assets`.
- **Static HTML template placeholder substitution**:
  - Substitute `__WEBCOMPY_UI_INDEX_CSS__` and `__WEBCOMPY_UI_PROSE_CSS__` in `static/**/*.html` during static copy and dev/prod server serving so `docs_app/static/_demos/standard.html` resolves hashed CSS URLs without hardcoding.
- **Prebuild manifest v3, immutable headers, and PWA precache**:
  - Bump `PREBUILD_SCHEMA_VERSION = 3`, replacing `asset_hashes` with `ui_css_files` and `static_css_files`, with O(1) presence validation under `public/_webcompy-ui/` and `public/_webcompy-static/`.
  - Serve hashed UI/static CSS with `Cache-Control: public, max-age=31536000, immutable` in prod/prebuilt modes and `Cache-Control: no-cache, must-revalidate` in `dev_mode`.
  - Update `docs_app/static/_headers` to apply 1-year immutable caching to `/_webcompy-ui/*`, `/_webcompy-static/*`, and `/_webcompy-runtime/*`, removing the `/_webcompy-ui/index.css` 300s override and `stale-while-revalidate`.
  - Include hashed `_webcompy-ui/*.css` and `_webcompy-static/**/*.css` in PWA `precache="auto"` lists across both SSG and dynamic server modes.
- **Breaking Changes**:
  - Unhashed `/_webcompy-ui/index.css`, `/_webcompy-ui/prose.css`, individual UI source CSS URLs (e.g., `/_webcompy-ui/tokens.css`, `/_webcompy-ui/layout.css`), and unhashed static CSS URLs (e.g., `/styles/components.css`) are no longer served or emitted and return `404 Not Found`.
  - `PrebuildManifest` schema version bumps from `2` to `3` (`asset_hashes` replaced by `ui_css_files` and `static_css_files`).
  - `?v=<hash>` query-string rewriting on `<link href>` / `<script src>` in HTML is removed (`/_webcompy-resource/*` `?v=` remains unchanged).

## Behavior Boundaries

- `end-user`: Framework CSS loading order, zero 404s, default `prose` styling for Markdown content, demo iframe styling and theme sync.
- `api`: `WebComPyAppConfig.use_prose_style`, `webcompy.ui._styles` bundle/manifest helpers, `resolve_static_asset_url(path)`, `single_file=True` inline `<style>` emission, PWA precache enumeration, embedded ASGI URL prefixing.
- `contract`: `/_webcompy-ui/<name>.<hash>.css` and `/_webcompy-static/<path>.<hash>.css` allow-list serving and headers, `PREBUILD_SCHEMA_VERSION = 3` manifest fields, `#wc-manifest.static_assets`, CSS cascade layer invariants, static hosting `_headers`.

## Known Issues Addressed

None of the tracked long-standing framework known issues (MD5 component IDs, `BrowserHistoryPort.__del__`, module-level browser fallbacks) are modified by this change.

## Non-goals

- Backwards compatibility aliases or redirects for unhashed `/_webcompy-ui/*.css` or unhashed `static/**/*.css` paths.
- Content hashing for non-CSS static files (images, fonts, icons, `_demos/*.py`).
- Changes to `/_webcompy-resource/*` `?v=<resource_version>` fetching.
- CSS minification or PostCSS/LightningCSS compilation pipelines.
- Removal or refactoring of modular source `.css` files inside the `webcompy.ui._styles` package directory (they remain modular for authoring and source tests).
