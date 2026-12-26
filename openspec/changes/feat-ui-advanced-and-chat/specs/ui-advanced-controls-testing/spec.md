# ui-advanced-controls-testing Specification

## Purpose

Verification specification for `ui-advanced-controls`: maps `REQ-UIADV-001` through `REQ-UIADV-007` 1-to-1 to deterministic tier-1 tests (plus `TEST-UIADV-FLOW-001` at tier-2 for real-browser capture-phase outside-click ordering) covering `Combobox`, `RangeSlider`, `TreeView`, `Breadcrumb`, `Stepper`, `CodeInput`, and three-namespace parity.

## ADDED Requirements

### Requirement: Combobox searchable overlay verification [TEST-UIADV-001]

- **Traces**: `REQ-UIADV-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `combobox`/`listbox`, `placement`/`align`, `Teleport`, closed ARIA, `positioning`, `client`/`external`, `Chip`, simulated outside-click/cleanup
- **Pass-Criteria**: SHALL hold: filtering and `Chip` tags work; closed ARIA refs omit; simulated outside-click/unmount removes listeners; SSR/`"none"` emits zero inline styles. Capture phase: `TEST-UIADV-FLOW-001`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `Combobox` filters, selects/removes `Chip` tags, receives simulated outside-click, unmounts, and renders in SSR/`positioning="none"`
- **THEN** every stated pass criterion SHALL hold deterministically

### Requirement: Combobox capture-phase outside interaction verification [TEST-UIADV-FLOW-001]

- **Traces**: `REQ-UIADV-001`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; real-browser capture-before-target outside click closing an open `Combobox` listbox
- **Pass-Criteria**: SHALL hold in a real browser: clicking outside closes the open `Combobox` listbox once and removes document listeners without interfering with sibling controls.

#### Scenario: Traced capture-phase Combobox flow holds

- **WHEN** the Direct Pyodide browser harness opens a `Combobox` and dispatches a real outside click
- **THEN** the listbox SHALL close once and `aria-expanded` SHALL transition to `"false"`

### Requirement: RangeSlider non-crossing clamp verification [TEST-UIADV-002]

- **Traces**: `REQ-UIADV-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `low > high` clamp, `high < low` clamp, `[min, max]` bounds, overlapping-thumb access at `low == high`, ARIA value attrs
- **Pass-Criteria**: SHALL hold: `low` clamps to `high`, `high` clamps to `low`, both stay within `[min, max]`, and both thumbs remain operable when `low == high`.

#### Scenario: Traced requirement 002 holds

- **WHEN** `RangeSlider` receives crossing `low`/`high`, out-of-range moves, and equal-value thumb interaction
- **THEN** clamped tuples, ARIA attributes, and dual-thumb operability SHALL hold

### Requirement: TreeView hierarchy and keyboard verification [TEST-UIADV-003]

- **Traces**: `REQ-UIADV-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="tree"`/`treeitem`, empty tree, `ArrowRight` expand, `ArrowLeft` collapse/parent/root no-op, `ArrowUp`/`ArrowDown`/`Home`/`End`
- **Pass-Criteria**: SHALL hold: empty tree renders zero items; `ArrowRight` expands; `ArrowLeft` collapses or moves to parent (no-op at root); `Home`/`End` focus first/last visible item.

#### Scenario: Traced requirement 003 holds

- **WHEN** `TreeView` runs with empty items and keyboard events on root, branch, and leaf nodes
- **THEN** `aria-expanded`, focus movement, and empty rendering SHALL match expectations

### Requirement: Breadcrumb semantic trail verification [TEST-UIADV-004]

- **Traces**: `REQ-UIADV-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; multi-item trail, single-item trail, empty trail, `aria-current="page"`, `aria-hidden="true"` separators
- **Pass-Criteria**: SHALL hold: final item (including single item) carries `aria-current="page"`; empty and single-item trails emit zero separators; multi-item separators carry `aria-hidden="true"`.

#### Scenario: Traced requirement 004 holds

- **WHEN** `Breadcrumb` renders 3-item, 1-item, and empty trails
- **THEN** `aria-current` and separator attributes/counts SHALL match expectations

### Requirement: Stepper progress state verification [TEST-UIADV-005]

- **Traces**: `REQ-UIADV-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `"completed"`, `"active"` (`aria-current="step"`), `"upcoming"`, `"error"`, disabled step click block
- **Pass-Criteria**: SHALL hold: all four step states expose expected attributes and clicking a disabled step invokes `on_step_click` zero times.

#### Scenario: Traced requirement 005 holds

- **WHEN** `Stepper` renders all four states and receives a click on a disabled step
- **THEN** state attributes, `aria-current="step"`, and zero click invocations SHALL hold

### Requirement: CodeInput editor behavior verification [TEST-UIADV-006]

- **Traces**: `REQ-UIADV-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `spellcheck="false"`, empty (`1`) and trailing-newline (`N+1`) gutter counts, `Tab` indentation, `Escape` focus-escape exit (WCAG 2.1.2)
- **Pass-Criteria**: SHALL hold: gutter counts match `1` for `""` and `2` for `"a\n"`; `Tab` inserts configured indentation; post-`Escape` `Tab` does not trap focus.

#### Scenario: Traced requirement 006 holds

- **WHEN** `CodeInput` renders empty and trailing-newline strings, receives `Tab`, then receives `Escape` and `Tab`
- **THEN** gutter counts, indentation insertion, and focus-escape behavior SHALL hold

### Requirement: Advanced controls API validation and three-namespace parity verification [TEST-UIADV-007]

- **Traces**: `REQ-UIADV-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `RangeSlider` `min >= max` `ValueError`, `cls`/`cls_*`, legacy `TypeError`, 3-namespace parity (6 controls)
- **Pass-Criteria**: SHALL hold: `min >= max` raises `ValueError`; all 6 controls append `cls`/`cls_*`, reject `class_name`/`class_*`, register `headless-*`/`webcompy-*`, and match 3-namespace parity.

#### Scenario: Traced requirement 007 holds

- **WHEN** invalid `RangeSlider` bounds run and all 6 controls are tested with `cls`/`cls_*`, `class_name`/`class_*`, and imports from all three namespaces
- **THEN** `ValueError`, class ordering, `TypeError` rejection, custom-element tags, and namespace identity SHALL hold exactly
