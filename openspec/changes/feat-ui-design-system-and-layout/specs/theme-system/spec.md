## MODIFIED Requirements

### Requirement: The framework SHALL provide a `ThemeManager` class [REQ-THEME-002]

- **Boundary**: `api`

`ThemeManager` SHALL own a `Theme` signal and computed CSS string registered via `app.append_style` by `register_style()`, without setting `data-theme`. For `("default", "comfortable")`, `LIGHT` SHALL declare only `color-scheme: light`; non-default `preset`/`density` adds override declarations. `DARK` declares `color-scheme: dark` with dark tokens; `SYSTEM` scopes dark tokens to `@media (prefers-color-scheme: dark)`.

#### Scenario: [API] Creating a ThemeManager stores the initial value

- **WHEN** a `ThemeManager` is created with `initial=Theme.DARK` and a `WebComPyApp` instance
- **THEN** `manager.value` SHALL be `Theme.DARK`
- **AND** the computed CSS SHALL declare `color-scheme: dark` with dark token overrides
- **AND** no `data-theme` attribute SHALL be added to the `<html>` element

#### Scenario: [API] Registering the manager installs a reactive style

- **WHEN** `manager.register_style()` is called
- **THEN** exactly one computed style SHALL be passed to `app.append_style`
- **AND** a `<style data-webcompy-dynamic>` element SHALL appear in the rendered head
- **AND** subsequent signal updates SHALL update that element's content reactively

#### Scenario: [API] Updating the theme updates the injected CSS

- **WHEN** `ThemeManager.set(Theme.LIGHT)` is called with persistence enabled (the default) and `("default", "comfortable")` active
- **THEN** `manager.value` SHALL be `Theme.LIGHT`
- **AND** the injected style content SHALL declare `:root { color-scheme: light; }` (plus preset/density overrides when non-default)
- **AND** a `webcompy-theme=light` cookie SHALL be set with `Max-Age` of 31536000, `Path=/`, and `SameSite=Lax`

#### Scenario: [API] Selecting the system theme uses a media query

- **WHEN** `ThemeManager.set(Theme.SYSTEM)` is called with persistence enabled
- **THEN** the injected CSS SHALL contain dark token overrides only inside `@media (prefers-color-scheme: dark) { :root { ... } }`
- **AND** the `webcompy-theme` cookie SHALL be deleted at `Path=/`
- **AND** no `data-theme` attribute SHALL be added to the `<html>` element

### Requirement: Statically exported pages SHALL apply persisted theme cookies synchronously before First Paint [REQ-THEME-006]

- **Boundary**: `end-user`

With persistence enabled (the default), generated HTML SHALL resolve `webcompy-theme` synchronously in the pre-paint head slot before stylesheets and Direct Pyodide load, updating the dynamic style for `light`/`dark` (adding active preset/density overrides when non-default) and recording the SSR variant in `data-webcompy-ssr-variant`.

#### Scenario: [EndUser] First paint applies persisted dark theme before the runtime boots

- **WHEN** a statically exported page is opened with `Cookie: webcompy-theme=dark` before the Direct Pyodide runtime boots
- **THEN** `<style data-webcompy-dynamic="0">` SHALL already contain `color-scheme: dark` and the dark token overrides before first paint
- **AND** it SHALL preserve `data-webcompy-ssr-variant="system"` so hydration detects the SSR-baked state

#### Scenario: [EndUser] First paint applies persisted light theme under dark OS preference

- **WHEN** a statically exported page is opened with `Cookie: webcompy-theme=light` under `prefers-color-scheme: dark` before the runtime boots
- **THEN** `<style data-webcompy-dynamic="0">` SHALL declare `:root { color-scheme: light; }` for `("default", "comfortable")` (plus preset/density overrides when non-default) before first paint

#### Scenario: [EndUser] Persistence disabled suppresses pre-paint theme script

- **WHEN** persistence is disabled in the app config and no custom pre-paint style entries exist
- **THEN** HTML generation SHALL NOT emit a pre-paint theme resolver script
- **AND** the dynamic style SHALL NOT carry a `data-webcompy-ssr-variant` attribute

## ADDED Requirements

### Requirement: ThemeManager SHALL support built-in theme presets and density modes [REQ-THEME-009]

- **Boundary**: `api`

`webcompy.ui.theme` SHALL export `ThemePreset`/`Density` `Literal` types. `ThemeManager` SHALL accept optional `preset`/`density` (falling back to app config, else `"default"`/`"comfortable"`), expose `ReadonlySignal` properties and `set_preset()`/`set_density()` (non-persisted; `ValueError` on unknown), keep `("default", "comfortable")` byte-identical to base CSS, emit overrides without `data-theme`, and meet WCAG 2.1 AA.

#### Scenario: [API] Switching preset and density updates emitted theme CSS

- **WHEN** `ThemeManager(app, render_context, initial, preset=None, density=None)` uses `ThemePreset = Literal["default", "slate", "scientific"]` and `Density = Literal["comfortable", "compact"]`, starting at `("default", "comfortable")` and updating via `set_preset("scientific")` / `set_density("compact")` across `LIGHT`, `DARK`, and `SYSTEM`
- **THEN** `preset_signal`/`density_signal` (`ReadonlySignal`) and `preset`/`density` properties SHALL reflect the active values, `("default", "comfortable")` SHALL emit CSS byte-identical to base theme output, `("scientific", "compact")` SHALL emit identical SSR/CSR and pre-paint overrides without `data-theme` or cookie/`localStorage` writes, and WCAG 2.1 AA contrast SHALL hold in light and dark modes

#### Scenario: [API] Invalid preset or density name raises ValueError

- **WHEN** `ThemeManager` receives an unknown preset or density identifier in construction or `set_preset()`/`set_density()` calls
- **THEN** it SHALL raise `ValueError`
