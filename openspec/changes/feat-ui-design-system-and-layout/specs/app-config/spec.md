## MODIFIED Requirements

### Requirement: WebComPyAppConfig.theme shall configure default theme and persistence behavior [REQ-CONFIG-023]

- **Boundary**: `api`

`WebComPyAppConfig.theme` SHALL accept `None` or a dict with `default` (`"light"`, `"dark"`, `"system"`; default `"system"`), `persist` (bool; default `True`), `preset` (`"default"`, `"slate"`, `"scientific"`; default `"default"`), and `density` (`"comfortable"`, `"compact"`; default `"comfortable"`). Unknown keys or invalid types/values SHALL raise `TypeError` or `ValueError` at construction. Only `default`/`persist` use `webcompy-theme`; `data-theme` is never set.

#### Scenario: [API] Default theme configuration

- **WHEN** a developer sets `WebComPyAppConfig(theme={"default": "dark", "preset": "scientific", "density": "compact"})` and no `webcompy-theme` cookie is present
- **THEN** the theme manager SHALL start at `Theme.DARK` with `preset="scientific"` and `density="compact"`
- **AND** SSR HTML SHALL emit a `:root` rule declaring `color-scheme: dark` with dark, preset, and density tokens inside `<style data-webcompy-dynamic>` without setting `data-theme` on `<html>`

#### Scenario: [API] Persistence disabled

- **WHEN** a developer sets `WebComPyAppConfig(theme={"default": "light", "persist": False})` and a user toggles the theme to dark
- **THEN** the dynamic style rule SHALL update to `color-scheme: dark` without setting `data-theme` on `<html>`
- **AND** no `webcompy-theme` cookie SHALL be written
- **AND** on a subsequent page load the theme SHALL return to `Theme.LIGHT`

#### Scenario: [API] Invalid theme default rejected

- **WHEN** a developer sets `WebComPyAppConfig(theme={"default": "sepia"})`
- **THEN** a `ValueError` SHALL be raised at construction

#### Scenario: [API] Invalid preset, density, or unknown key rejected

- **WHEN** a developer sets `WebComPyAppConfig(theme={"preset": "neon"})`, `theme={"density": "huge"}`, or `theme={"extra": True}`
- **THEN** a `ValueError` SHALL be raised at construction
