## MODIFIED Requirements

### Requirement: Component wrappers shall be layout-transparent by default [REQ-CE-002]

- **Boundary**: `end-user`

The framework SHALL emit `[webcompy-component] { display: contents; }` once per document in an early cascade layer before `@layer app`, in SSR and browser injection. A `display` keyword or `cls` style SHALL override it through cascade layering; the default element SHALL precede `<style data-webcompy-css>` in `<head>`.

#### Scenario: [EndUser] Wrapper is transparent without author opt-in

- **WHEN** a component with no `display` keyword and no `cls` display rule renders in the browser or SSR
- **THEN** the document SHALL contain the `[webcompy-component] { display: contents; }` rule exactly once
- **AND** the wrapper SHALL generate no layout box, leaving parent layout to the template children

#### Scenario: [EndUser] Author overrides the default

- **WHEN** a component declares `display="block"` or a `cls` stylesheet rule with a display value
- **THEN** the `@layer app` author-level rule SHALL win over the framework default through cascade layering
- **AND** the wrapper SHALL generate a box with the declared display type

#### Scenario: [EndUser] Runtime default precedes component styles without the framework stylesheet

- **WHEN** a page that does not link the framework UI stylesheet boots a WebComPy app in the browser and `<style data-webcompy-css>` is injected into `<head>`
- **THEN** the `webcompy-component-defaults` style element SHALL be placed before `<style data-webcompy-css>` in `<head>`
- **AND** a component declared with `display="block"` SHALL compute to `display: block` on its wrapper despite the framework default
