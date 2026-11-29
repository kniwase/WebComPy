# Spec Delta

## MODIFIED Requirements

### Requirement: Docs site SHALL ship static hosting cache headers for immutable runtime and wheel assets

`docs_app/static/_headers` SHALL declare `Cache-Control: public, max-age=31536000, immutable` for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, and `/_webcompy-resource/*` so static deployments copy `_headers` to the output root and cache versioned runtime bundles, content-hashed wheels, and build-versioned `_webcompy-resource/*` fetches without overriding revalidation on HTML pages, `/llms*.txt`, mirrored `/documents/**/*.md` endpoints, or unhashed static files.

#### Scenario: Generated docs output includes static cache header rules

- **WHEN** `webcompy generate` runs for `docs_app`
- **THEN** `dist/_headers` SHALL exist and configure `public, max-age=31536000, immutable` for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, and `/_webcompy-resource/*`

## ADDED Requirements

### Requirement: Docs manifest routes SHALL declare Markdown resource paths for link prefetching

`docs_app/docs_manifest.py` SHALL declare `resources` on every documentation page `RouterPage` emitted by `route_children()` (mapping each `source`-backed entry's `source` and declaring matching Markdown resource paths on component-backed documentation entries `ui-primitives`, `overlay`, and `disclosure`) so hovering or focusing any documentation `RouterLink` prefetches the destination Markdown document into `BrowserResourcePort`.

#### Scenario: All docs routes carry prefetchable Markdown resources
- **WHEN** `route_children()` builds the router children for `docs_app`
- **THEN** every documentation page entry under `DOCS_SECTIONS` (both `source`-backed pages and component-backed pages backed by `docs_app/documents/*.md`) SHALL carry its package-relative Markdown path in `page["resources"]`
- **AND** `DOCS_INDEX` (`/documents`) SHALL preserve valid route structure without extraneous Markdown resources
