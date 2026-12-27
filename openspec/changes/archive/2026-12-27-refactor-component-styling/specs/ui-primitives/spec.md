## MODIFIED Requirements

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

### Requirement: FileInput and FileDropzone shall ship as two-layer headless and themed pairs with tokenized styles [REQ-UIPRIM-007]

- **Boundary**: `api`

`FileInput` and `FileDropzone` (and props types) SHALL export from `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`. Themed variants SHALL add no behavior logic, append `cls` and part `cls_*` `ClassValue` props after defaults (rejecting `class_name`/`class_*` with `TypeError`), consume `@layer components` tokens at WCAG 2.1 AA contrast, and honor reduced motion.

#### Scenario: [API] Three import paths resolve headless and themed file controls

- **WHEN** `FileDropzone` and `FileInput` are imported from all three namespaces and rendered with `cls`/`cls_*` props (and tested with legacy `class_name`/`class_trigger`)
- **THEN** `webcompy.ui.headless` SHALL yield `headless-file-input`/`headless-file-dropzone`, `webcompy.ui.components` and `webcompy.ui` SHALL yield `webcompy-file-input`/`webcompy-file-dropzone`, `cls`/`cls_*` SHALL follow defaults, and `class_name`/`class_trigger` SHALL raise `TypeError`
