# ui-advanced-controls Specification

## Purpose

Advanced selection, range, hierarchy, navigation, and code-entry components (`Combobox`, `RangeSlider`, `TreeView`, `Breadcrumb`, `Stepper`, `CodeInput`) shipped across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

## ADDED Requirements

### Requirement: Combobox SHALL support searchable single and multi-select with overlay invariants [REQ-UIADV-001]

- **Boundary**: `end-user`

`Combobox` SHALL implement `role="combobox"` with a `Teleport(to="body")` `role="listbox"`, `placement`/`align`, hydration-stable `aria-controls`/`aria-activedescendant` (omitted while closed/unmounted), `aria-expanded`, `positioning="anchor"|"none"` (zero inline styles in SSR/`"none"`), outside-click and scroll/resize teardown on close/unmount, `client`/`external` filtering, keyboard navigation, and removable `Chip` tags when `multiple=True`.

#### Scenario: [EndUser] Multi-select Combobox filters options, manages Chips, and cleans up overlay listeners

- **WHEN** a user filters a `multiple=True` `Combobox`, selects two options, removes one `Chip`, closes/unmounts (plus SSR/`positioning="none"` render)
- **THEN** one option SHALL remain selected, ARIA attributes SHALL synchronize (omitting dangling refs when closed), listeners SHALL tear down, and SSR/`"none"` SHALL emit zero inline anchor styles

### Requirement: RangeSlider SHALL maintain non-crossing low and high bounds [REQ-UIADV-002]

- **Boundary**: `end-user`

`RangeSlider` SHALL bind a `(low, high)` pair constrained to `[min, max]` with `min <= low <= high <= max`, expose two accessible sliders with `aria-valuemin`/`aria-valuemax`/`aria-valuenow` (keeping both thumbs operable when `low == high`), and clamp thumb movement so `low` never exceeds `high` and `high` never drops below `low`.

#### Scenario: [EndUser] Moving low above high or high below low clamps without crossing

- **WHEN** a user sets `low=80` while `high=60`, sets `high=20` while `low=50`, or drags past `[min, max]` while both thumbs meet at `low == high`
- **THEN** bounds SHALL clamp to `(60, 60)` and `(50, 50)` within `[min, max]`, and both thumbs SHALL remain independently operable

### Requirement: TreeView SHALL implement hierarchical expand/collapse and keyboard navigation [REQ-UIADV-003]

- **Boundary**: `end-user`

`TreeView` SHALL render nested items with `role="tree"` and `role="treeitem"` (rendering an empty tree when items are empty), manage `aria-expanded` and `aria-selected`, and handle `ArrowDown`, `ArrowUp`, `ArrowRight` (expand or move to first child), `ArrowLeft` (collapse, move to parent, or no-op at collapsed root/leaf), `Home`, and `End`.

#### Scenario: [EndUser] TreeView handles empty tree, expand/collapse, leaf/root ArrowLeft, and Home/End

- **WHEN** `TreeView` receives `ArrowRight` on a collapsed branch, `ArrowLeft` on a leaf and root node, `Home`/`End`, or empty items
- **THEN** `ArrowRight` SHALL expand, `ArrowLeft` SHALL move to parent (no-op at root), `Home`/`End` SHALL focus first/last visible item, and empty items SHALL render zero `treeitem` nodes

### Requirement: Breadcrumb SHALL render a semantic navigation trail with aria-current [REQ-UIADV-004]

- **Boundary**: `end-user`

`Breadcrumb` SHALL render `<nav aria-label="Breadcrumb"><ol>` items with optional links, mark the final active item (including single-item trails) with `aria-current="page"`, render decorative separators with `aria-hidden="true"`, and omit separators on empty or single-item trails.

#### Scenario: [EndUser] Breadcrumb marks final item and handles empty or single-item trails

- **WHEN** `Breadcrumb` renders `["Home", "Datasets", "Q4"]`, `["Home"]`, and `[]`
- **THEN** `"Q4"` and single `"Home"` SHALL carry `aria-current="page"`, separators SHALL carry `aria-hidden="true"`, and empty/single trails SHALL emit zero separators

### Requirement: Stepper SHALL display ordered step progress states and optional step selection [REQ-UIADV-005]

- **Boundary**: `end-user`

`Stepper` SHALL render ordered steps reflecting `"completed"`, `"active"` (`aria-current="step"`), `"upcoming"`, and `"error"` states, and SHALL invoke `on_step_click` only for enabled clickable steps.

#### Scenario: [EndUser] Stepper reflects active and error states and blocks disabled clicks

- **WHEN** `Stepper` renders 4 steps (`completed`, `active`, `error`, disabled `upcoming`) and the user clicks the disabled step
- **THEN** step `0` SHALL have `data-state="completed"`, step `1` `aria-current="step"`, step `2` `data-state="error"`, and clicking the disabled step SHALL invoke `on_step_click` zero times

### Requirement: CodeInput SHALL provide monospace editing, line numbers, and escapable Tab indentation [REQ-UIADV-006]

- **Boundary**: `end-user`

`CodeInput` SHALL render a monospace `<textarea>` (`spellcheck="false"`), optional line-number gutter counting lines accurately for empty strings (`1` line) and trailing newlines (`N + 1` lines), configurable `Tab` indentation, `Escape` toggle allowing `Tab` to exit focus without a keyboard trap (WCAG 2.1.2), and optional `language` metadata.

#### Scenario: [EndUser] CodeInput handles gutter counts, Tab indentation, and Escape focus escape

- **WHEN** `CodeInput({"indent": "  "})` renders `""` and `"a\n"`, receives `Tab`, then receives `Escape` followed by `Tab`
- **THEN** gutter counts SHALL be `1` and `2`, first `Tab` SHALL insert two spaces, and post-`Escape` `Tab` SHALL move focus out rather than inserting indentation

### Requirement: Advanced controls SHALL enforce API validation and three-namespace parity [REQ-UIADV-007]

- **Boundary**: `api`

`RangeSlider` SHALL raise `ValueError` when `min >= max`. All 6 components (`Combobox`, `RangeSlider`, `TreeView`, `Breadcrumb`, `Stepper`, `CodeInput`) SHALL use `TypedDict` props with `cls`/`cls_*` (`ClassValue`, raising `TypeError` on `class_name`/`class_*`) and export across `webcompy.ui.headless` (`headless-*`), `webcompy.ui.components` (`webcompy-*`), and `webcompy.ui`.

#### Scenario: [API] RangeSlider bounds validation and three-namespace cls parity hold for all 6 controls

- **WHEN** `RangeSlider({"min": 10, "max": 5})` runs and all 6 controls are tested with `TypedDict` `cls`/`cls_*`, `class_name`/`class_*` `TypeError`, and three-namespace imports
- **THEN** `min >= max` SHALL raise `ValueError`, `cls`/`cls_*` SHALL append after defaults, legacy props SHALL raise `TypeError`, and all 6 SHALL satisfy `ui.<Name> is ui.components.<Name>` (`is not ui.headless.<Name>`) with matching custom-element tags
