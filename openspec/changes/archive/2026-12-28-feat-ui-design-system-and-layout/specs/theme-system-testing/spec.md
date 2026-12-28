## ADDED Requirements

### Requirement: ThemeManager preset and density mode verification [TEST-THEME-009]

- **Traces**: `REQ-THEME-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `(preset, density)` pairs, base-pair parity, `LIGHT`/`DARK`/`SYSTEM` + pre-paint SSR/CSR parity, zero storage/attrs, WCAG 2.1 AA, `ValueError`
- **Pass-Criteria**: SHALL match base `TEST-TOKENS-001`/`003` for `("default", "comfortable")`, match SSR/CSR/pre-paint without `data-theme`/cookies, pass text `>= 4.5:1` and focus `>= 3:1`, and raise `ValueError` for unknown names.

#### Scenario: Traced requirement 009 holds

- **WHEN** `ThemeManager` runs across all `(preset, density)` and `Theme` combinations (plus pre-paint variants), contrast is computed for text (`--color-fg`/`--color-bg`, `--color-fg`/`--color-bg-card`, `--color-fg-muted`/`--color-bg`, `--color-link`/`--color-bg`, `--color-on-accent`/`--color-accent`, `--tok-comment`/`--color-bg-code`, `--color-{info,success,warning,danger}-fg`/`-subtle`) and focus (`--color-focus-ring` vs `--color-bg`, `--color-bg-card`), and unknown values are passed
- **THEN** parity, base-pair equality, zero storage writes/attributes, WCAG ratios (`>= 4.5:1` text, `>= 3:1` focus), and `ValueError` SHALL hold exactly
