# Spec Delta

## ADDED Requirements

### Requirement: The framework SHALL provide a CSS custom property file with light and dark token values [REQ-TOKENS-001]

- **Boundary**: `contract`

The framework SHALL provide `tokens.css` defining light token values on `:root` in the `tokens` cascade layer. The active dark theme SHALL override the same tokens on `:root`; the system theme SHALL apply those overrides only inside `@media (prefers-color-scheme: dark)`. Theme switching SHALL NOT use `data-theme` attributes.

#### Scenario: [Contract] Application uses a token

- **WHEN** a component's `scoped_style` references `var(--color-bg)` under the light theme, the dark theme, or the system theme with a dark OS preference
- **THEN** the resolved value SHALL be the light value in the first case and the dark value in the other two cases

### Requirement: The token set SHALL cover color, spacing, typography, radius, shadow, and syntax token categories [REQ-TOKENS-002]

- **Boundary**: `api`

The framework SHALL define six token categories: 16 color tokens, `--space-1` through `--space-8`, typography sizes and font stacks, `--radius-sm` through `--radius-lg`, `--shadow-sm` through `--shadow-lg`, and 10 syntax `--tok-*` tokens. Color, shadow, and syntax values SHALL match between stylesheet and runtime token set per theme.

#### Scenario: [API] Component references a typography token

- **WHEN** a component's `scoped_style` sets `font-size: var(--font-size-base)`
- **THEN** the rendered font size SHALL equal the active theme's `--font-size-base` value

#### Scenario: [API] Overlay or card references --shadow-lg

- **WHEN** a component or framework stylesheet references `var(--shadow-lg)`
- **THEN** `--shadow-lg` SHALL resolve to a non-empty shadow value in both light and dark themes

#### Scenario: [API] Component references an undefined token

- **WHEN** a component's `scoped_style` references a token name not defined in `tokens.css`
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

The framework SHALL write `tokens.css` to generated output at `/_webcompy-ui/tokens.css` and SHALL link `/_webcompy-ui/index.css` from the HTML `<head>`; that entry stylesheet SHALL import `tokens.css`. This SHALL hold in standalone builds, and loading tokens SHALL NOT require an external network request.

#### Scenario: [Contract] Standalone build links tokens.css

- **WHEN** an application is generated with standalone mode enabled
- **THEN** the output SHALL contain `tokens.css` under `/_webcompy-ui/`, the HTML SHALL link `/_webcompy-ui/index.css`, and no external request SHALL fetch the tokens

### Requirement: Token values SHALL follow the GitHub visual reference for light and dark [REQ-TOKENS-005]

- **Boundary**: `contract`

Token values SHALL follow the GitHub palette for surfaces, text, borders, accents, and syntax colors. Per theme, `--color-fg` on `--color-bg` and `--color-bg-card`, muted text, links, accent text, and `--tok-comment` on `--color-bg-code` SHALL each meet WCAG 2.1 AA contrast `>= 4.5:1`.

#### Scenario: [Contract] Default appearance matches the reference

- **WHEN** a developer adds `tokens.css` to a new application and writes no other CSS
- **THEN** the application SHALL render with GitHub-style light and dark backgrounds, text, and code highlighting, and every pair named above SHALL meet `>= 4.5:1` in both themes

## REMOVED Requirements

### Requirement: The framework SHALL provide a CSS custom property file with light and dark token values
**Reason**: Replaced by the refreshed `REQ-TOKENS-001` with a Boundary declaration, no private symbols or source paths, and verified light/dark/system emission.
**Migration**: See `REQ-TOKENS-001` in ADDED Requirements above.

### Requirement: The token set SHALL cover color, spacing, typography, radius, shadow, and syntax token categories
**Reason**: Replaced by the refreshed `REQ-TOKENS-002` with a Boundary declaration; parity is now scoped to the color, shadow, and syntax sets present in both sources.
**Migration**: See `REQ-TOKENS-002` in ADDED Requirements above.

### Requirement: The token file SHALL declare `color-scheme: light dark` on `:root`
**Reason**: Replaced by the refreshed `REQ-TOKENS-003` with a Boundary declaration and shortened native-control scenarios.
**Migration**: See `REQ-TOKENS-003` in ADDED Requirements above.

### Requirement: The token file SHALL be served as a static asset in standalone mode
**Reason**: Replaced by the refreshed `REQ-TOKENS-004` with a Boundary declaration and the verified `/_webcompy-ui/` output and link contract.
**Migration**: See `REQ-TOKENS-004` in ADDED Requirements above.

### Requirement: Token values SHALL follow the GitHub visual reference for light and dark
**Reason**: Replaced by the refreshed `REQ-TOKENS-005` with a Boundary declaration limited to contrast pairs verified in both themes.
**Migration**: See `REQ-TOKENS-005` in ADDED Requirements above.
