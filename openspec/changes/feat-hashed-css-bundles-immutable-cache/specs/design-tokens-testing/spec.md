## MODIFIED Requirements

### Requirement: static asset serving verification [TEST-TOKENS-004]

- **Traces**: `REQ-TOKENS-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bundled `@layer tokens` in hashed `index.<hash>.css`, absent `/_webcompy-ui/tokens.css`, scheme-free href
- **Pass-Criteria**: SHALL hold: output emits `/_webcompy-ui/index.<hash>.css` with `@layer tokens` (no `tokens.css` or `@import url(`) and links `{base_url}_webcompy-ui/index.<hash>.css`.

#### Scenario: Traced requirement 004 holds

- **WHEN** output is generated in standalone mode and emitted files and HTML head are inspected
- **THEN** every stated pass criterion SHALL hold with exact path, hash, and href equality
- **AND** No index href contains an `http://` or `https://` scheme.
