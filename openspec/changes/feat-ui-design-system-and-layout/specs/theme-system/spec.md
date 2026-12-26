## ADDED Requirements

### Requirement: ThemeManager SHALL support built-in theme presets and density modes [REQ-THEME-009]

- **Boundary**: `api`

`ThemeManager` SHALL accept app-configured `preset` (`"default"`, `"slate"`, `"scientific"`) and `density` (`"comfortable"`, `"compact"`) reactive signals (non-persisted; no cookies or `localStorage`), emit identical SSR and CSR CSS overrides before first paint with zero FOUC and no `data-theme` attributes, meet WCAG 2.1 AA contrast (`>= 4.5:1` text, `>= 3:1` non-text/focus rings) in light and dark modes, and raise `ValueError` for unknown names.

#### Scenario: [API] Switching preset and density updates emitted theme CSS

- **WHEN** `ThemeManager` switches `preset` to `"scientific"` and `density` to `"compact"`
- **THEN** SSR and CSR emitted theme CSS SHALL include identical `scientific` palette overrides (meeting `>= 4.5:1` text contrast and `>= 3:1` non-text/focus-ring contrast in light and dark modes) and `compact` spacing custom properties without setting `data-theme` DOM attributes

#### Scenario: [API] Invalid preset or density name raises ValueError

- **WHEN** `ThemeManager` receives an unknown preset or density identifier
- **THEN** it SHALL raise `ValueError`
