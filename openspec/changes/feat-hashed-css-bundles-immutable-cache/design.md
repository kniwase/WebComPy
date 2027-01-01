## Context

WebComPy ships modular framework stylesheets (`tokens.css`, `reset.css`, `layout.css`, `components.css`, `primitives.css`, `code-block.css`, `syntax-theme.css`) imported by `index.css` via `@import url("./...")`, plus an independent `prose.css`. Previously, production builds rewrote `@import` targets and `<link>` tags with `?v=<hash>` query strings while serving unhashed paths with `max-age=0, must-revalidate` (or `max-age=300` in `_headers`). The TypeScript runtime (`webcompy_server._runtime_assets`) already proved out a clean content-hashed immutable bundle pattern under `/_webcompy-runtime/`.

## Goals / Non-Goals

- **Goals**:
  - Eliminate mixed-cache CSS breakage on package upgrades and site rebuilds via filename content hashing (SHA-256[:8]) and `Cache-Control: public, max-age=31536000, immutable`.
  - Collapse `index.css` `@import` waterfall into one ordered CSS bundle while preserving the six-layer cascade declaration at the top.
  - Keep `prose.css` as an independent hashed bundle enabled by default via `WebComPyAppConfig(use_prose_style=True)` so `ui.Markdown`, `ui.ChatMessage(markdown=True)`, and `webcompy.flow` render styled prose out of the box without adding weight when opted out via `use_prose_style=False`.
  - Hash user `static/**/*.css` under `/_webcompy-static/` with safe relative `url(...)` and `@import` rewriting, automatic `<head>` link rewriting, and dual-environment `resolve_static_asset_url()`.
  - Keep `dev_mode` strict on hashed allow-list routing (404 on unhashed CSS) while returning `Cache-Control: no-cache, must-revalidate`.
- **Non-Goals**:
  - Retaining unhashed CSS routes, `?v=` query busting on CSS, or `PrebuildManifest` v2 compatibility.
  - Bundling or minifying non-CSS static assets.

## Decisions

### 1. Mirror `_runtime_assets` for `webcompy.ui._styles`
- Keep source `.css` files modular inside `packages/webcompy/src/webcompy/ui/_styles/` and preserve `get_styles_dir()`, `get_styles_files()`, and `get_styles_file()` for source-inspection tests and wheel smoke checks.
- Add `build_ui_style_bundles()`, `load_ui_styles_manifest()`, `ui_style_file_names()`, `read_ui_style_file()`, `ui_style_asset_url()`, `get_bundled_index_css()`, and `get_bundled_prose_css()` in `webcompy.ui._styles`.
- Reading directly from `get_styles_dir()` inside `build_ui_style_bundles(styles_files=None)` decouples bundle assembly from unit tests that patch `get_styles_files()`.
- Both standard HTML serving and `single_file=True` inlining consume the exact same bundled bytes.

### 2. Default `use_prose_style: bool = True` with separate bundle
- `prose.css` (~3.4 KB) scopes every selector under `.prose` inside `@layer prose`, so enabling it by default has zero side effects outside `.prose` containers while fixing unstyled `ui.Markdown` out of the box.
- Keeping `prose.<hash>.css` as a separate file preserves `index.css` independence and allows `use_prose_style=False` to omit both `<link>` and `single_file=True` `<style data-webcompy-prose-css>`.
- Alternative considered: merging `prose.css` into `index.css`. Rejected to preserve clean separation, opt-out support, and existing `index.css` invariants.

### 3. Static CSS pipeline under `/_webcompy-static/`
- Process `static/**/*.css` in topological post-order based on relative `@import` edges (detecting cycles with `WebComPyCliException`).
- Skip CSS comments (`/* ... */`) and preserve quoted strings when scanning `url(...)` and `@import`.
- Rewrite relative `url(...)` references against the CSS file's original `static/` directory into `{base_url}<resolved_rel>` (preserving query/fragment and skipping `http:`, `https:`, `data:`, `blob:`, `//`, `/`, `#`).
- Rewrite relative `@import` references pointing to another discovered `static/` CSS file into `{base_url}_webcompy-static/<dep_hashed_rel>` so dependency edits cascade into importer hashes.
- Compute SHA-256[:8] on the normalized UTF-8 bytes and emit `_webcompy-static/<orig_dir>/<stem>.<hash8>.css`.
- Exclude `.css` from `copy_static_files()` and `static_file_routes` so unhashed CSS never leaks into `dist/`, `public/`, or HTTP routes.

### 4. Dual-environment `resolve_static_asset_url(path)` via DI & `#wc-manifest`
- Register `STATIC_ASSET_MANIFEST_KEY` on DI (no module-level globals).
- In SSR, `generate_html()` provides `static_css_manifest` under `STATIC_ASSET_MANIFEST_KEY` and emits `"static_assets"` in `#wc-manifest` when non-empty.
- In browser runtime, `BrowserRenderContext` reads `#wc-manifest.static_assets` into `STATIC_ASSET_MANIFEST_KEY`.

### 5. Static HTML placeholder substitution
- Replace `__WEBCOMPY_UI_INDEX_CSS__` and `__WEBCOMPY_UI_PROSE_CSS__` in `static/**/*.html` during both `copy_static_files()` (SSG/prebuild) and `_server.py` static serving.
- Keeps `docs_app/static/_demos/standard.html` in place without hardcoding unhashed `/_webcompy-ui/index.css`.
- For SSG, resolve `ui_css_manifest` before copying static HTML so placeholders receive the exact hashed filenames materialized into `dist/_webcompy-ui/`.

### 6. PrebuildManifest `schema_version = 3`
- Replace `asset_hashes` with `ui_css_files: Mapping[str, str]` and `static_css_files: Mapping[str, str]`.
- `validate_prebuild_manifest()` verifies presence of every hashed UI CSS file under `public/_webcompy-ui/` and every hashed static CSS file under `public/_webcompy-static/` in O(1) without hashing or writes.
- Emit both fields in `--emit-python` modules.

## Risks / Trade-offs

- **Breaking URLs**: Hard removal of unhashed CSS paths intentionally breaks external callers linking `/_webcompy-ui/index.css` directly (acceptable in prerelease per project policy; documented in migration/docs pages).
- **CSS parsing scope**: Comment-aware scanning handles standard `url(...)` and `@import` forms; exotic CSS preprocessor syntax is out of scope since WebComPy ships plain CSS.
- **PWA dynamic mode**: Injecting hashed UI/static CSS entries in `precache_entries_for_artifacts()` ensures dynamic mode and SSG mode stay aligned and `sw.js` version rotates on CSS changes.

## Migration Notes

- Remove manual `{"rel": "stylesheet", "href": "/_webcompy-ui/prose.css"}` links from `app.set_head()`; `use_prose_style=True` now handles this automatically (set `WebComPyAppConfig(use_prose_style=False)` to opt out).
- Keep `<link rel="stylesheet" href="/styles/...">` in `app.set_head()` as-is; HTML generation rewrites it to `{base_url}_webcompy-static/styles/<name>.<hash>.css`.
- In static `.html` files under `static/`, replace `/_webcompy-ui/index.css` with `__WEBCOMPY_UI_INDEX_CSS__` (and optionally `/_webcompy-ui/prose.css` with `__WEBCOMPY_UI_PROSE_CSS__`).
- Rebuild any existing prebuild directories (`webcompy prebuild`) for `schema_version = 3`.
