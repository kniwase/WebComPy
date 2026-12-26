## ADDED Requirements

### Requirement: Layout stylesheet lives in the layout layer [INV-CSSARCH-009]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ui/_styles/layout.css`, `packages/webcompy/src/webcompy/ui/_styles/index.css`

The framework SHALL provide a standard layout stylesheet in the `layout` cascade layer, imported by `index.css` after `tokens` and before `components`, so component styles and `app` layer styles override layout defaults without `!important`.

#### Scenario: [Contract] Layout stylesheet resides in the layout layer

- **WHEN** the framework default UI stylesheet bundle is loaded
- **THEN** `layout.css` rules SHALL reside inside `@layer layout` after `@layer tokens` and before `@layer components`
- **AND** rules in `@layer components` and `@layer app` SHALL override `@layer layout` declarations through cascade layer order
