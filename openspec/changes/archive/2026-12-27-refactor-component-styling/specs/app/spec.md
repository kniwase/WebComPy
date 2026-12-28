## MODIFIED Requirements

### Requirement: The application shall support scoped CSS injection [REQ-APP-006]

- **Boundary**: `api`

Critical CSS collected from `webcompy.css` rules during rendering SHALL be injected into `<style data-webcompy-css>` per `RenderContext`, without `data-webcompy-cid` style elements. The framework utility rule `*[hidden]{display: none;}` SHALL remain available without duplicating rules across lazy route loads.

#### Scenario: [API] Rendering multiple components with scoped styles

- **WHEN** components `A` and `B` each define styles via `webcompy.css`
- **THEN** their hashed rules SHALL appear once in `<style data-webcompy-css>` under `@layer app`
- **AND** the `*[hidden]{display: none;}` utility rule SHALL remain active
- **AND** each hashed class rule SHALL apply only to elements carrying its class

#### Scenario: [API] Lazy component resolved after initial render

- **WHEN** a lazy-loaded component using `webcompy.css` is resolved during SPA navigation
- **THEN** its newly referenced rules SHALL be injected into `<style data-webcompy-css>` on render
- **AND** no duplicate rules SHALL be created
