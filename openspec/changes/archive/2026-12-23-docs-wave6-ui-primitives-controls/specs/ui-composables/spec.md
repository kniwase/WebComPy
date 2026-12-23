# Spec Delta

## ADDED Requirements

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

## REMOVED Requirements

### Requirement: The framework SHALL provide a `use_theme()` composable
**Reason**: Replaced by refreshed `REQ-UICOMP-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-UICOMP-001` in ADDED Requirements above.

### Requirement: `ThemeController.set(theme)` SHALL set the theme
**Reason**: Replaced by refreshed `REQ-UICOMP-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-UICOMP-002` in ADDED Requirements above.

### Requirement: `ThemeController.toggle()` SHALL switch between `light` and `dark`
**Reason**: Replaced by refreshed `REQ-UICOMP-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-UICOMP-003` in ADDED Requirements above.

### Requirement: `ThemeController.cycle()` SHALL cycle through `light` → `dark` → `system` → `light`
**Reason**: Replaced by refreshed `REQ-UICOMP-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-UICOMP-004` in ADDED Requirements above.
