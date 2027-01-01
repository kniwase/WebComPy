# design-tokens Specification

## Purpose
CSS custom property design tokens (`tokens.css` and `webcompy.ui.theme` token definitions), color-scheme defaults, native form-control styling baselines, and WCAG 2.1 AA contrast guarantees across light and dark themes.

## Requirements

### Requirement: The framework SHALL provide a CSS custom property file with light and dark token values [REQ-TOKENS-001]

- **Boundary**: `contract`

The framework SHALL provide `tokens.css` defining light token values on `:root` in the `tokens` cascade layer. The active dark theme SHALL override the same tokens on `:root`; the system theme SHALL apply those overrides only inside `@media (prefers-color-scheme: dark)`. Theme switching SHALL NOT use `data-theme` attributes.

#### Scenario: [Contract] Application uses a token

- **WHEN** a component `StyleSheet` references `var(--color-bg)` under the light theme, the dark theme, or the system theme with a dark OS preference
- **THEN** the resolved value SHALL be the light value in the first case and the dark value in the other two cases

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

### Requirement: The token file SHALL declare `color-scheme: light dark` on `:root` [REQ-TOKENS-003]

- **Boundary**: `contract`

`tokens.css` SHALL declare `color-scheme: light dark` on `:root`. The light theme SHALL emit `color-scheme: light` and the dark theme `color-scheme: dark` on `:root`; the system theme SHALL emit `color-scheme: dark` only under `@media (prefers-color-scheme: dark)`. Native controls SHALL inherit `color-scheme` and use token foreground and surface colors.

#### Scenario: [Contract] Native form control follows the theme

- **WHEN** the user activates the light or dark theme, regardless of OS preference
- **THEN** `<button>`, `<input>`, `<select>`, and `<textarea>` SHALL render in the matching variant with the active `color-scheme` and tokenized surface and text defaults, without application-level CSS

#### Scenario: [Contract] Native control under inverted OS preference

- **WHEN** the OS preference is light and the dark theme is active, or the OS preference is dark and the light theme is active
- **THEN** native controls SHALL use foreground and background colors matching the active theme, with text-to-surface contrast at least `4.5:1` and no application-level overrides

### Requirement: The token file SHALL be served as a static asset in standalone mode [REQ-TOKENS-004]

- **Boundary**: `contract`

The framework SHALL inline the token stylesheet rules inside the bundled, content-hashed `/_webcompy-ui/index.<hash>.css` asset and link that file from the HTML `<head>`, without emitting a separate `/_webcompy-ui/tokens.css` file. This SHALL hold in standalone builds with zero external network requests.

#### Scenario: [Contract] Standalone build links tokens.css

- **WHEN** an application is generated with standalone mode enabled
- **THEN** `/_webcompy-ui/index.<hash>.css` SHALL exist containing `@layer tokens` rules, `/_webcompy-ui/tokens.css` SHALL NOT be emitted, the HTML SHALL link `{base_url}_webcompy-ui/index.<hash>.css`, and no external request SHALL fetch the tokens

### Requirement: Token values SHALL follow the GitHub visual reference for light and dark [REQ-TOKENS-005]

- **Boundary**: `contract`

Token values SHALL follow the GitHub palette for surfaces, text, borders, accents, and syntax colors. Per theme, `--color-fg` on `--color-bg` and `--color-bg-card`, muted text, links, accent text, and `--tok-comment` on `--color-bg-code` SHALL each meet WCAG 2.1 AA contrast `>= 4.5:1`.

#### Scenario: [Contract] Default appearance matches the reference

- **WHEN** a developer adds `tokens.css` to a new application and writes no other CSS
- **THEN** the application SHALL render with GitHub-style light and dark backgrounds, text, and code highlighting, and every pair named above SHALL meet `>= 4.5:1` in both themes

### Requirement: The framework SHALL provide semantic tokens with lazy typed Python accessors [REQ-TOKENS-006]

- **Boundary**: `api`

`tokens.css` SHALL define semantic surface, status (`info`/`success`/`warning`/`danger`, `>= 4.5:1` fg/subtle), focus-ring, control-height, z-index, and chart (`1..8`) tokens in `@layer tokens`, with semantic `--color-*` keys mirrored in `LIGHT_TOKENS`/`DARK_TOKENS`. Lazy `webcompy.ui.tokens` SHALL expose `Tokens` accessors returning `"var(--<token>)"` matching `tokens.css`.

#### Scenario: [API] Typed Python token accessor resolves to exact CSS custom property

- **WHEN** `Tokens.{color,space,radius,shadow,font,z,control,chart}` (`--color-bg-{subtle,hover,active}`, `--color-{info,success,warning,danger}-{fg,subtle,border}`, `--color-focus-ring`, `--control-height-{sm,md,lg}`, `--z-{base,dropdown,sticky,overlay,modal,popover,toast,tooltip}`, `--color-chart-1..8`) are imported and referenced in a `StyleSheet`
- **THEN** each constant SHALL return `"var(--<name>)"` matching `tokens.css`, semantic `--color-*` keys SHALL match `LIGHT_TOKENS`/`DARK_TOKENS`, and importing `webcompy.ui` alone SHALL NOT eagerly load `webcompy.ui.tokens`
