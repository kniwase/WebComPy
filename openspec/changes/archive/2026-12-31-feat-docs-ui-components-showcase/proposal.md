# Proposal: Add UI Components Showcase Section and Complete 84-Component Demo Coverage

## Why

`webcompy.ui.components` ships 84 themed UI components, yet `docs_app` currently demonstrates only a subset inline (primarily `Spinner`, overlays, disclosures, and form controls). Adding a dedicated **UI Components** category (`/documents/ui/*`, 9 pages) with full interactive coverage for all 84 components—plus two comprehensive `Examples` demos (`analytics-workbench` and `streaming-chat`) and an automated coverage guard—eliminates documentation gaps and establishes a reliable QA and regression-testing surface.

Additionally, `docs_app/static/_demos/standard.html` references `/_webcompy-ui/index.css` without a query hash, so shortening cache TTL on `/_webcompy-ui/index.css` to `max-age=300, must-revalidate` prevents stale CSS inside demo iframes after deployment.

## What Changes

- Add a new `UI Components` section (`/documents/ui`) between `Basic Usage` and `Advanced Usage` in the docs manifest, migrating `/documents/basic/ui-primitives`, `/documents/basic/overlay`, and `/documents/basic/disclosure` to `/documents/ui/primitives`, `/documents/ui/overlay`, and `/documents/ui/disclosure`.
- Add 6 new showcase pages under `/documents/ui/*` (`layout`, `inputs`, `navigation`, `data`, `charts-and-science`, `media-and-chat`) and expand the 3 migrated pages so all 84 themed `webcompy.ui.components` components (including `EmptyState` and `ChatMessage`) render live with normal and edge states, keyboard/ARIA behavior, light/dark contrast, and zero external URL or API dependencies.
- Rename the migrated page modules to `ui_overlay.py` and `ui_disclosure.py`, update internal cross-links across docs, home, search metadata generator, API reference generator, and `llms_preamble.md`, and add 301 redirect rules in `_redirects` for the 3 legacy URLs (with and without trailing slash).
- Shorten cache TTL for `/_webcompy-ui/index.css` to `Cache-Control: public, max-age=300, must-revalidate` in `_headers` while preserving long-lived immutable caching on versioned/hashed prefixes.
- Add two comprehensive iframe-isolated `Examples` demos (`analytics-workbench` -> `ui_analytics_workbench`, `streaming-chat` -> `ui_streaming_chat`) whitelisted in `standard.html`.
- Add an automated 84/84 component coverage guard and SSR/interactive rendering tests, and update invariant and docs E2E tests for the migrated paths and updated page/demo totals (93 -> 101 pages, 23 -> 25 demos).

## Known Issues Addressed

- None directly; module-level globals are avoided and all state uses component-scoped signals and DI.

## Non-goals

- No changes to `packages/webcompy/src/` runtime behavior or public `webcompy.ui` component APIs.
- No external CDN media, external fonts, or live external LLM/backend API dependencies in any showcase page or demo.
- No changes to immutable cache policies on `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, or `/_webcompy-worker/*`.

## Behavior Boundaries

- `end-user`: New `UI Components` navigation section, 9 live showcase pages covering all 84 components, 2 new interactive `Examples` demos, updated cross-links, and light/dark visual parity.
- `api`: Updated docs manifest category order and prefixes, automated component-coverage guard, and generalized search-index metadata resolution from component page `resources`.
- `contract`: 301 redirect rules for legacy `/documents/basic/{ui-primitives,overlay,disclosure}` URLs, `/_webcompy-ui/index.css` revalidation header, `standard.html` whitelist entries (`ui_analytics_workbench`, `ui_streaming_chat`), and updated LLM page/demo counts.
