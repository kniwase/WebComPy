## MODIFIED Requirements

### Requirement: A prose typography preset stylesheet shall be provided opt-in [REQ-MDDOC-006]

- **Boundary**: `end-user`

The framework SHALL provide an opt-in `prose.css` typography preset served at `/_webcompy-ui/prose.css` and copied during SSG, and SHALL NOT import it into the default stylesheet, so it is not linked automatically. Its rules SHALL be scoped under `.prose` in `@layer prose` and SHALL reference theme token variables for colors, spacing, and fonts.

#### Scenario: [EndUser] Stylesheet served and copied

- **WHEN** the dev server or SSG output is inspected
- **THEN** `prose.css` SHALL be available at `/_webcompy-ui/prose.css` without being linked automatically

#### Scenario: [EndUser] Scoped and themed rules

- **WHEN** `prose.css` content is inspected
- **THEN** every rule selector SHALL be scoped under `.prose`, the rules SHALL live in `@layer prose`, and color and font values SHALL reference theme token variables

#### Scenario: [EndUser] Wide tables and long inline code stay within container

- **WHEN** a `.prose` article contains a wide `.prose-table-wrapper > table` and long unbroken inline `<code>` spans in a narrow column
- **THEN** `.prose-table-wrapper` SHALL scroll horizontally within the column width (`max-width: 100%; overflow-x: auto;`), inline `<code>` SHALL wrap within the column, and `.prose img` SHALL constrain `max-width: 100%; height: auto;`

#### Scenario: [EndUser] Code blocks have symmetric vertical spacing

- **WHEN** `prose.css` content is inspected
- **THEN** it SHALL contain a `.prose pre` rule setting `margin: var(--space-4) 0`

#### Scenario: [EndUser] Prose layer declared after components

- **WHEN** `prose.css` content is inspected
- **THEN** it SHALL declare `@layer reset, tokens, layout, components, prose, app;` before its `@layer prose` rules

#### Scenario: [EndUser] Code block stylesheet participates in the layer system

- **WHEN** the code block stylesheet is inspected
- **THEN** its rules SHALL be wrapped in `@layer components` so the prose `.prose pre` margin takes precedence over the base `margin: 0`
