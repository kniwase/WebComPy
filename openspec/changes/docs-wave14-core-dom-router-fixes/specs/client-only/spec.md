# Delta for client-only

## MODIFIED Requirements

### Requirement: ClientOnly shall render children in the browser environment [REQ-CLIENTONLY-003]

- **Boundary**: `end-user`

When a `ClientOnly` element is constructed while `is_live_client()` is `True` (a `BrowserRenderContext` in Direct Pyodide), the children callable SHALL be called once and its content SHALL be rendered. The fallback callable SHALL NOT be called.

#### Scenario: [EndUser] Browser rendering with children

- **WHEN** `ClientOnly(children=lambda: InteractiveChart(), fallback=lambda: html.P({}, "Loading..."))` is rendered while `is_live_client()` is `True`
- **THEN** the children callable SHALL be called exactly once
- **AND** the content from `InteractiveChart()` SHALL be rendered
- **AND** the fallback content SHALL NOT appear in the DOM

#### Scenario: [EndUser] Browser rendering without fallback

- **WHEN** `ClientOnly(children=lambda: AnalyticsWidget())` with no fallback is rendered while `is_live_client()` is `True`
- **THEN** the children callable SHALL be called exactly once
- **AND** the content from `AnalyticsWidget()` SHALL be rendered
