# ui-advanced-controls Specification

## Purpose

Advanced selection, range, hierarchy, navigation, and code-entry components (`Combobox`, `RangeSlider`, `TreeView`, `Breadcrumb`, `Stepper`, `CodeInput`) shipped across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

## ADDED Requirements

### Requirement: Combobox SHALL support searchable single and multi-select with overlay invariants [REQ-UIADV-001]

- **Boundary**: `end-user`

`Combobox` SHALL implement `role="combobox"` paired with a `Teleport`-mounted `role="listbox"`, hydration-stable `aria-controls`/`aria-activedescendant`, `aria-expanded`, `positioning="anchor"|"none"` (zero inline styles in SSR/`"none"`), capture-phase outside-click and scroll/resize teardown on close/unmount, `client`/`external` filtering, keyboard navigation, and removable `Chip` tags when `multiple=True`.

#### Scenario: [EndUser] Multi-select Combobox filters options, manages Chips, and cleans up overlay listeners

- **WHEN** a user filters a `multiple=True` `Combobox`, selects two options, removes one `Chip`, and closes or unmounts the control (plus SSR/`positioning="none"` render)
- **THEN** the bound selection SHALL hold one option, `aria-controls`/`aria-activedescendant`/`aria-expanded` SHALL stay synchronized, listeners SHALL tear down on close/unmount, and SSR/`"none"` SHALL emit zero inline anchor styles

### Requirement: RangeSlider SHALL maintain non-crossing low and high bounds [REQ-UIADV-002]

- **Boundary**: `end-user`

`RangeSlider` SHALL bind a `(low, high)` numeric pair constrained to `[min, max]` with `low <= high`, expose two accessible slider controls with `aria-valuemin`/`aria-valuemax`/`aria-valuenow`, and clamp thumb movement so `low` never exceeds `high`.

#### Scenario: [EndUser] Moving low thumb above high clamps to high

- **WHEN** a user attempts to set `low` to `80` while `high` is `60`
- **THEN** `low` SHALL clamp to `60` and the bound tuple SHALL equal `(60, 60)`

### Requirement: TreeView SHALL implement hierarchical expand/collapse and keyboard navigation [REQ-UIADV-003]

- **Boundary**: `end-user`

`TreeView` SHALL render nested items with `role="tree"` and `role="treeitem"`, manage `aria-expanded` and `aria-selected`, and support `ArrowDown`, `ArrowUp`, `ArrowRight` (expand or move to first child), and `ArrowLeft` (collapse or move to parent).

#### Scenario: [EndUser] ArrowRight expands a collapsed branch node

- **WHEN** focus is on a collapsed `TreeView` branch node and the user presses `ArrowRight`
- **THEN** `aria-expanded` SHALL become `"true"` and child `treeitem` nodes SHALL render

### Requirement: Breadcrumb SHALL render a semantic navigation trail with aria-current [REQ-UIADV-004]

- **Boundary**: `end-user`

`Breadcrumb` SHALL render `<nav aria-label="Breadcrumb"><ol>` items with optional links, mark the final active item with `aria-current="page"`, and render decorative separators with `aria-hidden="true"`.

#### Scenario: [EndUser] Final Breadcrumb item carries aria-current="page"

- **WHEN** `Breadcrumb` renders three items (`Home`, `Datasets`, `Q4`)
- **THEN** `"Q4"` SHALL carry `aria-current="page"` and separators SHALL carry `aria-hidden="true"`

### Requirement: Stepper SHALL display ordered step progress states and optional step selection [REQ-UIADV-005]

- **Boundary**: `end-user`

`Stepper` SHALL render ordered steps reflecting `"completed"`, `"active"` (`aria-current="step"`), `"upcoming"`, and `"error"` states, and SHALL invoke `on_step_click` only for enabled clickable steps.

#### Scenario: [EndUser] Active step carries aria-current="step"

- **WHEN** `Stepper` renders 3 steps with index `1` active
- **THEN** step `0` SHALL have `data-state="completed"`, step `1` SHALL have `aria-current="step"`, and step `2` SHALL have `data-state="upcoming"`

### Requirement: CodeInput SHALL provide monospace editing, line numbers, Tab indentation, and three-namespace parity [REQ-UIADV-006]

- **Boundary**: `end-user`

`CodeInput` SHALL render a monospace `<textarea>` (`spellcheck="false"`), optional line-number gutter, configurable `Tab` indentation, and optional `language` metadata. All 6 components SHALL accept `cls`/`cls_*` (`ClassValue`, rejecting `class_name`/`class_*` with `TypeError`) and export across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

#### Scenario: [EndUser] Pressing Tab inserts configured indentation and three-namespace cls parity holds

- **WHEN** a user presses `Tab` inside `CodeInput(indent="  ")` and all 6 components are tested for `cls`/`cls_*`, `class_name` rejection, and exports
- **THEN** two spaces SHALL be inserted at the caret, `cls`/`cls_*` SHALL append after defaults (`class_name` raising `TypeError`), and all 6 components SHALL satisfy `ui.<Name> is ui.components.<Name>` and `ui.<Name> is not ui.headless.<Name>`
