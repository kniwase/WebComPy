## MODIFIED Requirements

### Requirement: token categories and parity verification [TEST-TOKENS-002]

- **Traces**: `REQ-TOKENS-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; base scales, light/dark `--shadow-lg`, stylesheet/runtime parity, undefined token check
- **Pass-Criteria**: SHALL match `--space-1..8` (`0.25rem..4rem`), `--font-size-base: 1rem`, radii `4/6/8px`, light/dark `--shadow-lg`, and 29 base + theme-dependent names across `tokens.css` and `webcompy.ui.theme`.

#### Scenario: Traced requirement 002 holds

- **WHEN** token names and values are read from `tokens.css` and both `webcompy.ui.theme` runtime sets (checking light `--shadow-lg` `"0 8px 24px rgba(140, 149, 159, 0.2)"`, dark `"0 8px 24px rgba(0, 0, 0, 0.6)"`, and an undefined name)
- **THEN** every stated pass criterion SHALL hold with exact name-set and value equality, and the undefined name SHALL NOT exist in either set

## ADDED Requirements

### Requirement: Semantic tokens and Python token accessor parity verification [TEST-TOKENS-006]

- **Traces**: `REQ-TOKENS-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; semantic token families, status contrast `>= 4.5:1`, `Tokens.*` parity, lazy `webcompy.ui.tokens` import
- **Pass-Criteria**: SHALL match every `Tokens.*` `"var(--<name>)"` to `tokens.css` (`@layer tokens`), pass `>= 4.5:1` status fg/subtle contrast, and keep `webcompy.ui.tokens` lazy on `webcompy.ui` import.

#### Scenario: Traced requirement 006 holds

- **WHEN** all `Tokens.*` constants are compared against `tokens.css` properties, status contrast is computed, and `webcompy.ui` is imported in a fresh interpreter
- **THEN** exact name parity, `>= 4.5:1` status contrast, and lazy loading of `webcompy.ui.tokens` SHALL hold
