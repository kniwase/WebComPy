# ui-primitives Specification

## Purpose
The two-layer UI primitives provide first-party components for WebComPy applications: headless components own state, ARIA, keyboard, and focus behavior without visual styling, while themed components compose them with token-based default styles. This specification defines the shared headless contract (`data-state` vocabularies and `cls` / `cls_*` `ClassValue` pass-through rejecting legacy class-name props), themed composition and stylesheet delivery, the import layout across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`, and the `Spinner`, `FileInput`, and `FileDropzone` headless/themed pairs that establish the pattern.

## Requirements

### Requirement: Headless components shall provide behavior without visual styling [REQ-UIPRIM-001]

- **Boundary**: `end-user`

Headless components in `webcompy.ui.headless` SHALL own state, ARIA, keyboard interaction, and focus management, and SHALL NOT emit visual styling (colors, spacing, typography, borders, shadows, decorative animation). Structural CSS for positioning, display, and visibility is permitted. Each SHALL expose state via `data-state` with a documented per-component vocabulary.

#### Scenario: [EndUser] Headless component exposes state via data-state

- **WHEN** a headless component with an open/closed notion renders in each state
- **THEN** its root element SHALL carry `data-state="open"` or `data-state="closed"` respectively
- **AND** the component SHALL apply no visual styling of its own beyond structural CSS

#### Scenario: [EndUser] Keyboard interaction is built in

- **WHEN** a headless interactive component defines keyboard behavior (Escape to dismiss, arrow keys to move focus)
- **THEN** the component SHALL implement that behavior with its ARIA attributes, requiring no user code

### Requirement: Headless components shall accept class pass-through styling hooks [REQ-UIPRIM-002]

- **Boundary**: `api`

Every headless component SHALL accept `cls: ClassValue` on its root element as DOM `class`, and multi-part components SHALL accept documented `cls_*` (`ClassValue`) part props. User classes SHALL follow framework classes, collect `CssClass` rules in `RenderContext`, update reactively, and reject legacy `class_name` or `class_*` props with `TypeError`.

#### Scenario: [API] User class reaches the root element

- **WHEN** single-part and multi-part headless components render with `cls=[Styles.root, {"is-hot": hot_sig}]` and `cls_panel="custom-panel"`, or are called with `class_name="old"` or `class_panel="old"`
- **THEN** root and part class lists SHALL place user classes after framework classes (updating reactively and registering `Styles.root` in `RenderContext`), while `class_name` or `class_panel` SHALL raise `TypeError`

### Requirement: Themed components shall compose headless components with token-based defaults [REQ-UIPRIM-003]

- **Boundary**: `end-user`

Themed components in `webcompy.ui.components` SHALL render the corresponding headless component with token-consuming default classes (`var(--color-*)`, `var(--space-*)`, related families), carry zero behavior logic, forward `cls` and `cls_*` (`ClassValue`) props after themed defaults, and reject `class_name` or `class_*` props with `TypeError`.

#### Scenario: [EndUser] Themed component inherits headless behavior

- **WHEN** a themed component is rendered and interacted with (keyboard, state changes)
- **THEN** the behavior SHALL be identical to the underlying headless component
- **AND** the rendered markup SHALL carry the themed default classes consuming design tokens

#### Scenario: [EndUser] Override via class prop

- **WHEN** a themed component renders with `cls=[Styles.override, {"is-pinned": pin_sig}]` or a part `cls_*` prop, or is called with `class_name="legacy"`
- **THEN** user `cls` and `cls_*` tokens SHALL follow all framework and themed defaults (updating reactively and registering `Styles.override`), while `class_name` SHALL raise `TypeError`

### Requirement: Primitive namespaces and exports shall follow the two-layer layout [REQ-UIPRIM-004]

- **Boundary**: `api`

Headless components SHALL be importable from `webcompy.ui.headless`, themed components from `webcompy.ui.components`, and `webcompy.ui` SHALL re-export the themed components. Importing a name from `webcompy.ui` SHALL yield the themed variant.

#### Scenario: [API] Three import paths resolve correctly

- **WHEN** a developer imports `Spinner` from `webcompy.ui.headless`, from `webcompy.ui.components`, and from `webcompy.ui`
- **THEN** the first import SHALL yield the headless component
- **AND** the second and third imports SHALL yield the themed component

### Requirement: Themed primitive styles shall ship through the existing stylesheet cascade [REQ-UIPRIM-005]

- **Boundary**: `end-user`

Themed primitive styles SHALL be bundled into the hashed framework UI stylesheet (`/_webcompy-ui/index.<hash>.css`) within the existing `@layer` ordering. Unlayered user CSS SHALL override themed defaults without specificity escalation. The hashed stylesheet SHALL be linked wherever the framework injects its UI stylesheet.

#### Scenario: [EndUser] Primitive styles are present in served pages

- **WHEN** an application using themed primitives is served or generated
- **THEN** the document head SHALL include the hashed framework UI stylesheet (`/_webcompy-ui/index.<hash>.css`) containing the primitive rules inside the components layer

### Requirement: Spinner shall be the first headless/themed component pair [REQ-UIPRIM-006]

- **Boundary**: `end-user`

Headless `Spinner` SHALL render `role="status"`, an accessible label (explicit `label` as visually hidden text, or `aria-label`), and `data-state="loading"`. Themed `Spinner` SHALL render a token-based animated indicator and SHALL suppress animation under reduced-motion preference. Both SHALL honor class pass-through.

#### Scenario: [EndUser] Accessible loading indicator

- **WHEN** a themed Spinner renders with the label "Loading data"
- **THEN** the element SHALL have `role="status"` and an accessible name of "Loading data"
- **AND** the element SHALL carry `data-state="loading"`

#### Scenario: [EndUser] Reduced motion is honored

- **WHEN** the user's media preference is reduced motion
- **THEN** the themed Spinner SHALL not animate, and the static indicator SHALL remain visible

### Requirement: FileInput and FileDropzone shall ship as two-layer headless and themed pairs with tokenized styles [REQ-UIPRIM-007]

- **Boundary**: `api`

`FileInput` and `FileDropzone` (and props types) SHALL export from `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`. Themed variants SHALL add no behavior logic, append `cls` and part `cls_*` `ClassValue` props after defaults (rejecting `class_name`/`class_*` with `TypeError`), consume `@layer components` tokens at WCAG 2.1 AA contrast, and honor reduced motion.

#### Scenario: [API] Three import paths resolve headless and themed file controls

- **WHEN** `FileDropzone` and `FileInput` are imported from all three namespaces and rendered with `cls`/`cls_*` props (and tested with legacy `class_name`/`class_trigger`)
- **THEN** `webcompy.ui.headless` SHALL yield `headless-file-input`/`headless-file-dropzone`, `webcompy.ui.components` and `webcompy.ui` SHALL yield `webcompy-file-input`/`webcompy-file-dropzone`, `cls`/`cls_*` SHALL follow defaults, and `class_name`/`class_trigger` SHALL raise `TypeError`
