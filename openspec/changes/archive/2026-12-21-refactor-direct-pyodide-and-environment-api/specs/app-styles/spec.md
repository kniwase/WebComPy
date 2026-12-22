# Delta Specification: app-styles

## MODIFIED Requirements

### Requirement: PrePaintStyle shall emit a data-driven pre-paint resolver without user JavaScript

When one or more active `PrePaintStyle` entries are registered, HTML generation SHALL emit `<script type="application/json" id="wc-pre-paint">` encoding a JSON lookup table of exact variant strings followed immediately by the synchronous external `<script src="/_webcompy-runtime/pre-paint.<hash>.js"></script>` tag (without `defer`, `async`, or `type="module"`). No inline executable `<script>` block or user-supplied expression evaluation SHALL be emitted, and unwrapping JSON-encoded storage values SHALL be supported.

#### Scenario: LocalStorage variant applies synchronously before First Paint
- **WHEN** a static page with a `PrePaintStyle(storage="local_storage", key="ui-density", ...)` is loaded while `localStorage["ui-density"]` holds `"\"compact\""`
- **THEN** `pre-paint.<hash>.js` SHALL read `#wc-pre-paint` and update the matching `<style data-webcompy-dynamic="{idx}">` element to the `"compact"` CSS before external stylesheets or `main.<hash>.js` execute
- **AND** the element SHALL retain `data-webcompy-ssr-variant="comfortable"` identifying the SSR-baked variant

#### Scenario: Unknown stored values are safely ignored
- **WHEN** the browser storage key contains an untrusted string not present in `variants` (e.g., CSS injection payload)
- **THEN** `pre-paint.<hash>.js` SHALL ignore the value and leave the SSR CSS unmodified

#### Scenario: Server-side rendering resolves cookie-backed PrePaintStyle
- **WHEN** an SSR request carries a cookie matching a `PrePaintStyle(storage="cookie", ...)` variant
- **THEN** the server SHALL render `<style data-webcompy-dynamic="{idx}">` with that variant's CSS directly and omit redundant client mutation

### Requirement: use_pre_paint_style shall provide a hydration-safe persistent Signal in BrowserRenderContext

`use_pre_paint_style(spec)` SHALL return a per-`RenderContext` `Signal[str]` bound to the registered `PrePaintStyle`, resolving cookie persistence through `COOKIE_PORT_KEY` and `"local_storage"` / `"session_storage"` persistence through `STORAGE_PORT_KEY` in `BrowserRenderContext` (`"browser-main"`). When hydrating static HTML whose `data-webcompy-ssr-variant` on `<style data-webcompy-dynamic="{idx}">` differs from the persisted client variant, it SHALL defer applying the stored variant until after hydration closes so bound UI controls incur zero mismatches.

#### Scenario: Updating the signal persists to browser storage and updates CSS
- **WHEN** a component sets `use_pre_paint_style(spec).value = "compact"` in the browser
- **THEN** the new value SHALL be persisted to the configured browser storage (`cookie`, `localStorage`, or `sessionStorage`) via `COOKIE_PORT_KEY` or `STORAGE_PORT_KEY`
- **AND** the corresponding `<style data-webcompy-dynamic="{idx}">` element SHALL update immediately

#### Scenario: Hydration mismatch avoided when static HTML differs from stored variant
- **WHEN** a statically exported page rendered with `"comfortable"` hydrates in `"browser-main"` mode while browser storage holds `"compact"`
- **THEN** `use_pre_paint_style(spec).value` SHALL read `"comfortable"` during hydration so bound UI controls match the static DOM
- **AND** immediately after hydration closes, the signal SHALL update to `"compact"` without writing storage again or emitting mismatch warnings
