# theme-system Specification

## Purpose
The framework's theme system enables a single WebComPy application to render a light, dark, or OS-preference-aware color scheme without per-component wiring. Themes are applied by injecting a single reactive `<style data-webcompy-dynamic>` element whose content reflects the active `Theme` value, instead of mutating an HTML attribute and relying on per-rule CSS selectors. This keeps the cascade order predictable (dynamic styles win unlayered), the SSR path trivial (one CSS string), and the client path reactive (one signal).
## Requirements
### Requirement: The framework SHALL define a `Theme` enum with `light`, `dark`, and `system` values

The framework SHALL provide a `webcompy.ui.theme.Theme` enum with three values: `Theme.LIGHT`, `Theme.DARK`, and `Theme.SYSTEM`. `Theme.SYSTEM` is the default and means the resolved theme is determined by the user's `prefers-color-scheme` media query.

#### Scenario: Importing the enum

- **WHEN** a developer writes `from webcompy.ui.theme import Theme`
- **THEN** `Theme.LIGHT`, `Theme.DARK`, and `Theme.SYSTEM` SHALL be accessible
- **AND** `Theme.SYSTEM` SHALL be the default value when no other value is provided

### Requirement: The framework SHALL provide a `ThemeManager` class

The framework SHALL provide a `webcompy.ui.theme.ThemeManager` class that owns a `Signal[Theme]` and a `Computed[str]` that derives a CSS string from the signal value. The manager registers the computed with the application via `app.append_style(self._css)` so the resolved CSS is injected as a reactive `<style data-webcompy-dynamic>` element. The manager persists the user's choice in a `webcompy-theme` cookie on the client. The manager SHALL NOT set any `data-theme` HTML attribute; the rendered theme is derived from the injected CSS, not from DOM attributes. For `Theme.LIGHT`, the injected CSS SHALL declare `:root { color-scheme: light; }` (and explicit light overrides where needed) rather than an empty string so an OS dark preference does not override browser form-control color schemes; for `Theme.DARK`, it SHALL declare `color-scheme: dark` alongside dark token overrides; and for `Theme.SYSTEM`, it SHALL preserve `@media (prefers-color-scheme: dark)` token overrides under the base `color-scheme: light dark`.

#### Scenario: Creating a ThemeManager stores the initial value

- **WHEN** a `ThemeManager` is created with `initial=Theme.DARK` and a `WebComPyApp` instance
- **THEN** the internal `Signal[Theme]` SHALL have `value == Theme.DARK`
- **AND** the computed CSS SHALL reflect the dark theme (explicit `color-scheme: dark` plus token overrides for dark mode)
- **AND** no `data-theme` attribute SHALL be added to the `<html>` element

#### Scenario: Registering the manager installs a reactive style

- **WHEN** `manager.register_style()` is called
- **THEN** `app.append_style(manager._css)` SHALL be invoked
- **AND** a `<style data-webcompy-dynamic="...">` element SHALL appear in the rendered head
- **AND** subsequent updates to the `Signal[Theme]` SHALL update the element's `textContent` reactively

#### Scenario: Updating the theme updates the injected CSS

- **WHEN** `ThemeManager.set(Theme.LIGHT)` is called on the client
- **THEN** the `Signal[Theme]` value SHALL become `Theme.LIGHT`
- **AND** the injected `<style data-webcompy-dynamic>` element's content SHALL declare `:root { color-scheme: light; }` so light surface polarity and native controls apply even under an OS dark preference
- **AND** a `webcompy-theme=light` cookie SHALL be set with `Max-Age` of one year, `Path=/`, and `SameSite=Lax`

#### Scenario: Selecting the system theme uses a media query

- **WHEN** `ThemeManager.set(Theme.SYSTEM)` is called
- **THEN** the injected CSS SHALL wrap the dark-token override in `@media (prefers-color-scheme: dark) { :root { ... } }` while inheriting `:root { color-scheme: light dark; }`
- **AND** the `webcompy-theme` cookie SHALL be cleared (Max-Age=0)
- **AND** no `data-theme` attribute SHALL be added to the `<html>` element

### Requirement: The framework SHALL resolve the initial theme from a cookie on the server

The framework's CLI server (`packages/webcompy-cli/src/webcompy_cli/_server.py`) SHALL read the `webcompy-theme` cookie from the incoming request, parse its value as `Theme`, and pass it as `initial_theme` to `app.create_render_context()`. The `RenderContext` SHALL create the `ThemeManager` with that initial value so the server-rendered HTML includes the correct `<style data-webcompy-dynamic>` element on first paint.

#### Scenario: Server reads cookie for SSR

- **WHEN** a request arrives with `Cookie: webcompy-theme=dark`
- **THEN** the server-rendered HTML SHALL include a `<style data-webcompy-dynamic="...">` element containing the dark-theme token overrides
- **AND** no client-side JavaScript SHALL be required to apply the theme on first paint

#### Scenario: Missing cookie falls back to system

- **WHEN** a request arrives without a `webcompy-theme` cookie
- **THEN** the server SHALL render with `Theme.SYSTEM` (the injected CSS SHALL use the `prefers-color-scheme` media-query wrapper)

#### Scenario: Invalid cookie value falls back to system

- **WHEN** a request arrives with `Cookie: webcompy-theme=invalid-value`
- **THEN** the server SHALL fall back to `Theme.SYSTEM` and not raise an error

#### Scenario: Initial theme can be overridden by app config

- **WHEN** `WebComPyAppConfig(theme={"default": "dark"})` is set and the request has no `webcompy-theme` cookie
- **THEN** the server SHALL initialize the `ThemeManager` with `Theme.DARK`

### Requirement: The framework SHALL resolve the initial theme from the cookie on the client

When a `WebComPyApp` starts in any live browser runtime mode (`pyscript` via `BrowserCookiePort` or `micropython-worker` via `RemoteCookiePort` seeded synchronously from `boot_app["cookie"]`), the framework SHALL read the `webcompy-theme` cookie (via `read_theme_cookie_value()` resolving `COOKIE_PORT_KEY`) and initialize the `ThemeManager` with the corresponding `Theme` value. If the cookie is absent, the initial value SHALL be `Theme.SYSTEM` (or the value from `WebComPyAppConfig.theme["default"]` if configured). Subsequent `ThemeController.set()`, `toggle()` (consulting `MEDIA_QUERY_PORT_KEY.prefers_dark()` when currently `Theme.SYSTEM`), and `cycle()` updates SHALL persist the updated `webcompy-theme` cookie synchronously in the active `CookiePort` and write back to `document.cookie`.

#### Scenario: Client picks up the persisted theme
- **WHEN** a `WebComPyApp.run()` is called in the browser and `document.cookie` contains `webcompy-theme=dark`
- **THEN** the `ThemeManager` SHALL be initialized with `Theme.DARK`
- **AND** the `Signal[Theme]` SHALL have `value == Theme.DARK` on first read

#### Scenario: Client with no cookie starts in system mode
- **WHEN** a `WebComPyApp.run()` is called in the browser and no `webcompy-theme` cookie is present
- **THEN** the `ThemeManager` SHALL be initialized with `Theme.SYSTEM`

#### Scenario: Client picks up the persisted theme in both runtime modes
- **WHEN** a `WebComPyApp` boots in `pyscript` or `micropython-worker` mode while `document.cookie` contains `webcompy-theme=dark`
- **THEN** the `ThemeManager` SHALL be initialized with `Theme.DARK` synchronously
- **AND** the `Signal[Theme]` SHALL have `value == Theme.DARK` on first read

#### Scenario: Client with no cookie starts in system mode and toggles against prefers_dark
- **WHEN** a `WebComPyApp` boots with no `webcompy-theme` cookie while `prefers-color-scheme: dark` is active and `controller.toggle()` is called
- **THEN** `ThemeManager` SHALL start in `Theme.SYSTEM`, detect `prefers_dark() == True` via `MEDIA_QUERY_PORT_KEY`, switch to `Theme.LIGHT`, and persist `webcompy-theme=light` to `document.cookie`

### Requirement: Multiple WebComPy apps on a single document SHALL NOT isolate their theme state

The framework SHALL NOT guarantee that multiple `WebComPyApp` instances on the same page have independent theme state. Because the reactive style is appended to a single shared `<head>` and the cookie is shared by the browser, the most recently rendered or activated app SHALL win. This limitation SHALL be documented.

#### Scenario: Two apps, conflicting themes

- **WHEN** app A activates `Theme.DARK` and app B activates `Theme.LIGHT` on the same page
- **THEN** the rendered `<style data-webcompy-dynamic>` element SHALL reflect whichever activation happened last
- **AND** no error SHALL be raised

### Requirement: The reactive CSS injection SHALL be the single source of truth for the rendered theme

The framework SHALL NOT mutate any HTML attribute (e.g. `data-theme`) to communicate the active theme. The rendered theme SHALL be derived from the `<style data-webcompy-dynamic>` element that `ThemeManager.register_style()` installs. Component CSS SHALL use `var(--*)` tokens whose values change inside the injected rule body to react to the active theme; no per-component logic SHALL be required.

#### Scenario: CSS targets the injected rule, not an attribute

- **WHEN** a stylesheet contains `.my-card { background: var(--color-bg-card); }` and the active theme's injected CSS overrides `--color-bg-card` under `:root { ... }`
- **THEN** `.my-card` SHALL render with the dark `--color-bg-card` value whenever the `ThemeManager` signal value is `Theme.DARK`
- **AND** the rendering SHALL NOT depend on any `data-theme` attribute on the `<html>` element

### Requirement: Cookie-persisted theme hydration on statically exported pages SHALL avoid UI hydration mismatches

When a statically exported site (built without a per-request cookie, defaulting in HTML to `Theme.SYSTEM`) is opened or reloaded in a browser with a `webcompy-theme` cookie set under either `pyscript` or `micropython-worker` mode, applying the persisted theme and updating theme-selector UI controls SHALL NOT trigger element-level hydration mismatches or emit hydration-mismatch warnings. Post-hydration theme synchronization SHALL complete before head style reconciliation so pre-paint CSS on `<style data-webcompy-dynamic="0">` is never temporarily reverted mid-hydration.

#### Scenario: Reloading a static page with a persisted dark cookie
- **WHEN** a user selects `dark` on a statically served WebComPy page and reloads the page
- **THEN** the active `<style data-webcompy-dynamic>` element and theme toggle control SHALL reflect `dark`
- **AND** browser hydration SHALL complete with zero hydration mismatch records for the theme control

#### Scenario: Post-hydration theme update completes before head style reconciliation
- **WHEN** a statically exported page with `webcompy-theme=dark` hydrates in the browser after pre-paint CSS has already updated `<style data-webcompy-dynamic="0">`
- **THEN** the deferred theme signal SHALL update to `Theme.DARK` before `HeadElement` reconciles `<head>` styles
- **AND** `<style data-webcompy-dynamic="0">` SHALL NOT revert to `Theme.SYSTEM` CSS at any point during hydration

#### Scenario: Reloading a static page with a persisted dark cookie in hybrid worker mode
- **WHEN** a user selects `dark` on a statically served WebComPy page running in `micropython-worker` mode and reloads the page
- **THEN** the active `<style data-webcompy-dynamic="0">` element and theme toggle control SHALL reflect `dark` without reverting to `Theme.SYSTEM` CSS mid-hydration
- **AND** worker hydration SHALL complete with zero hydration mismatch records

### Requirement: Statically exported pages SHALL apply persisted theme cookies synchronously before First Paint

When theme persistence is enabled (`WebComPyAppConfig.theme["persist"]` is `True`, the default), generated HTML SHALL resolve `webcompy-theme` (`light` or `dark`) synchronously in the pre-paint `<head>` slot before stylesheets and PyScript load, updating `<style data-webcompy-dynamic>` while recording the SSR-rendered variant via `data-webcompy-ssr-variant`.

#### Scenario: First Paint applies persisted dark theme before PyScript loads

- **WHEN** a statically exported page is opened with `Cookie: webcompy-theme=dark` while PyScript has not yet booted
- **THEN** `<style data-webcompy-dynamic="0">` SHALL already contain `color-scheme: dark` and the dark token overrides before First Paint
- **AND** `<style data-webcompy-dynamic="0">` SHALL preserve `data-webcompy-ssr-variant="system"` so hydration detects the SSR-baked state

#### Scenario: First Paint applies persisted light theme under dark OS preference

- **WHEN** a statically exported page is opened with `Cookie: webcompy-theme=light` under `prefers-color-scheme: dark` before PyScript boots
- **THEN** `<style data-webcompy-dynamic="0">` SHALL declare `:root { color-scheme: light; }` before First Paint

#### Scenario: Persistence disabled suppresses pre-paint theme script

- **WHEN** an app is configured with `WebComPyAppConfig(theme={"persist": False})` and no custom `PrePaintStyle` entries exist
- **THEN** HTML generation SHALL NOT emit a pre-paint theme resolver script

