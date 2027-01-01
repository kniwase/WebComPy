# ui-design-system-layout-testing Specification

## Purpose

Verification specification for `ui-design-system-layout`: maps `REQ-UILAYOUT-001` through `REQ-UILAYOUT-008` 1-to-1 to deterministic tier-1 tests covering `layout.css` cascade placement and asset delivery, shell/layout/typography/avatar/button/theme-switch behavior, API validation, and three-namespace headless/themed parity.

## Requirements

### Requirement: layout.css cascade layer placement verification [TEST-UILAYOUT-001]

- **Traces**: `REQ-UILAYOUT-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bundled `@layer layout` order, no standalone `layout.css`, single-file inlining, `prose.<hash>.css` default-on/opt-out
- **Pass-Criteria**: SHALL hold: `index.<hash>.css` places `@layer layout` between `@layer tokens` and `@layer components`; no `/_webcompy-ui/layout.css` emitted; `prose.<hash>.css` toggles via `use_prose_style`.

#### Scenario: Traced requirement 001 holds

- **WHEN** bundled CSS, SSG output, and single-file HTML are inspected under `use_prose_style=True` and `False`
- **THEN** `@layer layout` placement, absence of standalone `/_webcompy-ui/layout.css`, single-file inlining, and separate `prose.<hash>.css` behavior SHALL hold

### Requirement: AppShell and Sidebar collapsible navigation verification [TEST-UILAYOUT-002]

- **Traces**: `REQ-UILAYOUT-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; slot omission, controlled/uncontrolled collapse, `aria-expanded`/`aria-controls`, `drawer_mode: bool = False`, `Escape` close/focus restore
- **Pass-Criteria**: SHALL omit absent slots, flip collapsed state and `aria-expanded` (`aria-controls` matching sidebar ID), and close `drawer_mode=True` on `Escape` restoring toggle focus.

#### Scenario: Traced requirement 002 holds

- **WHEN** `AppShell` omits slots, `Sidebar` toggles with `drawer_mode=False` and `drawer_mode=True`, and `Escape` fires on an open drawer
- **THEN** slot omission, `aria-controls` linkage, `aria-expanded` transitions, drawer dismissal, and focus restoration SHALL satisfy the pass criteria

### Requirement: Container, Stack, Grid, and Divider layout primitives verification [TEST-UILAYOUT-003]

- **Traces**: `REQ-UILAYOUT-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Container` presets, `Stack` direction/gap, `Grid` `columns`/`<= 0` `ValueError`, `Divider` `role="separator"`/`aria-orientation`, invalid preset/orientation `ValueError`
- **Pass-Criteria**: SHALL hold: valid props render structural elements with tokenized classes and `Divider` `role="separator"`/`aria-orientation`; invalid presets, orientations, or `columns <= 0` raise `ValueError`.

#### Scenario: Traced requirement 003 holds

- **WHEN** `Container`, `Stack`, `Grid`, and `Divider` render valid props and invalid `columns`/preset/orientation inputs
- **THEN** rendered DOM attributes, classes, and `ValueError` exceptions SHALL satisfy the pass criteria

### Requirement: Typography primitives verification [TEST-UILAYOUT-004]

- **Traces**: `REQ-UILAYOUT-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Heading` levels `1..6`, invalid/out-of-range/`bool` `ValueError`, `Text` valid/invalid variants, `Code` `<code>`, `Kbd` `<kbd>`
- **Pass-Criteria**: SHALL hold: `Heading({"level": n})` renders `<h{n}>` for integer `1 <= n <= 6` and raises `ValueError` for out-of-range or `bool`; `Text` rejects unknown variants; `Code`/`Kbd` render matching tags.

#### Scenario: Traced requirement 004 holds

- **WHEN** `Heading`, `Text`, `Code`, and `Kbd` render valid, `bool`, out-of-range, and unknown-variant inputs
- **THEN** element tags, classes, and `ValueError` exceptions SHALL satisfy the pass criteria

### Requirement: Avatar image and initials fallback verification [TEST-UILAYOUT-005]

- **Traces**: `REQ-UILAYOUT-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `src` present/omitted, multi-word trimmed (`"AL"`), single-word (`"AD"`), single-char (`"A"`), empty/whitespace (`"?"`), image error fallback
- **Pass-Criteria**: SHALL hold: `Avatar` renders uppercase initials (`"AL"`, `"AD"`, `"A"`, `"?"`) with `aria-label` when `src` is absent or an image error event fires.

#### Scenario: Traced requirement 005 holds

- **WHEN** `Avatar` renders with and without `src` across trimmed multi-word, single-word, single-char, and whitespace names and receives an image error event
- **THEN** image rendering and deterministic initials fallback SHALL satisfy the pass criteria

### Requirement: Button, IconButton, and ButtonGroup verification [TEST-UILAYOUT-006]

- **Traces**: `REQ-UILAYOUT-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; default `type="button"`/`"submit"`/`"reset"`, variants/sizes, `Button` and `IconButton` `disabled`/`loading` click suppression (`aria-busy="true"`), `ButtonGroup` `role="group"`
- **Pass-Criteria**: SHALL hold: default `type` is `"button"`; `loading=True`/`disabled=True` blocks clicks on both `Button` and `IconButton` and sets `aria-busy="true"` when loading; `ButtonGroup` sets `role="group"`.

#### Scenario: Traced requirement 006 holds

- **WHEN** `Button`, `IconButton`, and `ButtonGroup` render and receive clicks across enabled, disabled, and loading states
- **THEN** button `type`, handler suppression, `aria-busy`, and `role="group"` SHALL satisfy the pass criteria

### Requirement: ThemeSwitch interaction verification [TEST-UILAYOUT-007]

- **Traces**: `REQ-UILAYOUT-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `ThemeSwitch` `"toggle"` and `"cycle"` modes via `use_theme()`, zero `data-theme` attributes
- **Pass-Criteria**: SHALL hold: activating `ThemeSwitch` updates `ThemeManager.value` in both `"toggle"` and `"cycle"` modes without adding `data-theme`.

#### Scenario: Traced requirement 007 holds

- **WHEN** `ThemeSwitch` activates in `"toggle"` and `"cycle"` modes under a DI-provided `ThemeManager`
- **THEN** `ThemeManager.value` transitions and absence of `data-theme` SHALL hold exactly

### Requirement: Layout API validation and headless/themed export parity verification [TEST-UILAYOUT-008]

- **Traces**: `REQ-UILAYOUT-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; blank `aria_label`, invalid `variant`/`size`, missing `ThemeManager`, `cls`/`cls_*`, `class_name`/`class_*` `TypeError`, 3-namespace parity (15 components)
- **Pass-Criteria**: SHALL raise `ValueError`/`LookupError`/`TypeError` as specified, append `cls`/`cls_*` after defaults, register `headless-*`/`webcompy-*`, and match 3-namespace parity.

#### Scenario: Traced requirement 008 holds

- **WHEN** invalid construction calls run and all 15 components are tested with `TypedDict` props, `cls`/`cls_*`, `class_name`/`class_*`, and imports from all three namespaces
- **THEN** every exception, class order, custom-element tag, and namespace identity check SHALL hold exactly
