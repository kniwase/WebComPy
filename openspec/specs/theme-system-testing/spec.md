# theme-system-testing Specification

## Purpose

Verification specification for `theme-system`: each requirement traces exactly one `REQ-THEME-*` requirement to deterministic tier-1 pass criteria, exercisable in-process with fake apps, fake cookie and media-query ports, generated-HTML assertions, and a fake DOM port, without a real browser or network access.

## Requirements

### Requirement: Theme enum verification [TEST-THEME-001]

- **Traces**: `REQ-THEME-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; `LIGHT`, `DARK`, `SYSTEM` members, string values, absent or invalid initial fallback
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `Theme.LIGHT` equals `"light"`, `Theme.DARK` equals `"dark"`, and `Theme.SYSTEM` equals `"system"`; a manager or render context given no valid initial value starts at `Theme.SYSTEM`.

#### Scenario: Traced requirement 001 holds

- **WHEN** the enum members are read and managers are created with absent and invalid initial values using a fake app
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: ThemeManager state and CSS verification [TEST-THEME-002]

- **Traces**: `REQ-THEME-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; initial value, registration, per-theme CSS, cookie writes, toggle/cycle
- **Pass-Criteria**: The traced behavior SHALL hold exactly: registration adds exactly one computed style; per-theme CSS matches its color-scheme and dark-token rules; persistence writes/deletes the theme cookie or records nothing when disabled; `toggle`/`cycle` transitions match the stated orders.

#### Scenario: Traced requirement 002 holds

- **WHEN** managers on a fake app are registered, set, toggled, and cycled through each theme
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Server cookie resolution verification [TEST-THEME-003]

- **Traces**: `REQ-THEME-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract; valid, case-insensitive, absent, and invalid cookie values; config default
- **Pass-Criteria**: The traced behavior SHALL hold exactly: valid values resolve case-insensitively; absent or invalid cookies resolve to `SYSTEM` unless a config default applies; server HTML carries the resolved theme CSS; no case raises.

#### Scenario: Traced requirement 003 holds

- **WHEN** each header shape is parsed and server contexts render with and without a config theme default
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Multi-app shared theme state verification [TEST-THEME-004]

- **Traces**: `REQ-THEME-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract; two apps on one shared head style, conflicting activations in both orders
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with both managers registered on one shared fake head style list, activating `DARK` then `LIGHT` leaves the shared style content equal to the `LIGHT` CSS, and activating `LIGHT` then `DARK` leaves it equal to the `DARK` CSS; neither order raises an error.

#### Scenario: Traced requirement 004 holds

- **WHEN** two managers on a shared fake head style list are activated in opposite orders
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Reactive style token source verification [TEST-THEME-005]

- **Traces**: `REQ-THEME-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract; no `data-theme` attribute; token values; AA contrast pairs
- **Pass-Criteria**: The traced behavior SHALL hold exactly: no `data-theme` attribute is set; dark CSS carries dark token overrides while light CSS carries none; every listed token pair in both sets meets 4.5:1 contrast.

#### Scenario: Traced requirement 005 holds

- **WHEN** each theme is registered and set on a fake app and each listed token pair is evaluated in both token sets
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Static pre-paint cookie resolution verification [TEST-THEME-006]

- **Traces**: `REQ-THEME-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: end-user; persisted dark cookie, persisted light cookie under dark OS preference, persistence disabled
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default pages carry the system SSR variant and theme resolver; dark-initialized pages carry dark CSS and variant; persistence-disabled pages carry neither variant nor resolver.

#### Scenario: Traced requirement 006 holds

- **WHEN** head HTML is generated for default, dark, and persistence-disabled apps and resolved against light/dark cookies
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Browser cookie-port initialization verification [TEST-THEME-007]

- **Traces**: `REQ-THEME-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract; present/absent/invalid cookie; config fallback; toggle/cycle persistence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: present cookies initialize directly; absent/invalid fall back to config default or `SYSTEM`; `toggle` from `SYSTEM` and `cycle` record the stated cookie writes.

#### Scenario: Traced requirement 007 holds

- **WHEN** contexts are created against recording fake ports for each cookie shape, then toggle/cycle run
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Static hydration theme parity verification [TEST-THEME-008]

- **Traces**: `REQ-THEME-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract; system-baked page, persisted dark cookie, deferred update, write count
- **Pass-Criteria**: The traced behavior SHALL hold exactly: creation leaves system theme, pre-painted CSS, and write count unchanged; after flush the manager is dark with identical CSS, unchanged writes, and zero theme mismatches.

#### Scenario: Traced requirement 008 holds

- **WHEN** a hydration context is created over the fake DOM style element with a `webcompy-theme=dark` cookie, then post-hydration callbacks flush and the head renders
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: ThemeManager preset and density mode verification [TEST-THEME-009]

- **Traces**: `REQ-THEME-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `(preset, density)` pairs, base-pair parity, `LIGHT`/`DARK`/`SYSTEM` + pre-paint SSR/CSR parity, zero storage/attrs, WCAG 2.1 AA, `ValueError`
- **Pass-Criteria**: SHALL match base `TEST-TOKENS-001`/`003` for `("default", "comfortable")`, match SSR/CSR/pre-paint without `data-theme`/cookies, pass text `>= 4.5:1` and focus `>= 3:1`, and raise `ValueError` for unknown names.

#### Scenario: Traced requirement 009 holds

- **WHEN** `ThemeManager` runs across all `(preset, density)` and `Theme` combinations (plus pre-paint variants), contrast is computed for text (`--color-fg`/`--color-bg`, `--color-fg`/`--color-bg-card`, `--color-fg-muted`/`--color-bg`, `--color-link`/`--color-bg`, `--color-on-accent`/`--color-accent`, `--tok-comment`/`--color-bg-code`, `--color-{info,success,warning,danger}-fg`/`-subtle`) and focus (`--color-focus-ring` vs `--color-bg`, `--color-bg-card`), and unknown values are passed
- **THEN** parity, base-pair equality, zero storage writes/attributes, WCAG ratios (`>= 4.5:1` text, `>= 3:1` focus), and `ValueError` SHALL hold exactly
