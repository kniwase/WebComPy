## MODIFIED Requirements

### Requirement: Production SSR and SSG builds shall cache-bust framework UI and static assets via content hashes [REQ-CLI-029]

- **Boundary**: `contract`

Framework UI stylesheets SHALL ship as bundled, SHA-256[:8] filename-hashed files under `/_webcompy-ui/<name>.<hash>.css`, and user `static/**/*.css` SHALL ship normalized and hashed under `/_webcompy-static/<dir>/<stem>.<hash>.css` with relative `url()` rewritten to `{base_url}...` and relative `@import` resolved to hashed targets. Unhashed CSS paths SHALL return `404`. Prod serves `immutable`; dev serves `no-cache, must-revalidate`.

#### Scenario: [Contract] Production SSR HTML and framework index.css carry content hashes

- **WHEN** the ASGI app runs with `mode="prod"` for an app linking `/styles/components.css`
- **THEN** HTML SHALL link `{base_url}_webcompy-ui/index.<hash>.css`, `{base_url}_webcompy-ui/prose.<hash>.css` (when `use_prose_style=True`), and `{base_url}_webcompy-static/styles/components.<hash>.css` with no `?v=` query
- **AND** GET on each hashed URL SHALL return `200` with `Cache-Control: public, max-age=31536000, immutable` and no `@import url(` remaining in `index.<hash>.css`
- **AND** GET on `/_webcompy-ui/index.css`, `/_webcompy-ui/tokens.css`, `/_webcompy-ui/prose.css`, and `/styles/components.css` SHALL return `404`

#### Scenario: [Contract] Leaf UI stylesheet edits invalidate index.css hash

- **WHEN** a static CSS file references `url("../fonts/font.woff2")`, `data:image/png;base64,AA`, `https://cdn.example/a.woff2`, and `@import "./base.css"`, or a leaf UI stylesheet changes
- **THEN** `url(...)` SHALL rewrite to `{base_url}fonts/font.woff2`, external and `data:` URIs SHALL stay unchanged, and `@import` SHALL point to `{base_url}_webcompy-static/.../base.<hash>.css`
- **AND** editing a leaf UI stylesheet or `base.css` SHALL invalidate the parent bundle hash, while circular `@import` SHALL raise `WebComPyCliException`

#### Scenario: [Contract] Static site generation emits hashed references and rewritten index.css

- **WHEN** a static `.html` file contains `__WEBCOMPY_UI_INDEX_CSS__` or `__WEBCOMPY_UI_PROSE_CSS__`, or a component calls `resolve_static_asset_url("/styles/components.css")` during SSG or SSR
- **THEN** placeholders SHALL resolve to `{base_url}_webcompy-ui/<name>.<hash>.css`, `dist/` SHALL contain only hashed CSS files, and `resolve_static_asset_url` SHALL return `{base_url}_webcompy-static/styles/components.<hash>.css`

#### Scenario: [Contract] Development server skips cache-busting query strings

- **WHEN** the ASGI app runs with `mode="dev"`
- **THEN** hashed UI and static CSS routes SHALL return `Cache-Control: no-cache, must-revalidate` with no `?v=` query strings
- **AND** unhashed `/_webcompy-ui/index.css` and `/styles/components.css` SHALL still return `404`
