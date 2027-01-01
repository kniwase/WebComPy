## MODIFIED Requirements

### Requirement: Prose typography preset verification [TEST-MDDOC-006]

- **Traces**: `REQ-MDDOC-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; hashed `prose.<hash>.css`, exclusion from `index`, default link on and `False` opt-out, `.prose` scoping, layer order
- **Pass-Criteria**: SHALL hold: `prose.<hash>.css` ships separate under `/_webcompy-ui/`, linked when `use_prose_style=True` and omitted when `False`, scoped in `@layer prose`.

#### Scenario: Traced requirement 006 holds

- **WHEN** served stylesheets, SSG output, and HTML heads under default and `use_prose_style=False` configs are inspected
- **THEN** every stated pass criterion SHALL hold with exact stylesheet-content and link equality
- **AND** `.prose pre` carries margin `var(--space-4) 0`, stated overflow declarations, and code block rules sit in `@layer components`.
