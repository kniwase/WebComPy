## MODIFIED Requirements

### Requirement: headless/themed pair verification [TEST-UIDISC-009]

- **Traces**: `REQ-UIDISC-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; eight-name headless/components resolution, `webcompy.ui` equal to `webcompy.ui.components`, headless exclusion, stylesheet markers, Accordion padding, Skeleton contrast
- **Pass-Criteria**: SHALL hold: eight names resolve; `webcompy.ui` exports equal `webcompy.ui.components` (no headless); stylesheet markers exist; Accordion pads inner wrappers; Skeleton uses token fallback + `color-mix`.

#### Scenario: Traced requirement 009 holds

- **WHEN** the `webcompy.ui`, `webcompy.ui.components`, and `webcompy.ui.headless` import paths are resolved and the primitives stylesheet text is inspected
- **THEN** every stated pass criterion SHALL hold with exact identity and marker-presence equality
- **AND** the primitives stylesheet SHALL contain the Accordion padding and Skeleton contrast declarations

## ADDED Requirements

### Requirement: Real-browser Tabs arrow-key navigation verification [TEST-UIDISC-FLOW-001]

- **Traces**: `REQ-UIDISC-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; real-browser `ArrowRight`/`ArrowLeft`/`Home`/`End` wrapping, panel visibility, DOM `activeElement` movement
- **Pass-Criteria**: SHALL hold in Direct Pyodide: arrow/Home/End keys update `aria-selected`, `tabindex`, panel `hidden`, and `document.activeElement` identically with wrapping.

#### Scenario: Traced real-browser Tabs keyboard flow holds

- **WHEN** the Direct Pyodide browser harness renders `Tabs` and dispatches `ArrowRight`, `ArrowLeft`, `Home`, and `End` from the focused active tab
- **THEN** `aria-selected`, `tabindex`, panel visibility, and `document.activeElement` SHALL move to the expected tab on every key press
