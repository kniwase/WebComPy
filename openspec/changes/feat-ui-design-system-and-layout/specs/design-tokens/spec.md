## MODIFIED Requirements

### Requirement: The token set SHALL cover color, spacing, typography, radius, shadow, and syntax token categories [REQ-TOKENS-002]

- **Boundary**: `api`

The framework SHALL define color, spacing (`--space-1`–`--space-8`), typography, radius (`--radius-sm`–`--radius-lg`), shadow (`--shadow-sm`–`--shadow-lg`), and syntax `--tok-*` tokens, extended by semantic tokens in `REQ-TOKENS-006`. Theme-dependent values SHALL match across `tokens.css`, `webcompy.ui.theme`, and `webcompy.ui.tokens` per theme.

#### Scenario: [API] Component references a typography token

- **WHEN** a component stylesheet sets `font-size: var(--font-size-base)`
- **THEN** the rendered font size SHALL equal the active theme's `--font-size-base` value

#### Scenario: [API] Overlay or card references --shadow-lg

- **WHEN** a component or framework stylesheet references `var(--shadow-lg)`
- **THEN** `--shadow-lg` SHALL resolve to a non-empty shadow value in both light and dark themes

#### Scenario: [API] Component references an undefined token

- **WHEN** a component stylesheet references a token name not defined in `tokens.css`
- **THEN** the browser SHALL treat the CSS property as invalid

## ADDED Requirements

### Requirement: The framework SHALL provide semantic surface, status, z-index, and density tokens with typed Python accessors [REQ-TOKENS-006]

- **Boundary**: `api`

`tokens.css` SHALL define semantic surface elevation, status (`info`, `success`, `warning`, `danger`), focus-ring, z-index, and density custom properties in `@layer tokens`, synchronized with the `webcompy.ui.theme` runtime token registry, and `webcompy.ui.tokens` SHALL expose typed Python constants returning `"var(--<token>)"` matching every defined CSS token name.

#### Scenario: [API] Typed Python token accessor resolves to exact CSS custom property

- **WHEN** an application references `webcompy.ui.tokens` constants in a `StyleSheet`
- **THEN** each constant SHALL return `"var(--<name>)"` whose `<name>` exists in both `tokens.css` and the `webcompy.ui.theme` runtime token set
