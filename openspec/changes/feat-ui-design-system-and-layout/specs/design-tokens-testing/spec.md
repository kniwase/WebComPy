## MODIFIED Requirements

### Requirement: token categories and parity verification [TEST-TOKENS-002]

- **Traces**: `REQ-TOKENS-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; spacing/radius/typography scales, shadows, semantic categories, stylesheet/runtime/`webcompy.ui.tokens` parity
- **Pass-Criteria**: SHALL hold: base scales and light/dark `--shadow-lg` match exact constants, and all theme-dependent token names match across `tokens.css`, `webcompy.ui.theme`, and `webcompy.ui.tokens`.

#### Scenario: Traced requirement 002 holds

- **WHEN** token names and values are read from `tokens.css`, both `webcompy.ui.theme` runtime theme sets, and `webcompy.ui.tokens`, and an undefined name is checked against the defined set
- **THEN** `--space-1` (`0.25rem`) through `--space-8` (`4rem`), `--font-size-base` (`1rem`), radius (`4px`/`6px`/`8px`), light/dark `--shadow-lg`, and full name-set parity across all base and semantic categories SHALL hold

## ADDED Requirements

### Requirement: Semantic tokens and Python token accessor parity verification [TEST-TOKENS-006]

- **Traces**: `REQ-TOKENS-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; surface elevation, status (`info`/`success`/`warning`/`danger`), focus-ring, z-index, density tokens, `webcompy.ui.tokens` and `webcompy.ui.theme` parity
- **Pass-Criteria**: SHALL hold: every token reference from `webcompy.ui.tokens` matches `var(--<name>)` declared in `tokens.css` under `@layer tokens` and registered in `webcompy.ui.theme`.

#### Scenario: Traced requirement 006 holds

- **WHEN** all attributes exported by `webcompy.ui.tokens` are compared against custom properties parsed from `tokens.css` and `webcompy.ui.theme`
- **THEN** every token reference SHALL resolve to a declared property in both `tokens.css` and the runtime token registry
