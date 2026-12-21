# Delta Specification: theme-system

## REMOVED Requirements

### Requirement: The framework SHALL resolve the initial theme from the cookie on the client
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: Cookie-persisted theme hydration on statically exported pages SHALL avoid UI hydration mismatches
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

## ADDED Requirements

### Requirement: The framework SHALL resolve the initial theme from the cookie via BrowserCookiePort

When a `WebComPyApp` starts in the browser (`pyscript` via `BrowserCookiePort`), the framework SHALL read the `webcompy-theme` cookie (via `read_theme_cookie_value()` resolving `COOKIE_PORT_KEY`) and initialize the `ThemeManager` with the corresponding `Theme` value. If the cookie is absent, the initial value SHALL be `Theme.SYSTEM` (or the value from `WebComPyAppConfig.theme["default"]` if configured). Subsequent `ThemeController.set()`, `toggle()` (consulting `MEDIA_QUERY_PORT_KEY.prefers_dark()` when currently `Theme.SYSTEM`), and `cycle()` updates SHALL persist the updated `webcompy-theme` cookie synchronously in the active `CookiePort` and write back to `document.cookie`.

#### Scenario: Client picks up the persisted theme
- **WHEN** a `WebComPyApp.run()` is called in the browser and `document.cookie` contains `webcompy-theme=dark`
- **THEN** the `ThemeManager` SHALL be initialized with `Theme.DARK`
- **AND** the `Signal[Theme]` SHALL have `value == Theme.DARK` on first read

#### Scenario: Client with no cookie starts in system mode
- **WHEN** a `WebComPyApp.run()` is called in the browser and no `webcompy-theme` cookie is present
- **THEN** the `ThemeManager` SHALL be initialized with `Theme.SYSTEM`

#### Scenario: Client with no cookie starts in system mode and toggles against prefers_dark
- **WHEN** a `WebComPyApp` boots with no `webcompy-theme` cookie while `prefers-color-scheme: dark` is active and `controller.toggle()` is called
- **THEN** `ThemeManager` SHALL start in `Theme.SYSTEM`, detect `prefers_dark() == True` via `MEDIA_QUERY_PORT_KEY`, switch to `Theme.LIGHT`, and persist `webcompy-theme=light` to `document.cookie`

### Requirement: Cookie-persisted theme hydration on static pages SHALL avoid UI hydration mismatches

When a statically exported site (built without a per-request cookie, defaulting in HTML to `Theme.SYSTEM`) is opened or reloaded in a browser with a `webcompy-theme` cookie set, applying the persisted theme and updating theme-selector UI controls SHALL NOT trigger element-level hydration mismatches or emit hydration-mismatch warnings. Post-hydration theme synchronization SHALL complete before head style reconciliation so pre-paint CSS on `<style data-webcompy-dynamic="0">` is never temporarily reverted mid-hydration.

#### Scenario: Reloading a static page with a persisted dark cookie
- **WHEN** a user selects `dark` on a statically served WebComPy page and reloads the page
- **THEN** the active `<style data-webcompy-dynamic>` element and theme toggle control SHALL reflect `dark`
- **AND** browser hydration SHALL complete with zero hydration mismatch records for the theme control

#### Scenario: Post-hydration theme update completes before head style reconciliation
- **WHEN** a statically exported page with `webcompy-theme=dark` hydrates in the browser after pre-paint CSS has already updated `<style data-webcompy-dynamic="0">`
- **THEN** the deferred theme signal SHALL update to `Theme.DARK` before `HeadElement` reconciles `<head>` styles
- **AND** `<style data-webcompy-dynamic="0">` SHALL NOT revert to `Theme.SYSTEM` CSS at any point during hydration
