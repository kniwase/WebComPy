## MODIFIED Requirements

### Requirement: Server output emits layer declaration before layered rules [INV-CSSARCH-007]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-server/src/webcompy_server/_html.py`

In server-generated HTML, `<style data-webcompy-css>` SHALL appear after the framework base stylesheet declaring the six-layer order—whether emitted as hashed links (`/_webcompy-ui/index.<hash>.css`, optional `prose.<hash>.css`) or inline `<style data-webcompy-index-css>` (and optional `<style data-webcompy-prose-css>`) in single-file builds.

#### Scenario: [Contract] Scoped styles follow the layer declaration link

- **WHEN** a server-generated page uses components styled with `webcompy.css`
- **THEN** `<style data-webcompy-css>` SHALL appear after the framework base stylesheet declaration in the head
- **AND** effective priority SHALL increase from `reset` through `app`

#### Scenario: [Contract] Full layer order holds without the prose stylesheet

- **WHEN** an application sets `use_prose_style=False`
- **THEN** the layer declaration listing all six layers SHALL still precede all layered rules
- **AND** `@layer app` rules SHALL retain the highest layered priority

### Requirement: Layout stylesheet lives in the layout layer [INV-CSSARCH-009]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/layout.css`, `index.css`, `__init__.py`

Source `index.css` SHALL import `layout.css` via plain `@import url("./layout.css");` between `tokens` and `components`, and `webcompy.ui._styles` SHALL expand it into bundled `index.<hash>.css` and single-file inline CSS inside `@layer layout`.

#### Scenario: [Contract] Layout stylesheet resides in the layout layer

- **WHEN** source `index.css` and the bundled UI stylesheet are loaded
- **THEN** source `index.css` SHALL contain `@import url("./layout.css");`, the bundle SHALL place `@layer layout` between `@layer tokens` and `@layer components`, and higher layers SHALL override it without `!important`
