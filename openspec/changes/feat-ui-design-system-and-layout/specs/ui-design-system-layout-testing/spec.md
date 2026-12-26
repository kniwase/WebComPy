# ui-design-system-layout-testing Specification

## Purpose

Verification specification for `ui-design-system-layout`: maps `REQ-UILAYOUT-001` through `REQ-UILAYOUT-007` 1-to-1 to deterministic tier-1 tests covering `layout.css` cascade placement and asset delivery, shell/layout/typography/avatar/button/theme-switch behavior, and three-namespace headless/themed parity.

## ADDED Requirements

### Requirement: layout.css cascade layer placement verification [TEST-UILAYOUT-001]

- **Traces**: `REQ-UILAYOUT-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `@layer layout` order, `/_webcompy-ui/layout.css` serving, SSG copy, single-file inlining, `prose.css` opt-in exclusion
- **Pass-Criteria**: SHALL hold: `index.css` declares six layers with `@layer layout` between `tokens` and `components`, `layout.css` is served/copied/inlined, and `prose.css` is not auto-imported.

#### Scenario: Traced requirement 001 holds

- **WHEN** the bundled stylesheet, dev/SSG asset outputs, and single-file HTML output are inspected
- **THEN** `@layer layout` placement, `/_webcompy-ui/layout.css` delivery, single-file inlining, and `prose.css` opt-in exclusion SHALL hold

### Requirement: AppShell and Sidebar collapsible navigation verification [TEST-UILAYOUT-002]

- **Traces**: `REQ-UILAYOUT-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; header/sidebar/main slots, controlled/uncontrolled collapse, `aria-expanded` and `aria-controls`, narrow-viewport drawer
- **Pass-Criteria**: SHALL hold: `AppShell` renders header, sidebar, and main regions; toggling `Sidebar` flips collapsed state and `aria-expanded` with `aria-controls` matching the sidebar ID.

#### Scenario: Traced requirement 002 holds

- **WHEN** `AppShell` and `Sidebar` are mounted in desktop and narrow-viewport drawer modes and the toggle control is activated
- **THEN** slot rendering, `aria-controls` ID linkage, and `aria-expanded` state transitions SHALL satisfy the pass criteria

### Requirement: Container, Stack, Grid, and Divider layout primitives verification [TEST-UILAYOUT-003]

- **Traces**: `REQ-UILAYOUT-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Container` max-width, `Stack` direction/gap, `Grid` columns/gap, `Divider` `role="separator"` and `aria-orientation`
- **Pass-Criteria**: SHALL hold: each layout primitive renders expected element tags, tokenized classes, and `Divider` emits `role="separator"` with matching `aria-orientation`.

#### Scenario: Traced requirement 003 holds

- **WHEN** `Container`, `Stack`, `Grid`, and `Divider` render across horizontal and vertical orientations
- **THEN** rendered DOM attributes and classes SHALL satisfy the pass criteria

### Requirement: Typography primitives verification [TEST-UILAYOUT-004]

- **Traces**: `REQ-UILAYOUT-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Heading` levels 1–6 tag mapping, invalid level `ValueError`, `Text` variants, `Code` `<code>`, `Kbd` `<kbd>`
- **Pass-Criteria**: SHALL hold: `Heading(level=n)` renders `<h{n}>` for `1 <= n <= 6` and raises `ValueError` otherwise; `Code` renders `<code>`; `Kbd` renders `<kbd>`.

#### Scenario: Traced requirement 004 holds

- **WHEN** `Heading`, `Text`, `Code`, and `Kbd` are rendered across valid and invalid inputs
- **THEN** element tags, classes, and validation errors SHALL satisfy the pass criteria

### Requirement: Avatar image and initials fallback verification [TEST-UILAYOUT-005]

- **Traces**: `REQ-UILAYOUT-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `src` present/omitted, multi-word (`"AL"`), single-word (`"AD"`), empty (`"?"`) initials, image error fallback
- **Pass-Criteria**: SHALL hold: `Avatar` renders deterministic uppercase initials (`"AL"`, `"AD"`, `"?"`) with `aria-label` when `src` is absent or an image error event fires.

#### Scenario: Traced requirement 005 holds

- **WHEN** `Avatar` renders with and without `src` across multi-word, single-word, and empty names and receives an image error event
- **THEN** image rendering and deterministic initials fallback SHALL satisfy the pass criteria

### Requirement: Button, IconButton, and ButtonGroup verification [TEST-UILAYOUT-006]

- **Traces**: `REQ-UILAYOUT-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; variants/sizes, `disabled`/`loading` click suppression (`aria-busy="true"`), `IconButton` blank `aria_label` `ValueError`, `ButtonGroup` `role="group"`
- **Pass-Criteria**: SHALL hold: `loading=True`/`disabled=True` blocks clicks and sets `aria-busy="true"` when loading; blank `aria_label` raises `ValueError`; `ButtonGroup` sets `role="group"`.

#### Scenario: Traced requirement 006 holds

- **WHEN** `Button`, `IconButton`, and `ButtonGroup` are rendered and clicked across enabled, disabled, loading, and blank-label inputs
- **THEN** handler invocation, ARIA attributes, and validation errors SHALL satisfy the pass criteria

### Requirement: ThemeSwitch and headless/themed export parity verification [TEST-UILAYOUT-007]

- **Traces**: `REQ-UILAYOUT-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `ThemeSwitch` via `use_theme()`, `cls`/`cls_*` ordering, `class_name`/`class_*` `TypeError`, 3-namespace identity/separation for all 15 components
- **Pass-Criteria**: SHALL hold: `ThemeSwitch` updates `ThemeManager.value`; all 15 components append `cls`/`cls_*` after defaults, reject `class_name`/`class_*` (`TypeError`), and satisfy 3-namespace parity.

#### Scenario: Traced requirement 007 holds

- **WHEN** `ThemeSwitch` switches theme mode and all 15 components are inspected for `cls`/`cls_*`, `class_name` rejection, and exports across `webcompy.ui`, `webcompy.ui.components`, and `webcompy.ui.headless`
- **THEN** `ThemeManager.value` update, `cls` pass-through, `TypeError` rejection, and three-namespace identity/separation parity SHALL hold
