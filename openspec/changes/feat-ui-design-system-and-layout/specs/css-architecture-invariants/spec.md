## ADDED Requirements

### Requirement: Layout stylesheet lives in the layout layer [INV-CSSARCH-009]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/layout.css`, `packages/webcompy/src/webcompy/ui/_styles/index.css`

The framework SHALL provide a standard layout stylesheet whose rules wrap inside `@layer layout { ... }`, imported by `index.css` via plain `@import url("./layout.css");` after `tokens` and before `components`, so component styles and `app` layer styles override layout defaults without `!important` and single-file HTML inlining rewrites the import.

#### Scenario: [Contract] Layout stylesheet resides in the layout layer

- **WHEN** the framework default UI stylesheet bundle is loaded
- **THEN** `index.css` SHALL import `./layout.css` with a plain `@import url("./layout.css");` statement, `layout.css` rules SHALL reside inside `@layer layout` after `@layer tokens` and before `@layer components`, and `@layer components`/`@layer app` rules SHALL override them through cascade layer order
