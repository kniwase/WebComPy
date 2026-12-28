# design-tokens-testing Specification

## Purpose

Verification specification for `design-tokens`: each requirement traces exactly one `REQ-TOKENS-*` requirement to deterministic, environment-independent pass criteria with exact token values and contrast ratios. All checks run at tier-1 in CPython against the bundled stylesheets, runtime token sets, emitted theme CSS strings, and generated output, without a browser or network.

## Requirements

### Requirement: token file light/dark values verification [TEST-TOKENS-001]

- **Traces**: `REQ-TOKENS-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; root light token, `("default", "comfortable")` light CSS, dark/system overrides, zero `data-theme`
- **Pass-Criteria**: SHALL define `--color-bg: #ffffff` on `:root`; emit `":root {\n  color-scheme: light;\n}"` for `("default", "comfortable")` light (overrides allowed if non-default); emit `--color-bg: #0d1117 !important;` in dark.

#### Scenario: Traced requirement 001 holds

- **WHEN** the stylesheet text and the three theme CSS strings are produced (with `("default", "comfortable")` and non-default presets)
- **THEN** every stated pass criterion SHALL hold with exact string equality, and dark theme CSS SHALL begin `":root {\n  color-scheme: dark;\n  --color-bg: #0d1117 !important;"`
- **AND** System theme CSS carries that dark declaration only inside `@media (prefers-color-scheme: dark)`; no source contains `data-theme`.

### Requirement: token categories and parity verification [TEST-TOKENS-002]

- **Traces**: `REQ-TOKENS-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; base scales, light/dark `--shadow-lg`, stylesheet/runtime parity, undefined token check
- **Pass-Criteria**: SHALL match `--space-1..8` (`0.25rem..4rem`), `--font-size-base: 1rem`, radii `4/6/8px`, light/dark `--shadow-lg`, and the 29 base + new semantic `--color-*` names across `tokens.css` and `LIGHT_TOKENS`/`DARK_TOKENS`.

#### Scenario: Traced requirement 002 holds

- **WHEN** token names and values are read from `tokens.css` and both `webcompy.ui.theme` runtime sets (checking light `--shadow-lg` `"0 8px 24px rgba(140, 149, 159, 0.2)"`, dark `"0 8px 24px rgba(0, 0, 0, 0.6)"`, and an undefined name)
- **THEN** every stated pass criterion SHALL hold with exact name-set and value equality, and the undefined name SHALL NOT exist in either set

### Requirement: color-scheme and native control defaults verification [TEST-TOKENS-003]

- **Traces**: `REQ-TOKENS-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; root `color-scheme`, `("default", "comfortable")` light/dark/system emission, reset native-control rules
- **Pass-Criteria**: SHALL declare `color-scheme: light dark;` on `:root`; emit light (`("default", "comfortable")` exact, overrides if non-default), dark, and media-scoped dark `color-scheme`.

#### Scenario: Traced requirement 003 holds

- **WHEN** the stylesheet and reset rules and the three theme CSS strings are inspected (with `("default", "comfortable")` baseline)
- **THEN** every stated pass criterion SHALL hold with exact string equality: light CSS equals `":root {\n  color-scheme: light;\n}"`, dark CSS begins `":root {\n  color-scheme: dark;\n"`, system CSS begins `"@media (prefers-color-scheme: dark) {\n  :root {\n    color-scheme: dark;"`, and reset rules contain `color-scheme: inherit`, `color: var(--color-fg)`, `background-color: var(--color-bg-card)`, and `border: 1px solid var(--color-border)`
- **AND** Reset native-control rules match the scenario's exact declarations, card background/border excluding checkbox, radio, range, color, and file inputs.

### Requirement: static asset serving verification [TEST-TOKENS-004]

- **Traces**: `REQ-TOKENS-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; standalone token stylesheet byte equality, hashed entry stylesheet link, hashed token import inside entry stylesheet, scheme-free asset href
- **Pass-Criteria**: SHALL hold: generated output contains `/_webcompy-ui/tokens.css` byte-equal to the bundled stylesheet; HTML links `{base_url}_webcompy-ui/index.css?v={hash}` where `{hash}` is the first 8 hex chars of the SHA-256 of the emitted `index.css`.

#### Scenario: Traced requirement 004 holds

- **WHEN** output is generated in standalone mode and the emitted files and HTML head are inspected
- **THEN** every stated pass criterion SHALL hold with exact byte, path, and href equality, and emitted `index.css` SHALL import `./tokens.css?v={hash}` with the SHA-256 prefix of `tokens.css` content
- **AND** No token or index href contains an `http://` or `https://` scheme.

### Requirement: GitHub palette and WCAG contrast verification [TEST-TOKENS-005]

- **Traces**: `REQ-TOKENS-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; light theme six-pair contrast ratios, dark theme six-pair contrast ratios, WCAG 2.1 AA 4.5:1 minimum
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the six pair ratios named in the scenario are, light, `15.80:1`, `15.80:1`, `6.39:1`, `5.19:1`, `5.19:1`, `5.74:1` and, dark, `16.02:1`, `14.64:1`, `6.31:1`, `6.11:1`, `4.63:1`, `5.62:1`; every ratio SHALL be `>= 4.5:1`.

#### Scenario: Traced requirement 005 holds

- **WHEN** WCAG 2.1 relative-luminance contrast is computed for `--color-fg`/`--color-bg`, `--color-fg`/`--color-bg-card`, `--color-fg-muted`/`--color-bg`, `--color-link`/`--color-bg`, `--color-on-accent`/`--color-accent`, and `--tok-comment`/`--color-bg-code` in each theme's exact token values
- **THEN** every computed ratio SHALL equal the stated two-decimal constant in pair order and SHALL be `>= 4.5:1`

### Requirement: Semantic tokens and Python token accessor parity verification [TEST-TOKENS-006]

- **Traces**: `REQ-TOKENS-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; semantic token families, `--z-*`, `LIGHT_TOKENS`/`DARK_TOKENS`, status contrast `>= 4.5:1`, `Tokens.*`, lazy import
- **Pass-Criteria**: SHALL match `Tokens.*` `"var(--<name>)"` to `tokens.css` (incl. 8 `--z-*`), mirror semantic `--color-*` in `LIGHT_TOKENS`/`DARK_TOKENS`, pass `>= 4.5:1` contrast, and keep `webcompy.ui.tokens` lazy.

#### Scenario: Traced requirement 006 holds

- **WHEN** all `Tokens.*` constants (including `--z-{base,dropdown,sticky,overlay,modal,popover,toast,tooltip}`) are compared against `tokens.css` and `LIGHT_TOKENS`/`DARK_TOKENS`, status contrast is computed, and `webcompy.ui` is imported in a fresh interpreter
- **THEN** exact name parity, `>= 4.5:1` status contrast, and lazy loading of `webcompy.ui.tokens` SHALL hold
