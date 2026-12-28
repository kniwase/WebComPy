# ui-composables Specification

## Purpose
This specification defines `use_theme()`, the composable that component setup functions use to obtain the reactive theme signal and a `ThemeController` bound to the application's theme manager; it is importable from `webcompy.ui.composables` and `webcompy.ui.theme`. Through the controller, components set, toggle, and cycle the active theme: the change updates the reactive `<style data-webcompy-dynamic>` element and, when persistence is enabled, the `webcompy-theme` cookie, and never sets a `data-theme` attribute. The toast queue composable `use_toast()` is a separate component-scoped composable governed together with the toast host components, not part of this theme specification. Lifecycle-safe composables `use_id()`, `use_outside_click()`, `use_focus_trap()`, and `use_media_query()` are also defined in `webcompy.ui.composables`: `use_id()` returns hydration-stable identifiers, `use_outside_click()` and `use_focus_trap()` register listeners only inside component setup with cleanup on async failure, cancellation, and unmount and no listeners during SSR, and `use_media_query()` returns a `ReadonlySignal[bool]` tracking `MediaQueryPort.subscribe()` and returning its `default` during SSR.
## Requirements

### Requirement: The framework SHALL provide a `use_theme()` composable [REQ-UICOMP-001]

- **Boundary**: `api`

`use_theme()` SHALL be importable from `webcompy.ui.composables` and `webcompy.ui.theme` as the same callable. Called in component setup with a `ThemeManager` provided in DI scope, it SHALL return a `(Signal[Theme], ThemeController)` tuple bound to that manager, and SHALL raise `LookupError` when no manager is provided.

#### Scenario: [API] Calling use_theme in a component

- **WHEN** a developer calls `theme, controller = use_theme()` inside component setup with a manager provided in DI scope
- **THEN** `theme` SHALL be the manager's `Signal[Theme]` holding the current theme value
- **AND** `controller` SHALL be a `ThemeController` with `set`, `toggle`, and `cycle` methods

### Requirement: `ThemeController.set(theme)` SHALL set the theme [REQ-UICOMP-002]

- **Boundary**: `api`

`ThemeController.set(theme)` SHALL set the manager signal to `theme`, updating the derived CSS in the `<style data-webcompy-dynamic>` element reactively. It SHALL NOT set a `data-theme` attribute on `<html>`. With persistence enabled (the default), it SHALL write `webcompy-theme` for `light`/`dark` or delete the cookie for `system`; with persistence disabled, it SHALL write no cookie.

#### Scenario: [API] Setting an explicit theme

- **WHEN** `controller.set(Theme.DARK)` is called from a component event handler with persistence enabled
- **THEN** the manager signal value SHALL become `Theme.DARK`
- **AND** the dynamic style content SHALL declare `color-scheme: dark` with the dark token overrides
- **AND** a `webcompy-theme=dark` cookie SHALL be set
- **AND** no `data-theme` attribute SHALL be set on the `<html>` element

### Requirement: `ThemeController.toggle()` SHALL switch between `light` and `dark` [REQ-UICOMP-003]

- **Boundary**: `api`

`ThemeController.toggle()` SHALL switch `Theme.LIGHT` to `Theme.DARK` and `Theme.DARK` to `Theme.LIGHT`. From `Theme.SYSTEM`, it SHALL switch to the opposite of the `prefers-color-scheme` preference.

#### Scenario: [API] Toggling from light to dark

- **WHEN** the current theme is `Theme.LIGHT` and `controller.toggle()` is called
- **THEN** the theme SHALL become `Theme.DARK`

#### Scenario: [API] Toggling from system

- **WHEN** the current theme is `Theme.SYSTEM` and the user's OS preference is light
- **THEN** `controller.toggle()` SHALL set the theme to `Theme.DARK`

### Requirement: `ThemeController.cycle()` SHALL cycle through `light` → `dark` → `system` → `light` [REQ-UICOMP-004]

- **Boundary**: `api`

`ThemeController.cycle()` SHALL advance the theme in the order `LIGHT` → `DARK` → `SYSTEM` → `LIGHT`, wrapping from `SYSTEM` back to `LIGHT`.

#### Scenario: [API] Cycling through the three states

- **WHEN** the current theme is `Theme.LIGHT` and `controller.cycle()` is called three times
- **THEN** the theme sequence SHALL be `LIGHT` → `DARK` → `SYSTEM` → `LIGHT`

### Requirement: webcompy.ui.composables SHALL export lifecycle-safe UI composables [REQ-UICOMP-005]

- **Boundary**: `api`

`webcompy.ui.composables` SHALL export `use_id(prefix="wc") -> str` (hydration-stable from `transfer_id` + ordinal, no global counter), `use_outside_click(ref, handler, *, enabled=True, capture=True)`, `use_focus_trap(ref, *, enabled=True)`, and `use_media_query(query, *, default=False) -> ReadonlySignal[bool]`. Outside setup warns (`UserWarning`, no listeners); async failure/cancel cleans up; SSR skips listeners and seeds `default`.

#### Scenario: [API] Composables enforce setup guards, async cleanup, SSR fallback, and MediaQueryPort backing

- **WHEN** `use_outside_click` (defaulting to capture phase) or `use_focus_trap` runs outside setup, in failing/cancelled async setup, or in SSR, `use_id` runs multiple times in one component, and `use_media_query("(max-width: 640px)", default=True)` runs under `FakeMediaQueryPort` and SSR
- **THEN** outside-setup calls SHALL emit `UserWarning` without listeners, async failure/cancel SHALL tear down listeners, `use_outside_click` SHALL register in capture phase by default (`capture=True`), `use_id` SHALL return deterministic prefixed ids derived from `transfer_id` and call ordinal (zero module-level counter), and `use_media_query` SHALL return `ReadonlySignal[bool]` tracking `MediaQueryPort.subscribe` (returning `default` in SSR)
