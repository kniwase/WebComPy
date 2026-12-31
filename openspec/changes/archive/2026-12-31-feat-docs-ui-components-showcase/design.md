# Design: UI Components Showcase Section & Comprehensive Demos

## Architectural Decisions & Trade-offs

### 1. Full 84-Component Coverage (vs. 82 Listed in Proposal Table)

Inspecting `webcompy.ui.components.__all__` yields 84 `ComponentGenerator` exports; the proposal table omitted `EmptyState` and `ChatMessage`. Assigning `EmptyState` to `/documents/ui/data` (7 components) and `ChatMessage` to `/documents/ui/media-and-chat` (5 components) achieves true 100% coverage (`16 + 7 + 6 + 8 + 24 + 4 + 7 + 7 + 5 = 84`). The automated guard extracts `ComponentGenerator` symbols dynamically from `webcompy.ui.components.__all__` so future additions fail CI until documented.

### 2. Offline-Safe Media & Figure Assets

Because `Figure`, `AudioPlayer`, and `VideoPlayer` block `data:` URIs by security policy (allowing only `http`, `https`, `blob`, or buffer inputs):

- `Figure` renders inline SVG `bytes` with `mime_type="image/svg+xml"` (converted internally to a `blob:` URL), enabling zoom modal and download with zero external requests.
- `AudioPlayer` synthesizes a short pure-Python PCM WAV buffer (`wave` + `struct`) with `mime_type="audio/wav"`, providing real playable audio and download without network fetches.
- `VideoPlayer` uses local static assets under `docs_app/static/media/` (`video-poster.svg`, `sample-captions.vtt`) with `src=None` (no broken remote video decode errors) plus accessible caption metadata.

### 3. Legacy URL Migration & Redirects

Moving `ui-primitives`, `overlay`, and `disclosure` from `/documents/basic/*` to `/documents/ui/*` keeps the `UI Components` section cohesive. Static hosting preserves existing external bookmarks via 6 explicit 301 rules (both with and without trailing slashes) in `docs_app/static/_redirects`.

### 4. Unhashed UI Index Stylesheet Revalidation

`docs_app/static/_demos/standard.html` loads `/_webcompy-ui/index.css` without a query hash. Defining a more specific rule `/_webcompy-ui/index.css` with `Cache-Control: public, max-age=300, must-revalidate` reduces stale CSS exposure after deploys while keeping `/_webcompy-ui/*` and all hashed runtime/wheel/resource/worker prefixes unchanged.

### 5. Generalized Search Index Resolution

Replacing the hardcoded 3-entry path-to-Markdown mapping in `scripts/generate_docs_search_index.py` with automatic resolution from each manifest entry's `source` or first `.md` item in `resources` keeps search metadata accurate for all 9 component-backed UI showcase pages and future additions.

### 6. Demo Placement & Existing E2E Selectors

All 9 UI pages use `docs_page_template(..., extra_content=..., before_heading_id="notes--caveats")` so live demos always appear before `Notes & caveats` and `Next steps`. Existing selectors (`.spinner-showcase`, `.docs-headless-spinner-demo[data-state='loading']`, `.overlay-demo`, `.disclosure-demo`) are preserved to avoid unnecessary churn in specs and E2E checks.

### 7. Standard HTML DSL & State Isolation

Every page and demo uses lowercase `webcompy.elements` factories, `slot()`, and `with reactive_view:` (no `webcompy.elements.raw` uppercase calls), with all interactive state scoped to components via `use_state`, `use_computed`, and `use_toast`. No module-level mutable globals are introduced.
