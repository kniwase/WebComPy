## MODIFIED Requirements

### Requirement: Prose typography preset verification [TEST-MDDOC-006]

- **Traces**: `REQ-MDDOC-006`
- **Tier**: tier-1
- **Boundary-Classes**: `end-user`; prose stylesheet serving and SSG copy, default import absence, `.prose` scoping and six-layer order, typography margin and overflow declarations, code block layer membership
- **Pass-Criteria**: SHALL hold: `prose.css` is served at `/_webcompy-ui/prose.css`, absent from default imports, and scoped under `.prose` in `@layer prose` with layer order `@layer reset, tokens, layout, components, prose, app;`.

#### Scenario: Traced requirement 006 holds

- **WHEN** the served stylesheets and SSG output are inspected
- **THEN** every stated pass criterion SHALL hold with exact stylesheet-content equality
- **AND** `.prose pre` carries margin `var(--space-4) 0` and the stated overflow declarations, and code block rules sit in `@layer components`.
