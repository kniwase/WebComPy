# css-architecture-invariants Specification

## Purpose

Permanent CSS architecture invariants: shipped framework styles declare one fixed six-layer cascade order (`reset, tokens, layout, components, prose, app`), all `webcompy.css` rules emit in the `app` layer, dynamic application styles remain unlayered, and server-generated HTML emits the layer declaration before every layered rule.

## Requirements

### Requirement: Fixed CSS layer order is declared [INV-CSSARCH-001]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/index.css`, `packages/webcompy/src/webcompy/ui/_styles/prose.css`

Shipped stylesheets SHALL declare `reset, tokens, layout, components, prose, app` before rules using those layers; duplicate declarations merge without reordering. Only dynamic `str`/`Computed[str]`/`PrePaintStyle` stay unlayered (`GlobalStyleSheet` uses `@layer app`).

#### Scenario: [Contract] Layer order is fixed in rendered CSS

- **WHEN** a page is rendered with framework default CSS
- **THEN** the rendered CSS SHALL contain `@layer reset, tokens, layout, components, prose, app;`
- **AND** application CSS SHALL NOT reorder the declared layers

#### Scenario: [Contract] Dynamic styles stay outside the layer list

- **WHEN** an application injects a dynamic style via `app.append_style` with a string or `Computed[str]`
- **THEN** the emitted dynamic style element SHALL NOT be wrapped in a layer block
- **AND** those rules SHALL override layered framework rules without importance flags

### Requirement: Reset stylesheet lives in the reset layer [INV-CSSARCH-003]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/reset.css`

The framework SHALL provide a reset stylesheet in the reset layer with a box-sizing reset and body color and background resets using theme tokens.

#### Scenario: [Contract] Reset applies before component styles

- **WHEN** a page combines the reset stylesheet and a `webcompy.css` `@layer app` rule
- **THEN** body background and color SHALL match the reset rules
- **AND** `@layer app` body overrides SHALL win because reset has the lowest layered priority

### Requirement: Components stylesheet lives in the components layer [INV-CSSARCH-004]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/components.css`, `packages/webcompy/src/webcompy/ui/_styles/primitives.css`

The framework SHALL provide component default styles in the `components` layer for common elements and patterns. Because `components` precedes `app` in the fixed order, `webcompy.css` rules in `@layer app` SHALL override those defaults.

#### Scenario: [Contract] Scoped styles override component defaults

- **WHEN** component defaults style an element and a `webcompy.css` rule styles the same element
- **THEN** the `@layer app` rule SHALL win through later layer priority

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

Dynamic `str`, `Computed[str]`, and `PrePaintStyle` styles SHALL be emitted without any layer wrapper so application overrides win over layered framework CSS. `GlobalStyleSheet` passed to `app.append_style` SHALL instead emit into `@layer app`. Users overriding unlayered application CSS SHALL use importance flags on their own declarations.

#### Scenario: [Contract] Dynamic style has no layer wrapper

- **WHEN** a developer appends a dynamic root style string
- **THEN** the emitted dynamic style element text SHALL equal the appended CSS without a surrounding layer block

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

### Requirement: Component and global webcompy.css rules are wrapped in the app layer [INV-CSSARCH-008]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/css/`

Every rule produced by `webcompy.css` (`css()`, `css.raw()`, `StyleSheet`, `GlobalStyleSheet`) SHALL be wrapped in `@layer app` automatically in both SSR and CSR without opt-in.

#### Scenario: [Contract] webcompy.css rules are wrapped in @layer app

- **WHEN** a component or application emits rules via `webcompy.css`
- **THEN** both SSR and CSR `<style data-webcompy-css>` outputs SHALL wrap those rules in `@layer app`

### Requirement: Layout stylesheet lives in the layout layer [INV-CSSARCH-009]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/layout.css`, `packages/webcompy/src/webcompy/ui/_styles/index.css`

The framework SHALL provide a standard layout stylesheet whose rules wrap inside `@layer layout { ... }`, imported by `index.css` via plain `@import url("./layout.css");` after `tokens` and before `components`, so component styles and `app` layer styles override layout defaults without `!important` and single-file HTML inlining rewrites the import.

#### Scenario: [Contract] Layout stylesheet resides in the layout layer

- **WHEN** the framework default UI stylesheet bundle is loaded
- **THEN** `index.css` SHALL import `./layout.css` with a plain `@import url("./layout.css");` statement, `layout.css` rules SHALL reside inside `@layer layout` after `@layer tokens` and before `@layer components`, and `@layer components`/`@layer app` rules SHALL override them through cascade layer order
