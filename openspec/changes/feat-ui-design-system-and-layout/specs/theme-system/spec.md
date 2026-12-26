## ADDED Requirements

### Requirement: ThemeManager SHALL support built-in theme presets and density modes [REQ-THEME-009]

- **Boundary**: `api`

`ThemeManager` SHALL accept `preset` (`"default"`, `"slate"`, `"scientific"`) and `density` (`"comfortable"`, `"compact"`), expose non-persisted signals/properties/setters, raise `ValueError` on unknown names, keep `("default", "comfortable")` byte-identical to base CSS, emit overrides without `data-theme`, and meet WCAG 2.1 AA.

#### Scenario: [API] Switching preset and density updates emitted theme CSS

- **WHEN** `ThemeManager` uses `("default", "comfortable")` and switches via `preset_signal`/`preset`/`set_preset("scientific")` and `density_signal`/`density`/`set_density("compact")` across `LIGHT`, `DARK`, and `SYSTEM`
- **THEN** `("default", "comfortable")` SHALL emit CSS byte-identical to base theme output, `("scientific", "compact")` SHALL emit identical SSR/CSR and pre-paint overrides without `data-theme` or cookie/`localStorage` writes, and WCAG 2.1 AA contrast SHALL hold in light and dark modes

#### Scenario: [API] Invalid preset or density name raises ValueError

- **WHEN** `ThemeManager` receives an unknown preset or density identifier in construction or setter calls
- **THEN** it SHALL raise `ValueError`
