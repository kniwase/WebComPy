# Spec Delta

## ADDED Requirements

### Requirement: The framework SHALL define a `Theme` enum with `light`, `dark`, and `system` values [REQ-THEME-001]

- **Boundary**: `api`

The framework SHALL provide `Theme` with members `LIGHT` (`"light"`), `DARK` (`"dark"`), and `SYSTEM` (`"system"`), imported from `webcompy.ui.theme`. `SYSTEM` SHALL be the initial theme when no valid value is supplied.

#### Scenario: [API] Importing the enum

- **WHEN** a developer writes `from webcompy.ui.theme import Theme`
- **THEN** `Theme.LIGHT` SHALL equal `"light"`, `Theme.DARK` SHALL equal `"dark"`, and `Theme.SYSTEM` SHALL equal `"system"`
- **AND** the initial theme SHALL be `Theme.SYSTEM` when no valid value is supplied

### Requirement: The framework SHALL provide a `ThemeManager` class [REQ-THEME-002]

- **Boundary**: `api`

`ThemeManager` SHALL own a signal holding a `Theme` and a computed CSS string derived from it, registered via `app.append_style` by `register_style()`. It SHALL NOT set a `data-theme` attribute. `LIGHT` CSS SHALL declare only `color-scheme: light`; `DARK` SHALL declare `color-scheme: dark` with dark tokens; `SYSTEM` SHALL place dark tokens only inside `@media (prefers-color-scheme: dark)`.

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

- **WHEN** `ThemeManager.set(Theme.LIGHT)` is called with persistence enabled (the default)
- **THEN** `manager.value` SHALL be `Theme.LIGHT`
- **AND** the injected style content SHALL declare `:root { color-scheme: light; }`
- **AND** a `webcompy-theme=light` cookie SHALL be set with `Max-Age` of 31536000, `Path=/`, and `SameSite=Lax`

#### Scenario: [API] Selecting the system theme uses a media query

- **WHEN** `ThemeManager.set(Theme.SYSTEM)` is called with persistence enabled
- **THEN** the injected CSS SHALL contain dark token overrides only inside `@media (prefers-color-scheme: dark) { :root { ... } }`
- **AND** the `webcompy-theme` cookie SHALL be deleted at `Path=/`
- **AND** no `data-theme` attribute SHALL be added to the `<html>` element

### Requirement: The framework SHALL resolve the initial theme from a cookie on the server [REQ-THEME-003]

- **Boundary**: `contract`

The server SHALL parse `webcompy-theme` from the request `Cookie` header and SHALL pass the result as the initial theme for server rendering. Valid values SHALL match case-insensitively; an unrecognized value SHALL resolve to `Theme.SYSTEM` without raising. When no initial theme is supplied, the app-config theme default SHALL apply, else `Theme.SYSTEM`.

#### Scenario: [Contract] Server reads cookie for SSR

- **WHEN** a request arrives with `Cookie: webcompy-theme=dark`
- **THEN** the server-rendered HTML SHALL include a `<style data-webcompy-dynamic>` element containing the dark token overrides
- **AND** no client-side JavaScript SHALL be required to apply the theme on first paint

#### Scenario: [Contract] Missing cookie falls back to system

- **WHEN** a request arrives without a `webcompy-theme` cookie and no app-config theme default is set
- **THEN** the server SHALL render with `Theme.SYSTEM`, using the `prefers-color-scheme` media-query CSS

#### Scenario: [Contract] Invalid cookie value falls back to system

- **WHEN** a request arrives with `Cookie: webcompy-theme=invalid-value`
- **THEN** the server SHALL fall back to `Theme.SYSTEM` and SHALL NOT raise an error

#### Scenario: [Contract] Initial theme from app config when cookie absent

- **WHEN** the app config theme default is `"dark"` and the request has no `webcompy-theme` cookie
- **THEN** the server SHALL initialize the `ThemeManager` with `Theme.DARK`

### Requirement: Multiple WebComPy apps on a single document SHALL NOT isolate their theme state [REQ-THEME-004]

- **Boundary**: `contract`

Multiple apps on one document SHALL NOT have isolated theme state: they share one injected head style and one `webcompy-theme` cookie, so the most recently activated app SHALL determine the rendered theme. This limitation SHALL be documented.

#### Scenario: [Contract] Two apps, conflicting themes

- **WHEN** app A activates `Theme.DARK` and app B activates `Theme.LIGHT` on the same page
- **THEN** the rendered `<style data-webcompy-dynamic>` element SHALL reflect the last activation
- **AND** no error SHALL be raised

### Requirement: The reactive CSS injection SHALL be the single source of truth for the rendered theme [REQ-THEME-005]

- **Boundary**: `contract`

The framework SHALL NOT mutate any HTML attribute, including `data-theme`, to signal the active theme. The rendered theme SHALL derive only from the dynamic style registered by `ThemeManager`; component CSS SHALL consume `var(--*)` token values changed by that style, with no per-component theme logic.

#### Scenario: [Contract] CSS targets the injected rule, not an attribute

- **WHEN** a stylesheet contains `.my-card { background: var(--color-bg-card); }` and the active theme is `Theme.DARK`
- **THEN** `.my-card` SHALL render with the dark `--color-bg-card` value from the injected `:root` rule
- **AND** the rendering SHALL NOT depend on any `data-theme` attribute on the `<html>` element
- **AND** foreground/background token pairs in both polarities SHALL each meet WCAG AA contrast of at least 4.5:1

### Requirement: Statically exported pages SHALL apply persisted theme cookies synchronously before First Paint [REQ-THEME-006]

- **Boundary**: `end-user`

With persistence enabled (the default), generated HTML SHALL resolve `webcompy-theme` synchronously in the pre-paint head slot, before stylesheets and the Direct Pyodide runtime load. The resolver SHALL update the dynamic style for `light`/`dark` and SHALL record the SSR-rendered variant in `data-webcompy-ssr-variant`.

#### Scenario: [EndUser] First paint applies persisted dark theme before the runtime boots

- **WHEN** a statically exported page is opened with `Cookie: webcompy-theme=dark` before the Direct Pyodide runtime boots
- **THEN** `<style data-webcompy-dynamic="0">` SHALL already contain `color-scheme: dark` and the dark token overrides before first paint
- **AND** it SHALL preserve `data-webcompy-ssr-variant="system"` so hydration detects the SSR-baked state

#### Scenario: [EndUser] First paint applies persisted light theme under dark OS preference

- **WHEN** a statically exported page is opened with `Cookie: webcompy-theme=light` under `prefers-color-scheme: dark` before the runtime boots
- **THEN** `<style data-webcompy-dynamic="0">` SHALL declare `:root { color-scheme: light; }` before first paint

#### Scenario: [EndUser] Persistence disabled suppresses pre-paint theme script

- **WHEN** persistence is disabled in the app config and no custom pre-paint style entries exist
- **THEN** HTML generation SHALL NOT emit a pre-paint theme resolver script
- **AND** the dynamic style SHALL NOT carry a `data-webcompy-ssr-variant` attribute

### Requirement: The framework SHALL resolve the initial theme from the cookie via BrowserCookiePort [REQ-THEME-007]

- **Boundary**: `contract`

On browser startup under Direct Pyodide, the framework SHALL read `webcompy-theme` through the cookie port and SHALL initialize `ThemeManager` from it, falling back to the app-config theme default, else `Theme.SYSTEM`. `set`, `toggle`, and `cycle` SHALL persist through the cookie port when persistence is enabled; `toggle` from `SYSTEM` SHALL resolve against the media-query port.

#### Scenario: [Contract] Client picks up the persisted theme

- **WHEN** a `WebComPyApp` runs in the browser and the cookie port returns `webcompy-theme=dark`
- **THEN** the `ThemeManager` SHALL be initialized with `Theme.DARK`
- **AND** `manager.value` SHALL be `Theme.DARK` on first read

#### Scenario: [Contract] Client with no cookie starts in system mode

- **WHEN** a `WebComPyApp` runs in the browser, no `webcompy-theme` cookie is present, and no app-config theme default is set
- **THEN** the `ThemeManager` SHALL be initialized with `Theme.SYSTEM`

#### Scenario: [Contract] Toggle from system resolves against the media-query port

- **WHEN** a `WebComPyApp` boots with no `webcompy-theme` cookie and no app-config theme default while `prefers-color-scheme: dark` is active, and `toggle()` is called
- **THEN** the manager SHALL start at `Theme.SYSTEM`, resolve `prefers_dark()` as `True` through the media-query port, switch to `Theme.LIGHT`, and persist `webcompy-theme=light` through the cookie port

### Requirement: Cookie-persisted theme hydration on static pages SHALL avoid UI hydration mismatches [REQ-THEME-008]

- **Boundary**: `contract`

On a statically exported page baked as `SYSTEM`, applying a persisted `webcompy-theme` cookie and updating theme-selector controls SHALL NOT produce hydration mismatches or mismatch warnings. The deferred theme update SHALL complete before head-style reconciliation, so pre-paint CSS is never reverted to the SSR variant during hydration.

#### Scenario: [Contract] Reloading a static page with a persisted dark cookie

- **WHEN** a user selects `dark` on a statically served page and reloads the page
- **THEN** the active `<style data-webcompy-dynamic>` element and the theme toggle control SHALL reflect `dark`
- **AND** hydration SHALL complete with zero hydration mismatch records for the theme control

#### Scenario: [Contract] Post-hydration theme update completes before head style reconciliation

- **WHEN** a statically exported page with `webcompy-theme=dark` hydrates after pre-paint CSS has already updated `<style data-webcompy-dynamic="0">`
- **THEN** the deferred theme signal SHALL update to `Theme.DARK` before head styles are reconciled
- **AND** `<style data-webcompy-dynamic="0">` SHALL NOT revert to `Theme.SYSTEM` CSS at any point during hydration

## REMOVED Requirements

### Requirement: The framework SHALL define a `Theme` enum with `light`, `dark`, and `system` values
**Reason**: Replaced by refreshed `REQ-THEME-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-THEME-001` in ADDED Requirements above.

### Requirement: The framework SHALL provide a `ThemeManager` class
**Reason**: Replaced by refreshed `REQ-THEME-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-THEME-002` in ADDED Requirements above.

### Requirement: The framework SHALL resolve the initial theme from a cookie on the server
**Reason**: Replaced by refreshed `REQ-THEME-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-THEME-003` in ADDED Requirements above.

### Requirement: Multiple WebComPy apps on a single document SHALL NOT isolate their theme state
**Reason**: Replaced by refreshed `REQ-THEME-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-THEME-004` in ADDED Requirements above.

### Requirement: The reactive CSS injection SHALL be the single source of truth for the rendered theme
**Reason**: Replaced by refreshed `REQ-THEME-005` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-THEME-005` in ADDED Requirements above.

### Requirement: Statically exported pages SHALL apply persisted theme cookies synchronously before First Paint
**Reason**: Replaced by refreshed `REQ-THEME-006` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-THEME-006` in ADDED Requirements above.

### Requirement: The framework SHALL resolve the initial theme from the cookie via BrowserCookiePort
**Reason**: Replaced by refreshed `REQ-THEME-007` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-THEME-007` in ADDED Requirements above.

### Requirement: Cookie-persisted theme hydration on static pages SHALL avoid UI hydration mismatches
**Reason**: Replaced by refreshed `REQ-THEME-008` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-THEME-008` in ADDED Requirements above.
