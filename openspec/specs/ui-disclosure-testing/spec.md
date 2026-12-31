# ui-disclosure-testing Specification

## Purpose

Verification specification for `ui-disclosure`: each requirement traces exactly one `REQ-UIDISC-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable in CPython with the test renderer and fake DOM port (including recorded focus), without a browser or network access.

## Requirements

### Requirement: tablist contract verification [TEST-UIDISC-001]
- **Traces**: `REQ-UIDISC-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; active and inactive tab ARIA state, mounted hidden panel preservation, uncontrolled signal-like and plain callback selection modes
- **Pass-Criteria**: SHALL hold exactly: tablist/tab/panel roles, `aria-selected`, `aria-controls`, and `data-state` values match the active tab; inactive panels stay mounted with `hidden`; uncontrolled, signal-like, and plain-plus-callback modes each activate as stated.

#### Scenario: Traced requirement 001 holds
- **WHEN** tabs render under each active-state mode and selection switches A to B and back
- **THEN** every stated pass criterion SHALL hold with exact attribute-value equality

### Requirement: arrow-key navigation verification [TEST-UIDISC-002]
- **Traces**: `REQ-UIDISC-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; Right Left wrap activation, Home End first last jump, roving tabindex and focus target
- **Pass-Criteria**: The traced behavior SHALL hold exactly: Right/Left wrap and activate, Home/End jump to first/last, recorded focus lands on the activated tab, and `tabindex` is `"0"` on active and `"-1"` on inactive tabs only.

#### Scenario: Traced requirement 002 holds
- **WHEN** keydown events ArrowRight, ArrowLeft, Home, and End are dispatched to the tablist
- **THEN** every stated pass criterion SHALL hold with exact focus-target and tabindex equality

### Requirement: hydration-stable id verification [TEST-UIDISC-003]
- **Traces**: `REQ-UIDISC-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; cross-instance disjoint id sets, aria-controls own-panel resolution, server-client id equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: two Tabs instances yield disjoint tab/panel id sets; each `aria-controls` equals its own panel id; server-rendered ids equal client-rendered ids for the same instance.

#### Scenario: Traced requirement 003 holds
- **WHEN** two Tabs groups render server-side and client-side under the same app context
- **THEN** every stated pass criterion SHALL hold with exact id-set equality

### Requirement: collapse disclosure verification [TEST-UIDISC-004]
- **Traces**: `REQ-UIDISC-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; trigger expanded and state flip, mounted content versus closed removal, callback boolean delivery, animation-disabled transition class omission
- **Pass-Criteria**: SHALL hold exactly: trigger `aria-expanded`/`data-state` flip on toggle, mounted content carries `data-state="open"`, closed content is absent, callback receives the new boolean, and disabled animation mounts without transition classes.

#### Scenario: Traced requirement 004 holds
- **WHEN** collapse triggers toggle open and closed under animated and animation-disabled configurations
- **THEN** every stated pass criterion SHALL hold with exact attribute and callback equality

### Requirement: accordion open-policy verification [TEST-UIDISC-005]
- **Traces**: `REQ-UIDISC-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; single-open sibling closure, default multi-open retention, policy-driven open and close callback sequence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: single-open leaves only the opened item open; multi-open (default) leaves toggled items open; the callback receives closed-then-open entries for policy-driven sibling closures.

#### Scenario: Traced requirement 005 holds
- **WHEN** items are opened in sequence under single-open and under default multi-open accordions
- **THEN** every stated pass criterion SHALL hold with exact open-set and callback-sequence equality

### Requirement: alert announcement-role verification [TEST-UIDISC-006]
- **Traces**: `REQ-UIDISC-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; error warning alert role mapping, info success status role mapping, dismiss hidden state and single callback
- **Pass-Criteria**: The traced behavior SHALL hold exactly: error/warning render `role="alert"`, info/success render `role="status"`; dismiss sets `hidden` on the root and invokes the dismiss callback exactly once.

#### Scenario: Traced requirement 006 holds
- **WHEN** alerts render per variant and a dismissible alert is dismissed
- **THEN** every stated pass criterion SHALL hold with exact role and hidden-state equality

### Requirement: progress ARIA verification [TEST-UIDISC-007]
- **Traces**: `REQ-UIDISC-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; determinate in-range ARIA values, above-max and below-min clamping, reversed-bounds min-max swap, indeterminate omitted value, signal-like update re-emission
- **Pass-Criteria**: SHALL hold: determinate emits clamped `aria-valuenow` with bounds and `data-state="determinate"`; values 150/100 and below-min clamp to the bound; reversed bounds emit swapped min/max; indeterminate omits `aria-valuenow`.

#### Scenario: Traced requirement 007 holds
- **WHEN** progress renders at in-range, above-max, below-min, reversed-bounds, and indeterminate inputs, then updates via signal-like props
- **THEN** every stated pass criterion SHALL hold with exact ARIA-value equality
- **AND** Signal-like updates re-emit values.

### Requirement: structural primitives verification [TEST-UIDISC-008]
- **Traces**: `REQ-UIDISC-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; badge variant and unknown neutral fallback, skeleton aria-hidden marker, card supplied-slot region count, user class ordering
- **Pass-Criteria**: The traced behavior SHALL hold exactly: Badge `data-variant` equals the prop (unknown value yields `"neutral"`); Skeleton carries `aria-hidden="true"`; Card renders a region element only for each supplied slot, with user classes appended after framework classes.

#### Scenario: Traced requirement 008 holds
- **WHEN** badge variants, skeleton shapes, and cards with full and partial slots render
- **THEN** every stated pass criterion SHALL hold with exact attribute and region-count equality

### Requirement: headless/themed pair verification [TEST-UIDISC-009]

- **Traces**: `REQ-UIDISC-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; eight-name headless/components resolution, `webcompy.ui` equal to `webcompy.ui.components`, headless exclusion, stylesheet markers, Accordion padding, Skeleton contrast
- **Pass-Criteria**: SHALL hold: eight names resolve; `webcompy.ui` exports equal `webcompy.ui.components` (no headless); stylesheet markers exist; Accordion pads inner wrappers; Skeleton uses token fallback + `color-mix`.

#### Scenario: Traced requirement 009 holds

- **WHEN** the `webcompy.ui`, `webcompy.ui.components`, and `webcompy.ui.headless` import paths are resolved and the primitives stylesheet text is inspected
- **THEN** every stated pass criterion SHALL hold with exact identity and marker-presence equality
- **AND** the primitives stylesheet SHALL contain the Accordion padding and Skeleton contrast declarations

### Requirement: Real-browser Tabs arrow-key navigation verification [TEST-UIDISC-FLOW-001]

- **Traces**: `REQ-UIDISC-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; real-browser `ArrowRight`/`ArrowLeft`/`Home`/`End` wrapping, panel visibility, DOM `activeElement` movement
- **Pass-Criteria**: SHALL hold in Direct Pyodide: arrow/Home/End keys update `aria-selected`, `tabindex`, panel `hidden`, and `document.activeElement` identically with wrapping.

#### Scenario: Traced real-browser Tabs keyboard flow holds

- **WHEN** the Direct Pyodide browser harness renders `Tabs` and dispatches `ArrowRight`, `ArrowLeft`, `Home`, and `End` from the focused active tab
- **THEN** `aria-selected`, `tabindex`, panel visibility, and `document.activeElement` SHALL move to the expected tab on every key press
