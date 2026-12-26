## ADDED Requirements

### Requirement: ThemeManager preset and density mode verification [TEST-THEME-009]

- **Traces**: `REQ-THEME-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; presets (`default`/`slate`/`scientific`), density (`comfortable`/`compact`), WCAG 2.1 AA ratios, SSR/CSR parity, zero `data-theme`, invalid `ValueError`
- **Pass-Criteria**: SHALL hold: every `(preset, density)` pair emits identical SSR/CSR CSS without DOM attributes or storage reads, meets WCAG 2.1 AA contrast, and rejects unknown names.

#### Scenario: Traced requirement 009 holds

- **WHEN** `ThemeManager` is configured across all `(preset, density)` combinations in SSR and CSR, WCAG 2.1 contrast is computed for text pairs (`--color-fg`/`--color-bg`, `--color-fg`/`--color-bg-card`, `--color-fg-muted`/`--color-bg`, `--color-link`/`--color-bg`, `--color-on-accent`/`--color-accent`, status fg/surface) and focus/non-text pairs, and an unknown preset or density is passed
- **THEN** SSR and CSR CSS outputs SHALL match byte-for-byte with zero `data-theme` attributes, text pairs SHALL be `>= 4.5:1`, focus/non-text pairs SHALL be `>= 3:1`, and unknown values SHALL raise `ValueError`
