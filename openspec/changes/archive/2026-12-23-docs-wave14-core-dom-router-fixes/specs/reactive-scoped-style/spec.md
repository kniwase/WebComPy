# Delta for reactive-scoped-style

## MODIFIED Requirements

### Requirement: The app shall expose scoped styles as a cid-to-CSS dict verifiable in server responses [REQ-SCOPEDCSS-014]

- **Boundary**: `api`

The app SHALL expose `scoped_styles` as a component-id-to-CSS dict ordered by sorted component name, excluding components without scoped CSS. Server responses SHALL contain the per-component `style[data-webcompy-cid]` elements, verifiable through the test ASGI app.

#### Scenario: [API] Accessing scoped_styles

- **WHEN** server rendering reads the app's `scoped_styles` mapping
- **THEN** keys SHALL be component ids ordered by sorted component name mapping to scoped CSS strings
- **AND** components without scoped CSS SHALL be absent

#### Scenario: [API] SSR output verifiable through the test ASGI app

- **WHEN** a test GETs a page with scoped CSS through the test ASGI app
- **THEN** the response body SHALL contain `data-webcompy-cid="` and the `*[hidden]` utility rule
