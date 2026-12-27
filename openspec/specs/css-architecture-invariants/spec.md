# css-architecture-invariants Specification

## Purpose

Permanent CSS architecture invariants: shipped framework styles declare one fixed six-layer cascade order (`reset, tokens, layout, components, prose, app`), all `webcompy.css` rules emit in the `app` layer, dynamic application styles remain unlayered, and server-generated HTML emits the layer declaration before every layered rule.

## Requirements

### Requirement: Fixed CSS layer order is declared [INV-CSSARCH-001]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/index.css`, `packages/webcompy/src/webcompy/ui/_styles/prose.css`

Shipped stylesheets SHALL declare the cascade order `reset, tokens, components, prose, webcompy-scope` before any rule using those layers. Duplicate declarations of the same layer names SHALL merge without reordering. The only unlayered style source SHALL be dynamic application styles.

#### Scenario: [Contract] Layer order is fixed in rendered CSS

- **WHEN** a page is rendered with framework default CSS
- **THEN** the rendered CSS SHALL contain the fixed layer order declaration
- **AND** application CSS SHALL NOT reorder the declared layers

#### Scenario: [Contract] Dynamic styles stay outside the layer list

- **WHEN** a component injects a dynamic application style at runtime
- **THEN** the emitted dynamic style element SHALL NOT be wrapped in a layer block
- **AND** those rules SHALL override layered framework rules without importance flags

### Requirement: Scoped styles are wrapped in the webcompy-scope layer [INV-CSSARCH-002]

- **Boundary**: `contract`

Every scoped component style SHALL be wrapped in the `webcompy-scope` layer automatically, in both server rendering and client rendering, without opt-in.

#### Scenario: [Contract] Scoped style output carries the layer wrapper

- **WHEN** a component defines a scoped style rule
- **THEN** the emitted CSS SHALL be wrapped in the `webcompy-scope` layer block

#### Scenario: [Contract] Scoped styles are layered in SSR and CSR

- **WHEN** the same component renders on the server and re-renders after hydration
- **THEN** both style elements SHALL contain the `webcompy-scope` wrapper

### Requirement: Reset stylesheet lives in the reset layer [INV-CSSARCH-003]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/reset.css`

The framework SHALL provide a reset stylesheet in the reset layer with a box-sizing reset and body color and background resets using theme tokens.

#### Scenario: [Contract] Reset applies before component styles

- **WHEN** a page combines the reset stylesheet and a component scoped style
- **THEN** body background and color SHALL match the reset rules
- **AND** component body overrides SHALL win because reset has the lowest layered priority

### Requirement: Components stylesheet lives in the components layer [INV-CSSARCH-004]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/components.css`, `packages/webcompy/src/webcompy/ui/_styles/primitives.css`

The framework SHALL provide component default styles in the components layer for common elements and patterns. Because components precedes webcompy-scope in the fixed order, scoped styles SHALL override those defaults.

#### Scenario: [Contract] Scoped styles override component defaults

- **WHEN** component defaults style an element and a scoped style styles the same internal element
- **THEN** the scoped style SHALL win through later layer priority

### Requirement: Code-block stylesheet uses scope boundaries [INV-CSSARCH-005]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/code-block.css`

The code-block stylesheet SHALL style token spans and SHALL confine code-block-specific overrides with a scope at-rule bounded to a code-block instance.

#### Scenario: [Contract] Scope limits token overrides to code blocks

- **WHEN** code-block CSS scopes a token override to a code-block instance
- **THEN** the override SHALL apply inside code blocks and SHALL NOT apply outside them

### Requirement: Dynamic styles are emitted unlayered [INV-CSSARCH-006]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/app/_app.py` (`append_style`)

Dynamic styles SHALL be emitted without any layer wrapper so application overrides win over layered framework CSS. Users overriding unlayered application CSS SHALL use importance flags on their own declarations.

#### Scenario: [Contract] Dynamic style has no layer wrapper

- **WHEN** a developer appends a dynamic root style
- **THEN** the emitted dynamic style element text SHALL equal the appended CSS without a surrounding layer block

### Requirement: Server output emits layer declaration before layered rules [INV-CSSARCH-007]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-server/src/webcompy_server/_html.py`

In server-generated HTML, every layered scoped style element SHALL appear after the framework base stylesheet declaring the fixed layer order—whether emitted as an external stylesheet link (including with a cache-busting version query) or as an inline `<style data-webcompy-index-css>` element in single-file builds. The declaration SHALL be the first occurrence of each layer name in document order.

#### Scenario: [Contract] Scoped styles follow the layer declaration link

- **WHEN** a server-generated page uses components with scoped styles
- **THEN** every scoped style element SHALL appear after the framework base stylesheet declaration in the head
- **AND** effective priority SHALL increase from reset through webcompy-scope

#### Scenario: [Contract] Full layer order holds without the prose stylesheet

- **WHEN** an application does not link the prose stylesheet
- **THEN** the layer declaration listing all five layers SHALL still precede all layered rules
- **AND** scoped styles SHALL retain the highest layered priority
