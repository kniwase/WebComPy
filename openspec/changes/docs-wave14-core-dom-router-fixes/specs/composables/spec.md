# Delta for composables

## REMOVED Requirements

### Requirement: use_router shall provide typed router access via DI [REQ-COMPOSABLE-012]
**Reason**: Duplicate of `REQ-ROUTER-023` (`router/spec.md`), which owns `use_router()` and `RouterKey`.
**Migration**: Canonical requirement is `REQ-ROUTER-023` in `openspec/specs/router/spec.md`.

## MODIFIED Requirements

### Requirement: use_theme shall return a Signal and ThemeController pair for theme manipulation [REQ-COMPOSABLE-014]

- **Boundary**: `api`

`use_theme` SHALL return a `(Signal[Theme], ThemeController)` pair bound to the active theme manager. The signal SHALL reflect the current theme reactively, and the controller SHALL expose `set(theme)`, `toggle()`, and `cycle()`.

#### Scenario: [API] Reading the current theme from a component

- **WHEN** a developer writes `theme, controller = use_theme()` inside a component setup function
- **THEN** `theme.value` SHALL return the current `Theme`, SHALL update when the manager's theme changes, and `controller.set(Theme.DARK)` SHALL update both the signal and the dynamic `:root` `color-scheme` style rule without setting `data-theme` on `<html>`

#### Scenario: [API] Calling use_theme without a theme manager

- **WHEN** `use_theme()` is called with no theme manager in the active DI scope
- **THEN** a `LookupError` SHALL be raised indicating a theme manager must be provided in the active DI scope

### Requirement: use_counter SHALL NOT participate in hydration transfer [REQ-COMPOSABLE-022]

- **Boundary**: `api`

`use_counter(initial)` SHALL return a `(Signal[int], increment, decrement)` triple whose signal is not registered for SSR transfer, emits no `UserWarning`, and resets to `initial` on every setup including hydration. In `v0.0.20`, `use_counter` is defined in the signal composable module and is not re-exported from `webcompy` or `webcompy.signal` top level.

#### Scenario: [API] use_counter ignores hydration transfer

- **WHEN** `use_counter(initial)` is invoked during component setup
- **THEN** the counter signal SHALL NOT be registered for SSR transfer, SHALL reset to `initial` on every setup including hydration, and no `UserWarning` SHALL be emitted
