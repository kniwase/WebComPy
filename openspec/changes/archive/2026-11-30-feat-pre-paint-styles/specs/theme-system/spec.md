# Spec Delta

## MODIFIED Requirements

### Requirement: Cookie-persisted theme hydration on statically exported pages SHALL avoid UI hydration mismatches

When a statically exported site (built without a per-request cookie, defaulting in HTML to `Theme.SYSTEM`) is opened or reloaded in a browser with a `webcompy-theme` cookie set, applying the persisted theme and updating theme-selector UI controls SHALL NOT trigger element-level hydration mismatches or emit hydration-mismatch warnings. Post-hydration theme synchronization SHALL complete before head style reconciliation so pre-paint CSS is never temporarily reverted mid-hydration.

#### Scenario: Reloading a static page with a persisted dark cookie

- **WHEN** a user selects `dark` on a statically served WebComPy page and reloads the page
- **THEN** the active `<style data-webcompy-dynamic>` element and theme toggle control SHALL reflect `dark`
- **AND** browser hydration SHALL complete with zero hydration mismatch records for the theme control

#### Scenario: Post-hydration theme update completes before head style reconciliation

- **WHEN** a statically exported page with `webcompy-theme=dark` hydrates in the browser after pre-paint CSS has already updated `<style data-webcompy-dynamic="0">`
- **THEN** the deferred theme signal SHALL update to `Theme.DARK` before `HeadElement` reconciles `<head>` styles
- **AND** `<style data-webcompy-dynamic="0">` SHALL NOT revert to `Theme.SYSTEM` CSS at any point during hydration

## ADDED Requirements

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
