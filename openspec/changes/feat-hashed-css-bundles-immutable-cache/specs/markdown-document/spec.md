## MODIFIED Requirements

### Requirement: A prose typography preset stylesheet shall be provided opt-in [REQ-MDDOC-006]

- **Boundary**: `end-user`

The framework SHALL ship a separate, content-hashed `prose.<hash>.css` typography preset under `/_webcompy-ui/`, NOT imported inside `index.<hash>.css`. It SHALL be linked automatically when `WebComPyAppConfig.use_prose_style` is `True` (default) and omitted when `False`. All rules SHALL be scoped under `.prose` in `@layer prose` referencing theme token variables.

#### Scenario: [EndUser] Stylesheet served and copied

- **WHEN** the dev server, prod server, or SSG output is inspected with default configuration
- **THEN** `prose.<hash>.css` SHALL be served/emitted under `/_webcompy-ui/` without being merged into `index.<hash>.css`, and `<head>` SHALL link `{base_url}_webcompy-ui/prose.<hash>.css`
- **AND** setting `use_prose_style=False` SHALL omit the link from `<head>`

#### Scenario: [EndUser] Scoped and themed rules

- **WHEN** `prose.<hash>.css` content is inspected
- **THEN** every rule selector SHALL be scoped under `.prose`, the rules SHALL live in `@layer prose`, and color and font values SHALL reference theme token variables

#### Scenario: [EndUser] Wide tables and long inline code stay within container

- **WHEN** a `.prose` article contains a wide `.prose-table-wrapper > table` and long unbroken inline `<code>` spans in a narrow column
- **THEN** `.prose-table-wrapper` SHALL scroll horizontally within the column width (`max-width: 100%; overflow-x: auto;`), inline `<code>` SHALL wrap within the column, and `.prose img` SHALL constrain `max-width: 100%; height: auto;`

#### Scenario: [EndUser] Code blocks have symmetric vertical spacing

- **WHEN** `prose.<hash>.css` content is inspected
- **THEN** it SHALL contain a `.prose pre` rule setting `margin: var(--space-4) 0`

#### Scenario: [EndUser] Prose layer declared after components

- **WHEN** `prose.<hash>.css` content is inspected
- **THEN** it SHALL declare `@layer reset, tokens, layout, components, prose, app;` before its `@layer prose` rules

#### Scenario: [EndUser] Code block stylesheet participates in the layer system

- **WHEN** the code block stylesheet is inspected
- **THEN** its rules SHALL be wrapped in `@layer components` so the prose `.prose pre` margin takes precedence over the base `margin: 0`
