# ui-advanced-controls-testing Specification

## Purpose

Verification specification for `ui-advanced-controls`: maps `REQ-UIADV-001` through `REQ-UIADV-006` 1-to-1 to deterministic tier-1 tests covering `Combobox` (with `ui-overlay` invariants), `RangeSlider`, `TreeView`, `Breadcrumb`, `Stepper`, `CodeInput`, and three-namespace parity.

## ADDED Requirements

### Requirement: Combobox search, multi-select, overlay positioning, and cleanup verification [TEST-UIADV-001]

- **Traces**: `REQ-UIADV-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `client`/`external`, `multiple=True` `Chip`, `Teleport`/`positioning`, stable ARIA IDs, listener teardown
- **Pass-Criteria**: SHALL hold: filtering/selection/`Chip` work, ARIA IDs stay stable, close/unmount removes outside-click/scroll/resize listeners, and SSR/`"none"` emits zero inline styles.

#### Scenario: Traced requirement 001 holds

- **WHEN** `Combobox` is exercised in `client`/`external` and `multiple=True` modes, SSR, `positioning="anchor"|"none"`, and close/unmount
- **THEN** selection updates, ARIA linkage, listener teardown, and zero SSR inline styles SHALL hold

### Requirement: RangeSlider non-crossing bounds verification [TEST-UIADV-002]

- **Traces**: `REQ-UIADV-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `[min, max]` clamping, non-crossing `low <= high` enforcement, `aria-valuemin`/`aria-valuemax`/`aria-valuenow`
- **Pass-Criteria**: SHALL hold: moving `low` above `high` clamps `low` to `high`, moving `high` below `low` clamps `high` to `low`, and ARIA values stay synchronized.

#### Scenario: Traced requirement 002 holds

- **WHEN** `RangeSlider` receives thumb updates attempting to invert bounds or exceed `[min, max]`
- **THEN** clamping and ARIA attributes SHALL satisfy the pass criteria

### Requirement: TreeView hierarchy and keyboard navigation verification [TEST-UIADV-003]

- **Traces**: `REQ-UIADV-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="tree"`/`treeitem`, `aria-expanded`, `aria-selected`, `ArrowDown`/`ArrowUp`/`ArrowRight`/`ArrowLeft` navigation
- **Pass-Criteria**: SHALL hold: `ArrowRight` expands collapsed branches and moves to first child when expanded; `ArrowLeft` collapses expanded branches and moves to parent when collapsed.

#### Scenario: Traced requirement 003 holds

- **WHEN** `TreeView` receives arrow-key events across nested branches and leaf nodes
- **THEN** `aria-expanded`, `aria-selected`, and visible tree items SHALL match the pass criteria

### Requirement: Breadcrumb semantic trail verification [TEST-UIADV-004]

- **Traces**: `REQ-UIADV-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `<nav aria-label="Breadcrumb"><ol>`, final item `aria-current="page"`, decorative separator `aria-hidden="true"`
- **Pass-Criteria**: SHALL hold: final item carries `aria-current="page"`, non-final linked items render anchors, and separators carry `aria-hidden="true"`.

#### Scenario: Traced requirement 004 holds

- **WHEN** `Breadcrumb` renders a multi-item trail
- **THEN** semantic nav structure, `aria-current="page"`, and separator attributes SHALL hold

### Requirement: Stepper states and clickable step verification [TEST-UIADV-005]

- **Traces**: `REQ-UIADV-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `completed`/`active`/`upcoming`/`error` states, `aria-current="step"`, `on_step_click` on enabled vs disabled steps
- **Pass-Criteria**: SHALL hold: active step carries `aria-current="step"`, states map to `data-state`, and disabled steps do not invoke `on_step_click`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `Stepper` renders across all four states and receives clicks on enabled and disabled steps
- **THEN** ARIA/data attributes and `on_step_click` counts SHALL satisfy the pass criteria

### Requirement: CodeInput Tab indentation and three-namespace parity verification [TEST-UIADV-006]

- **Traces**: `REQ-UIADV-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `spellcheck="false"`, line-number gutter, `Tab` indent, `cls`/`cls_*` ordering, `class_name`/`class_*` `TypeError`, 3-namespace parity for all 6 components
- **Pass-Criteria**: SHALL hold: `Tab` inserts indent at caret, gutter matches lines, and all 6 components append `cls`/`cls_*` after defaults, reject `class_name`/`class_*` (`TypeError`), and satisfy 3-namespace parity.

#### Scenario: Traced requirement 006 holds

- **WHEN** `CodeInput` receives `Tab` and newline edits and all 6 components are tested for `cls`/`cls_*`, `class_name` rejection, and exports across `webcompy.ui`, `webcompy.ui.components`, and `webcompy.ui.headless`
- **THEN** indentation, gutter sync, `cls` pass-through, `TypeError` rejection, and three-namespace identity/separation parity SHALL hold
