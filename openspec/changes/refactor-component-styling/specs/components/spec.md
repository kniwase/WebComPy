## ADDED Requirements

### Requirement: define_component shall accept a display keyword argument for the wrapper element [REQ-COMP-038]

- **Boundary**: `api`

`define_component` SHALL accept keyword-only `display` typed as `ComponentDisplay` (`contents`, `block`, `inline`, `inline-block`, `flex`, `inline-flex`, `grid`, `inline-grid`, `flow-root`). An invalid value SHALL raise `WebComPyComponentException` listing valid values. A set value SHALL apply a deterministic `webcompy.css` `@layer app` display rule without `webcompy-cid-*` attributes.

#### Scenario: [API] Applying a display value

- **WHEN** a developer writes `@define_component("user-card", display="block")`
- **THEN** the wrapper SHALL receive a deterministic `@layer app` class rule setting `display: block;` identically in SSR and runtime output without `webcompy-cid-*`

#### Scenario: [API] Rejecting an invalid display value

- **WHEN** a developer writes `@define_component("user-card", display="bolck")`
- **THEN** `WebComPyComponentException` SHALL be raised listing the valid `ComponentDisplay` values

#### Scenario: [API] Author cls style overrides the kwarg

- **WHEN** a component sets `display="block"` and also applies a `cls` stylesheet rule with `display: flex`
- **THEN** the author `cls` rule SHALL override the `display` kwarg rule and compute to `display: flex`

## REMOVED Requirements

### Requirement: define_component shall accept a display keyword argument for the wrapper element [REQ-COMP-029]
**Reason**: Replaced by `REQ-COMP-038` to retire the abolished `:host` scenario and migrate wrapper display rules to `webcompy.css` `@layer app`.
**Migration**: Use `REQ-COMP-038` with `cls` stylesheet overrides.

### Requirement: Scoped CSS shall prevent style leakage between components [REQ-COMP-004]
**Reason**: Replaced by class-based `webcompy.css` (`REQ-CSSSTYLE-001`, `REQ-CSSSTYLE-003`).
**Migration**: Define component styles with `webcompy.css.StyleSheet` or `css()`.

### Requirement: Scoped CSS shall support nested dictionary structures for media queries, at-rules, and pseudo-selectors [REQ-COMP-005]
**Reason**: Replaced by `StyleSheet` nested compilation (`REQ-CSSSTYLE-003`).
**Migration**: Declare nested pseudo-selectors and at-rules in `StyleSheet`.

### Requirement: Nested scoped style shall maintain type safety with recursive type definition [REQ-COMP-006]
**Reason**: Replaced by typed `StyleSheet` declarations (`REQ-CSSSTYLE-003`).
**Migration**: Use `webcompy.css.StyleSheet` typed rule mappings.

### Requirement: Nested scoped style shall support all CSS at-rules and pseudo-selectors [REQ-COMP-007]
**Reason**: Replaced by `StyleSheet` and `css.raw()` (`REQ-CSSSTYLE-002`, `REQ-CSSSTYLE-003`).
**Migration**: Use `StyleSheet` nested rules or `css.raw()`.

### Requirement: Scoped CSS SHALL be injected at browser runtime when SSR is absent [REQ-COMP-008]
**Reason**: Replaced by per-`RenderContext` Critical CSS injection (`REQ-CSSSTYLE-007`).
**Migration**: Use `webcompy.css` rules collected per `RenderContext`.

### Requirement: AppDocumentRoot SHALL expose scoped_styles as a cid-to-CSS dict [REQ-COMP-009]
**Reason**: Abolished with `scoped_style` and `webcompy-cid-*`.
**Migration**: Inspect collected Critical CSS on `RenderContext` / `<style data-webcompy-css>`.

### Requirement: Scoped CSS SHALL be wrapped in `@layer webcompy-scope` automatically [REQ-COMP-019]
**Reason**: Abolished with `scoped_style` and replaced by `@layer app` wrapping (`INV-CSSARCH-008`).
**Migration**: Use `webcompy.css` which wraps all rules in `@layer app`.

### Requirement: ComponentContext shall provide use_reactive_scoped_style [REQ-COMP-020]
**Reason**: Abolished with `reactive_scoped_style`.
**Migration**: Bind reactive CSS custom properties via `style={"--var": signal}` (`REQ-CSSSTYLE-008`).

### Requirement: ComponentGenerator shall track reactive styles [REQ-COMP-021]
**Reason**: Abolished with `reactive_scoped_style`.
**Migration**: Use per-`RenderContext` Critical CSS collection (`REQ-CSSSTYLE-007`).

### Requirement: Selector scoping shall be depth-aware [REQ-COMP-023]
**Reason**: Abolished with runtime `webcompy-cid-*` selector rewriting.
**Migration**: Use `webcompy.css.StyleSheet` or `css.raw()`.

### Requirement: Scoped attribute selector shall be inserted before trailing pseudo-elements [REQ-COMP-024]
**Reason**: Abolished with runtime `webcompy-cid-*` selector rewriting.
**Migration**: Use `webcompy.css.StyleSheet` nested pseudo-elements.
