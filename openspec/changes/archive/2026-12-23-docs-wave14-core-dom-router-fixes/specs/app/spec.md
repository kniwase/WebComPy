# Delta for app

## MODIFIED Requirements

### Requirement: The application shall support scoped CSS injection [REQ-APP-006]

- **Boundary**: `api`

Scoped CSS from registered components SHALL be injected as per-component `<style data-webcompy-cid="...">` elements, collected in a per-app component store. The framework utility rule `*[hidden]{display: none;}` SHALL live in a separate `<style id="webcompy-scoped-styles">` element.

#### Scenario: [API] Rendering multiple components with scoped styles

- **WHEN** components `A` and `B` each define scoped CSS
- **THEN** each component CSS SHALL appear in its own `<style data-webcompy-cid="...">` element
- **AND** the `*[hidden]{display: none;}` rule SHALL appear in `<style id="webcompy-scoped-styles">`
- **AND** each style SHALL affect only elements within its own component

#### Scenario: [API] Lazy component resolved after initial render

- **WHEN** a lazy-loaded component with scoped CSS is resolved during SPA navigation
- **THEN** its `<style data-webcompy-cid="...">` element SHALL be injected into `<head>` on the next render cycle
- **AND** no duplicate style elements SHALL be created

## REMOVED Requirements

### Requirement: WebComPyApp.run shall use the configured selector when no selector argument is given [REQ-APP-010]
**Reason**: Exact duplicate of `REQ-CONFIG-006` (`app-config/spec.md`), which owns `WebComPyAppConfig.selector` and `WebComPyApp.run()` selector resolution.
**Migration**: Canonical requirement is `REQ-CONFIG-006` in `openspec/specs/app-config/spec.md`.

### Requirement: WebComPyApp constructor shall accept profile and hydrate only via configuration [REQ-APP-011]
**Reason**: Exact duplicate of `REQ-CONFIG-007` (`app-config/spec.md`), which owns `WebComPyApp.__init__` config-only keywords.
**Migration**: Canonical requirement is `REQ-CONFIG-007` in `openspec/specs/app-config/spec.md`.

### Requirement: SSR/SSG generated HTML shall use the configured selector for the mount element [REQ-APP-012]
**Reason**: Exact duplicate of `REQ-CONFIG-009` (`app-config/spec.md`), which owns SSR/SSG mount selector generation.
**Migration**: Canonical requirement is `REQ-CONFIG-009` in `openspec/specs/app-config/spec.md`.
