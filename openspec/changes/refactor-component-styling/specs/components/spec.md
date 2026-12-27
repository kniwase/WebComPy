## ADDED Requirements

### Requirement: define_component shall accept a display keyword argument for the wrapper element [REQ-COMP-038]

- **Boundary**: `api`

`define_component` SHALL accept keyword-only `display` typed as `ComponentDisplay` (`contents`, `block`, `inline`, `inline-block`, `flex`, `inline-flex`, `grid`, `inline-grid`, `flow-root`), raising `WebComPyComponentException` for invalid values. A set value SHALL emit a zero-specificity `@layer app` `:where(.wc-<hash8>)` rule (without `webcompy-cid-*`) so author `cls` rules always win regardless of first-seen order.

#### Scenario: [API] Applying a display value

- **WHEN** a developer writes `@define_component("user-card", display="block")`
- **THEN** the wrapper SHALL receive a deterministic `@layer app` `:where(.wc-<hash8>)` rule setting `display: block;` identically in SSR and runtime output without `webcompy-cid-*`

#### Scenario: [API] Rejecting an invalid display value

- **WHEN** a developer writes `@define_component("user-card", display="bolck")`
- **THEN** `WebComPyComponentException` SHALL be raised listing the valid `ComponentDisplay` values

#### Scenario: [API] Author cls style overrides the kwarg

- **WHEN** a component sets `display="block"` and applies a `cls` rule with `display: flex` (even if the `cls` rule was emitted earlier on the page)
- **THEN** the author `cls` rule SHALL override the zero-specificity `display` kwarg rule and compute to `display: flex`

## MODIFIED Requirements

### Requirement: Component registration shall enforce unique names with per-app stores [REQ-COMP-018]

- **Boundary**: `contract`

Each app SHALL own a component registry keyed by component name and custom-element name. A duplicate name or tag within one app SHALL raise `WebComPyComponentException`. Import-time registration without an app scope SHALL defer to the first activated app scope and SHALL NOT register into a second app.

#### Scenario: [Contract] Registering duplicate component names within the same app

- **WHEN** a developer defines two components with the same name in one application
- **THEN** `WebComPyComponentException` SHALL be raised naming the duplicate

#### Scenario: [Contract] Registering colliding custom-element names within the same app

- **WHEN** two distinct generators in one app resolve to the same custom-element name
- **THEN** `WebComPyComponentException` SHALL be raised identifying the colliding custom-element name

#### Scenario: [Contract] Per-app component store isolation

- **WHEN** two `WebComPyApp` instances exist with different component sets
- **THEN** each app's registry SHALL contain only its own components and `webcompy.css` Critical CSS collection SHALL be isolated per app

#### Scenario: [Contract] Import-time registration without DI scope

- **WHEN** a `@define_component` function is defined at module level before any app exists
- **THEN** registration information SHALL be retained locally and the component SHALL register into the first app whose scope becomes active
- **AND** it SHALL NOT also register into a second app's registry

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

### Requirement: Declaration-body at-rules shall be rendered unscoped [REQ-COMP-025]
**Reason**: Abolished with `scoped_style` and cid-based selector rewriting.
**Migration**: Author `@font-face`, `@page`, `@property`, `@counter-style`, and keyframes via `GlobalStyleSheet` (`REQ-CSSSTYLE-004`) or `keyframes()` (`REQ-CSSSTYLE-005`).

### Requirement: CSS nesting parent selector shall be rejected [REQ-COMP-026]
**Reason**: Contradicts `StyleSheet` native `&` parent-selector nesting (`REQ-CSSSTYLE-003`).
**Migration**: Use `webcompy.css.StyleSheet` or `css.raw()` which support `&` nesting directly.

### Requirement: Component scoped styles shall support the named host selector [REQ-COMP-033]
**Reason**: Abolished with `scoped_style` and `:host` cid rewriting.
**Migration**: Apply static `ClassValue` onto the custom-element host wrapper via `@define_component(cls=...)` (`REQ-CSSSTYLE-006`).
