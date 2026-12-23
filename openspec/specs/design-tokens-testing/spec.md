# design-tokens-testing Specification

## Purpose

Verification specification for `design-tokens`: each requirement traces exactly one `REQ-TOKENS-*` requirement to deterministic, environment-independent pass criteria with exact token values and contrast ratios. All checks run at tier-1 in CPython against the bundled stylesheets, runtime token sets, emitted theme CSS strings, and generated output, without a browser or network.

## Requirements

### Requirement: token file light/dark values verification [TEST-TOKENS-001]

- **Traces**: `REQ-TOKENS-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; root light token declaration, light theme CSS exact form, dark theme override declaration, system theme media-scoped override, absence of `data-theme`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the stylesheet defines `--color-bg: #ffffff` on `:root`; light theme CSS equals `":root {\n  color-scheme: light;\n}"` with no token declarations; dark theme CSS carries `--color-bg: #0d1117 !important;`; system theme CSS carries that dark declaration only inside `@media (prefers-color-scheme: dark)`; no source contains `data-theme`.

#### Scenario: Traced requirement 001 holds

- **WHEN** the stylesheet text and the three theme CSS strings are produced
- **THEN** every stated pass criterion SHALL hold with exact string equality, and dark theme CSS SHALL begin `":root {\n  color-scheme: dark;\n  --color-bg: #0d1117 !important;"`

### Requirement: token categories and parity verification [TEST-TOKENS-002]

- **Traces**: `REQ-TOKENS-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; spacing and radius scale values, base font size, light and dark shadow values, stylesheet-runtime token name parity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: spacing runs `--space-1: 0.25rem` to `--space-8: 4rem`, `--font-size-base: 1rem`, and radius values are `4px`, `6px`, `8px`; light `--shadow-lg` equals `"0 8px 24px rgba(140, 149, 159, 0.2)"` and dark `--shadow-lg` equals `"0 8px 24px rgba(0, 0, 0, 0.6)"`; the 29 color, shadow, and syntax names match across stylesheet and runtime sets.

#### Scenario: Traced requirement 002 holds

- **WHEN** token names and values are read from the stylesheet and both runtime theme sets, and an undefined name is checked against the defined set
- **THEN** every stated pass criterion SHALL hold with exact name-set and value equality

### Requirement: color-scheme and native control defaults verification [TEST-TOKENS-003]

- **Traces**: `REQ-TOKENS-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; root `color-scheme` declaration, light and dark theme emission, media-scoped system theme emission, reset native-control declarations, card background and border exclusions for checkbox/radio/range/color/file inputs
- **Pass-Criteria**: The traced behavior SHALL hold exactly: stylesheet `:root` contains `color-scheme: light dark;`; themes emit light, dark, and media-scoped dark `color-scheme`; reset native-control rules match the scenario's exact declarations, card background/border excluding checkbox, radio, range, color, and file inputs.

#### Scenario: Traced requirement 003 holds

- **WHEN** the stylesheet and reset rules and the three theme CSS strings are inspected
- **THEN** every stated pass criterion SHALL hold with exact string equality: light CSS equals `":root {\n  color-scheme: light;\n}"`, dark CSS begins `":root {\n  color-scheme: dark;\n"`, system CSS begins `"@media (prefers-color-scheme: dark) {\n  :root {\n    color-scheme: dark;"`, and reset rules contain `color-scheme: inherit`, `color: var(--color-fg)`, `background-color: var(--color-bg-card)`, and `border: 1px solid var(--color-border)`

### Requirement: static asset serving verification [TEST-TOKENS-004]

- **Traces**: `REQ-TOKENS-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; standalone token stylesheet byte equality, hashed entry stylesheet link, hashed token import inside entry stylesheet, scheme-free asset href
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generated output contains `/_webcompy-ui/tokens.css` byte-equal to the bundled stylesheet; HTML links `{base_url}_webcompy-ui/index.css?v={hash}` where `{hash}` is the first 8 hex chars of the SHA-256 of the emitted `index.css`; no token or index href contains an `http://` or `https://` scheme.

#### Scenario: Traced requirement 004 holds

- **WHEN** output is generated in standalone mode and the emitted files and HTML head are inspected
- **THEN** every stated pass criterion SHALL hold with exact byte, path, and href equality, and emitted `index.css` SHALL import `./tokens.css?v={hash}` with the SHA-256 prefix of `tokens.css` content

### Requirement: GitHub palette and WCAG contrast verification [TEST-TOKENS-005]

- **Traces**: `REQ-TOKENS-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; light theme six-pair contrast ratios, dark theme six-pair contrast ratios, WCAG 2.1 AA 4.5:1 minimum
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the six pair ratios named in the scenario are, light, `15.80:1`, `15.80:1`, `6.39:1`, `5.19:1`, `5.19:1`, `5.74:1` and, dark, `16.02:1`, `14.64:1`, `6.31:1`, `6.11:1`, `4.63:1`, `5.62:1`; every ratio SHALL be `>= 4.5:1`.

#### Scenario: Traced requirement 005 holds

- **WHEN** WCAG 2.1 relative-luminance contrast is computed for `--color-fg`/`--color-bg`, `--color-fg`/`--color-bg-card`, `--color-fg-muted`/`--color-bg`, `--color-link`/`--color-bg`, `--color-on-accent`/`--color-accent`, and `--tok-comment`/`--color-bg-code` in each theme's exact token values
- **THEN** every computed ratio SHALL equal the stated two-decimal constant in pair order and SHALL be `>= 4.5:1`
