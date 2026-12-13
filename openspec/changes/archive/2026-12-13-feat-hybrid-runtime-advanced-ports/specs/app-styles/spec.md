# Spec Delta

## MODIFIED Requirements

### Requirement: use_pre_paint_style shall provide a hydration-safe persistent Signal per RenderContext

`use_pre_paint_style(spec)` SHALL return a per-`RenderContext` `Signal[str]` bound to the registered `PrePaintStyle`, resolving cookie persistence through `COOKIE_PORT_KEY` and `"local_storage"` / `"session_storage"` persistence through `STORAGE_PORT_KEY` across both `BrowserRenderContext` (`pyscript`) and `WorkerAppRenderContext` (`micropython-worker`). When hydrating static HTML whose `data-webcompy-ssr-variant` on `<style data-webcompy-dynamic="{idx}">` differs from the persisted client variant, it SHALL defer applying the stored variant until after hydration closes so bound UI controls incur zero mismatches across both browser runtime modes.

#### Scenario: Updating the signal persists to browser storage and updates CSS
- **WHEN** a component sets `use_pre_paint_style(spec).value = "compact"` in the browser
- **THEN** the new value SHALL be persisted to the configured browser storage (`cookie`, `localStorage`, or `sessionStorage`) via `COOKIE_PORT_KEY` or `STORAGE_PORT_KEY`
- **AND** the corresponding `<style data-webcompy-dynamic="{idx}">` element SHALL update immediately

#### Scenario: Updating the signal persists to browser storage and updates CSS in hybrid worker mode
- **WHEN** a component sets `use_pre_paint_style(spec).value = "compact"` in `micropython-worker` mode
- **THEN** the new value SHALL be persisted to the configured browser storage (`cookie`, `localStorage`, or `sessionStorage`) via `COOKIE_PORT_KEY` or `STORAGE_PORT_KEY`
- **AND** the corresponding `<style data-webcompy-dynamic="{idx}">` element in `<head>` SHALL update immediately

#### Scenario: Hydration mismatch avoided when static HTML differs from stored variant
- **WHEN** a statically exported page rendered with `"comfortable"` hydrates in `pyscript` or `micropython-worker` mode while browser storage holds `"compact"`
- **THEN** `use_pre_paint_style(spec).value` SHALL read `"comfortable"` during hydration so bound UI controls match the static DOM
- **AND** immediately after hydration closes, the signal SHALL update to `"compact"` without writing storage again or emitting mismatch warnings
