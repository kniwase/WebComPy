## MODIFIED Requirements

### Requirement: Fixed CSS layer order is declared [INV-CSSARCH-001]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/index.css`, `packages/webcompy/src/webcompy/ui/_styles/prose.css`

Shipped stylesheets SHALL declare the six-layer cascade order `reset, tokens, layout, components, prose, app` before any rule using those layers. Duplicate declarations of the same layer names SHALL merge without reordering. The only unlayered style source SHALL be dynamic application styles.

#### Scenario: [Contract] Layer order is fixed in rendered CSS

- **WHEN** a page is rendered with framework default CSS
- **THEN** the rendered CSS SHALL contain `@layer reset, tokens, layout, components, prose, app;`
- **AND** application CSS SHALL NOT reorder the declared layers

#### Scenario: [Contract] Dynamic styles stay outside the layer list

- **WHEN** an application injects a dynamic style via `app.append_style` with a string or `Computed[str]`
- **THEN** the emitted dynamic style element SHALL NOT be wrapped in a layer block
- **AND** those rules SHALL override layered framework rules without importance flags

### Requirement: Components stylesheet lives in the components layer [INV-CSSARCH-004]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/components.css`, `packages/webcompy/src/webcompy/ui/_styles/primitives.css`

The framework SHALL provide component default styles in the `components` layer for common elements and patterns. Because `components` precedes `app` in the fixed order, `webcompy.css` rules in `@layer app` SHALL override those defaults.

#### Scenario: [Contract] Scoped styles override component defaults

- **WHEN** component defaults style an element and a `webcompy.css` rule styles the same element
- **THEN** the `@layer app` rule SHALL win through later layer priority

### Requirement: Server output emits layer declaration before layered rules [INV-CSSARCH-007]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-server/src/webcompy_server/_html.py`

In server-generated HTML, `<style data-webcompy-css>` SHALL appear after the framework base stylesheet declaring the fixed six-layer order—whether emitted as an external stylesheet link (including with a cache-busting version query) or as an inline `<style data-webcompy-index-css>` element in single-file builds. The declaration SHALL be the first occurrence of each layer name in document order.

#### Scenario: [Contract] Scoped styles follow the layer declaration link

- **WHEN** a server-generated page uses components styled with `webcompy.css`
- **THEN** `<style data-webcompy-css>` SHALL appear after the framework base stylesheet declaration in the head
- **AND** effective priority SHALL increase from `reset` through `app`

#### Scenario: [Contract] Full layer order holds without the prose stylesheet

- **WHEN** an application does not link the prose stylesheet
- **THEN** the layer declaration listing all six layers SHALL still precede all layered rules
- **AND** `@layer app` rules SHALL retain the highest layered priority

## ADDED Requirements

### Requirement: Component and global webcompy.css rules are wrapped in the app layer [INV-CSSARCH-008]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/css/`

Every rule produced by `webcompy.css` (`css()`, `css.raw()`, `StyleSheet`, `GlobalStyleSheet`) SHALL be wrapped in `@layer app` automatically in both SSR and CSR without opt-in.

#### Scenario: [Contract] webcompy.css rules are wrapped in @layer app

- **WHEN** a component or application emits rules via `webcompy.css`
- **THEN** both SSR and CSR `<style data-webcompy-css>` outputs SHALL wrap those rules in `@layer app`

## REMOVED Requirements

### Requirement: Scoped styles are wrapped in the webcompy-scope layer [INV-CSSARCH-002]
**Reason**: Replaced by `INV-CSSARCH-008` after abolishing `scoped_style` and retiring `webcompy-scope`.
**Migration**: Author styles via `webcompy.css` which automatically emits into `@layer app`.
