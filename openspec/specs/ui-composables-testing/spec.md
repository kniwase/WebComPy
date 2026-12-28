# ui-composables-testing Specification

## Purpose

Verification specification for `ui-composables`: each requirement traces exactly one `REQ-UICOMP-*` requirement to deterministic tier-1 pass criteria, exercisable in-process with a fake app, a DI scope providing a theme manager, and recording fake cookie and media-query ports, without a real browser or network access.

## Requirements

### Requirement: use_theme composable verification [TEST-UICOMP-001]

- **Traces**: `REQ-UICOMP-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; same callable from both imports, manager signal/controller returned, missing manager
- **Pass-Criteria**: The traced behavior SHALL hold exactly: both imports are the same callable; the returned signal is the manager's signal at its exact value; the controller exposes `set`/`toggle`/`cycle`; no manager raises `LookupError`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `use_theme()` is imported from both namespaces and called with and without a manager provided in a DI scope
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: ThemeController.set verification [TEST-UICOMP-002]

- **Traces**: `REQ-UICOMP-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; `set` for `light`/`dark`/`system`, dynamic CSS, cookie set/delete/disabled, no `data-theme`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: signal and dynamic style content equal the set theme's exact CSS; no `data-theme` attribute is set; persistence on writes `webcompy-theme` for `light`/`dark` and deletes it for `system` at `Path=/`, persistence off writes no cookie.

#### Scenario: Traced requirement 002 holds

- **WHEN** `controller.set()` is called for each theme through recording fake cookie ports, with persistence enabled and disabled
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: ThemeController.toggle verification [TEST-UICOMP-003]

- **Traces**: `REQ-UICOMP-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; `LIGHT` to `DARK`, `DARK` to `LIGHT`, `SYSTEM` with light OS preference, `SYSTEM` with dark OS preference
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `toggle()` from `LIGHT` yields `DARK`, from `DARK` yields `LIGHT`, from `SYSTEM` with a light preference yields `DARK`, and from `SYSTEM` with a dark preference yields `LIGHT`.

#### Scenario: Traced requirement 003 holds

- **WHEN** `controller.toggle()` is called from each starting theme against fake media-query ports reporting light and dark preferences
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: ThemeController.cycle verification [TEST-UICOMP-004]

- **Traces**: `REQ-UICOMP-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; cycle from `LIGHT`, from `DARK`, and from `SYSTEM` with wrap-around
- **Pass-Criteria**: The traced behavior SHALL hold exactly: cycling from `LIGHT` visits `DARK`, `SYSTEM`, `LIGHT` in order; cycling from `DARK` visits `SYSTEM`, `LIGHT`, `DARK`; cycling from `SYSTEM` visits `LIGHT`, `DARK`, `SYSTEM`.

#### Scenario: Traced requirement 004 holds

- **WHEN** `controller.cycle()` is called three times from each starting theme
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Lifecycle-safe UI composables verification [TEST-UICOMP-005]

- **Traces**: `REQ-UICOMP-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; 4 signatures, `use_id` `transfer_id`+ordinal, outside-setup `UserWarning`, async cleanup, SSR `default`, `set_query`
- **Pass-Criteria**: SHALL export all 4 composables, derive `use_id` deterministically (no global counter), warn without listeners outside setup, clean up on async fail/cancel/unmount, seed SSR `default`, and track `set_query`.

#### Scenario: Traced requirement 005 holds

- **WHEN** all 4 composables are tested inside setup (incl. repeated `use_id` across two isolated renders), outside setup, during failing/cancelled async setup, in SSR, and under `FakeMediaQueryPort.set_query`
- **THEN** every stated pass criterion SHALL hold with exact equality
