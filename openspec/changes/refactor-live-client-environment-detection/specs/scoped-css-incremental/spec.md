# Spec Delta: scoped-css-incremental

## MODIFIED Requirements

### Requirement: Scoped CSS SHALL be reconciled on every render

`AppDocumentRoot._render()` SHALL call `HeadElement._render()` each live-client render cycle. When `is_live_client()` is `True`, `HeadElement._render()` SHALL scan `ComponentStore.components` via DI injection, check which CIDs are missing from `<head>` via `DOMPort`, and inject only missing `<style>` elements into `<head>`.

#### Scenario: Lazy component resolved during SPA navigation
- **WHEN** a user navigates to a lazy-loaded route for the first time in a live-client context (`is_live_client() == True`)
- **AND** the lazy `ComponentGenerator._resolve()` registers the component into `ComponentStore`
- **THEN** on the next `_render()` call, `_reconcile_scoped_styles()` SHALL detect the new component
- **AND** SHALL inject its `<style data-webcompy-cid="...">` element into `<head>`
- **AND** the component's scoped CSS SHALL apply to its DOM elements

#### Scenario: Multiple lazy components resolved in sequence
- **WHEN** a user navigates through three lazy routes in a live-client context, each resolving a different component with scoped CSS
- **THEN** after each navigation, the newly resolved component's `<style>` element SHALL be injected
- **AND** all three style elements SHALL be present in the DOM

#### Scenario: Server-side render (no live client)
- **WHEN** `_reconcile_scoped_styles()` is called and `is_live_client()` is `False`
- **THEN** the function SHALL return immediately without performing DOM operations
