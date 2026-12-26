## ADDED Requirements

### Requirement: Tooltip overlay lifecycle verification [TEST-UIOVERLAY-012]

- **Traces**: `REQ-UIOVERLAY-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="tooltip"`, `placement`/`align`, `Teleport`/`Transition`, closed `aria-describedby`, `positioning`, hover/focus/leave/blur/`Escape`, cleanup
- **Pass-Criteria**: SHALL hold: hover/focus opens `role="tooltip"` with `aria-describedby`; `Escape`/leave/blur closes, removes listeners, omits dangling `aria-describedby`; SSR/`"none"` emits zero inline styles.

#### Scenario: Traced requirement 012 holds

- **WHEN** `Tooltip` opens via hover/focus, closes via `Escape`/leave/blur, unmounts, and renders in SSR and `positioning="none"`
- **THEN** every stated pass criterion SHALL hold deterministically

### Requirement: Popover overlay lifecycle verification [TEST-UIOVERLAY-013]

- **Traces**: `REQ-UIOVERLAY-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="dialog"`, `placement`/`align`, `Teleport`/`Transition`, `stopPropagation()`, closed `aria-controls`, simulated outside-click/`Escape`, cleanup, `positioning`
- **Pass-Criteria**: SHALL hold: click toggles (`stopPropagation()`); simulated outside-click/`Escape` closes, cleans listeners, omits `aria-controls`; SSR/`"none"` emits zero inline styles. Capture phase: `TEST-UIOVERLAY-FLOW-001`.

#### Scenario: Traced requirement 013 holds

- **WHEN** `Popover` toggles, receives simulated outside-click and `Escape`, unmounts, and renders in SSR and `positioning="none"`
- **THEN** every stated pass criterion SHALL hold deterministically

### Requirement: Popover capture-phase outside interaction verification [TEST-UIOVERLAY-FLOW-001]

- **Traces**: `REQ-UIOVERLAY-013`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; real-browser capture-before-target outside click, own-trigger toggle, sibling-trigger handoff between two `Popover` instances
- **Pass-Criteria**: SHALL hold in a real browser: outside click closes once; own-trigger click toggles once; sibling-trigger click closes the open popover and opens the sibling (at most one `data-state="open"`).

#### Scenario: Traced capture-phase Popover flow holds

- **WHEN** the Direct Pyodide browser harness dispatches real outside, own-trigger, and sibling-trigger clicks against two rendered `Popover` instances
- **THEN** open-state counts and final `data-state` values SHALL match expectations exactly

### Requirement: Tooltip and Popover API and three-namespace parity verification [TEST-UIOVERLAY-014]

- **Traces**: `REQ-UIOVERLAY-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `TypedDict` `cls`/`cls_*` ordering, `class_name`/`class_*` `TypeError`, 3-namespace identity/separation and `headless-*`/`webcompy-*` tags
- **Pass-Criteria**: SHALL hold: `Tooltip` and `Popover` append `cls`/`cls_*` after defaults, reject `class_name`/`class_*` with `TypeError`, register `headless-*`/`webcompy-*`, and satisfy 3-namespace parity.

#### Scenario: Traced requirement 014 holds

- **WHEN** `Tooltip` and `Popover` are tested with `cls`/`cls_*`, `class_name`/`class_*`, and imports from all three namespaces
- **THEN** class ordering, `TypeError` rejection, custom-element tags, and namespace identity SHALL hold exactly
