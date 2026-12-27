## MODIFIED Requirements

### Requirement: The framework SHALL provide a CSS custom property file with light and dark token values [REQ-TOKENS-001]

- **Boundary**: `contract`

The framework SHALL provide `tokens.css` defining light token values on `:root` in the `tokens` cascade layer. The active dark theme SHALL override the same tokens on `:root`; the system theme SHALL apply those overrides only inside `@media (prefers-color-scheme: dark)`. Theme switching SHALL NOT use `data-theme` attributes.

#### Scenario: [Contract] Application uses a token

- **WHEN** a component `StyleSheet` references `var(--color-bg)` under the light theme, the dark theme, or the system theme with a dark OS preference
- **THEN** the resolved value SHALL be the light value in the first case and the dark value in the other two cases

### Requirement: The token set SHALL cover color, spacing, typography, radius, shadow, and syntax token categories [REQ-TOKENS-002]

- **Boundary**: `api`

The framework SHALL define six token categories: 16 color tokens, `--space-1` through `--space-8`, typography sizes and font stacks, `--radius-sm` through `--radius-lg`, `--shadow-sm` through `--shadow-lg`, and 10 syntax `--tok-*` tokens. Color, shadow, and syntax values SHALL match between stylesheet and runtime token set per theme.

#### Scenario: [API] Component references a typography token

- **WHEN** a component `StyleSheet` sets `font-size: var(--font-size-base)`
- **THEN** the rendered font size SHALL equal the active theme's `--font-size-base` value

#### Scenario: [API] Overlay or card references --shadow-lg

- **WHEN** a component or framework stylesheet references `var(--shadow-lg)`
- **THEN** `--shadow-lg` SHALL resolve to a non-empty shadow value in both light and dark themes

#### Scenario: [API] Component references an undefined token

- **WHEN** a component `StyleSheet` references a token name not defined in `tokens.css`
- **THEN** the browser SHALL treat the CSS property as invalid
