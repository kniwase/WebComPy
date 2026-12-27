## MODIFIED Requirements

### Requirement: The token set SHALL cover color, spacing, typography, radius, shadow, and syntax token categories [REQ-TOKENS-002]

- **Boundary**: `api`

The framework SHALL define six base token categories: 16 color tokens, `--space-1` through `--space-8`, typography sizes and font stacks, `--radius-sm` through `--radius-lg`, `--shadow-sm` through `--shadow-lg`, and 10 syntax `--tok-*` tokens, extended by `REQ-TOKENS-006`. Theme-dependent color, shadow, and syntax values SHALL match between `tokens.css` and `webcompy.ui.theme` per theme.

#### Scenario: [API] Component references a typography token

- **WHEN** a component `StyleSheet` sets `font-size: var(--font-size-base)`
- **THEN** the rendered font size SHALL equal the active theme's `--font-size-base` value

#### Scenario: [API] Overlay or card references --shadow-lg

- **WHEN** a component or framework stylesheet references `var(--shadow-lg)`
- **THEN** `--shadow-lg` SHALL resolve to a non-empty shadow value in both light and dark themes

#### Scenario: [API] Component references an undefined token

- **WHEN** a component `StyleSheet` references a token name not defined in `tokens.css`
- **THEN** the browser SHALL treat the CSS property as invalid

## ADDED Requirements

### Requirement: The framework SHALL provide semantic tokens with lazy typed Python accessors [REQ-TOKENS-006]

- **Boundary**: `api`

`tokens.css` SHALL define semantic surface, status (`info`/`success`/`warning`/`danger`, `>= 4.5:1` fg/subtle), focus-ring, control-height, z-index, and chart (`1..8`) tokens in `@layer tokens`, with semantic `--color-*` keys mirrored in `LIGHT_TOKENS`/`DARK_TOKENS`. Lazy `webcompy.ui.tokens` SHALL expose `Tokens` accessors returning `"var(--<token>)"` matching `tokens.css`.

#### Scenario: [API] Typed Python token accessor resolves to exact CSS custom property

- **WHEN** `Tokens.{color,space,radius,shadow,font,z,control,chart}` (`--color-bg-{subtle,hover,active}`, `--color-{info,success,warning,danger}-{fg,subtle,border}`, `--color-focus-ring`, `--control-height-{sm,md,lg}`, `--z-{base,dropdown,sticky,overlay,modal,popover,toast,tooltip}`, `--color-chart-1..8`) are imported and referenced in a `StyleSheet`
- **THEN** each constant SHALL return `"var(--<name>)"` matching `tokens.css`, semantic `--color-*` keys SHALL match `LIGHT_TOKENS`/`DARK_TOKENS`, and importing `webcompy.ui` alone SHALL NOT eagerly load `webcompy.ui.tokens`
