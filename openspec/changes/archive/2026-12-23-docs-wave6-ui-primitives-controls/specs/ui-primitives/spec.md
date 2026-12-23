# Spec Delta

## ADDED Requirements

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

Every headless component SHALL accept a `class_name` prop applied to its root element as DOM `class` (`class` is a Python keyword). Multi-part components SHALL accept documented part-specific class props. User classes SHALL be appended after framework classes. Class pass-through and `data-state` together form the headless styling surface.

#### Scenario: [API] User class reaches the root element

- **WHEN** a headless component is rendered with `class_name="my-custom"`
- **THEN** the root element's class list SHALL contain both the framework classes and `my-custom`, with `my-custom` last

### Requirement: Themed components shall compose headless components with token-based defaults [REQ-UIPRIM-003]

- **Boundary**: `end-user`

Themed components in `webcompy.ui.components` SHALL render the corresponding headless component with default class names whose rules consume design tokens (`var(--color-*)`, `var(--space-*)`, related families). Themed components SHALL carry no behavior logic and SHALL forward class pass-through props to the headless component.

#### Scenario: [EndUser] Themed component inherits headless behavior

- **WHEN** a themed component is rendered and interacted with (keyboard, state changes)
- **THEN** the behavior SHALL be identical to the underlying headless component
- **AND** the rendered markup SHALL carry the themed default classes consuming design tokens

#### Scenario: [EndUser] Override via class prop

- **WHEN** a themed component is rendered with `class_name="my-custom"`
- **THEN** `my-custom` SHALL be appended after the themed defaults so user rules win at equal specificity

### Requirement: Primitive namespaces and exports shall follow the two-layer layout [REQ-UIPRIM-004]

- **Boundary**: `api`

Headless components SHALL be importable from `webcompy.ui.headless`, themed components from `webcompy.ui.components`, and `webcompy.ui` SHALL re-export the themed components. Importing a name from `webcompy.ui` SHALL yield the themed variant.

#### Scenario: [API] Three import paths resolve correctly

- **WHEN** a developer imports `Spinner` from `webcompy.ui.headless`, from `webcompy.ui.components`, and from `webcompy.ui`
- **THEN** the first import SHALL yield the headless component
- **AND** the second and third imports SHALL yield the themed component

### Requirement: Themed primitive styles shall ship through the existing stylesheet cascade [REQ-UIPRIM-005]

- **Boundary**: `end-user`

Themed primitive styles SHALL ship in a dedicated primitives stylesheet imported by the framework UI stylesheet (`/_webcompy-ui/index.css`) within the existing `@layer` ordering. Unlayered user CSS SHALL override themed defaults without specificity escalation. The stylesheet SHALL be served wherever the framework injects its UI stylesheet.

#### Scenario: [EndUser] Primitive styles are present in served pages

- **WHEN** an application using themed primitives is served or generated
- **THEN** the document head SHALL include the framework UI stylesheet containing the primitive rules inside the components layer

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

`FileInput` and `FileDropzone` (and props types) SHALL be importable from `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`. Themed variants SHALL add no behavior logic, append user/part class props after framework defaults, consume semantic tokens in `@layer components`, meet WCAG 2.1 AA contrast in both themes, and suppress decorative transitions under reduced motion.

#### Scenario: [API] Three import paths resolve headless and themed file controls

- **WHEN** `FileDropzone` and `FileInput` are imported from `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`
- **THEN** `webcompy.ui.headless` SHALL yield the headless components and both `webcompy.ui.components` and `webcompy.ui` SHALL yield the themed components
- **AND** the headless custom elements SHALL be `headless-file-input` and `headless-file-dropzone`, and the themed custom elements SHALL be `webcompy-file-input` and `webcompy-file-dropzone`

## REMOVED Requirements

### Requirement: Headless components shall provide behavior without visual styling
**Reason**: Replaced by refreshed `REQ-UIPRIM-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-UIPRIM-001` in ADDED Requirements above.

### Requirement: Headless components shall accept class pass-through styling hooks
**Reason**: Replaced by refreshed `REQ-UIPRIM-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-UIPRIM-002` in ADDED Requirements above.

### Requirement: Themed components shall compose headless components with token-based defaults
**Reason**: Replaced by refreshed `REQ-UIPRIM-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-UIPRIM-003` in ADDED Requirements above.

### Requirement: Primitive namespaces and exports shall follow the two-layer layout
**Reason**: Replaced by refreshed `REQ-UIPRIM-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-UIPRIM-004` in ADDED Requirements above.

### Requirement: Themed primitive styles shall ship through the existing stylesheet cascade
**Reason**: Replaced by refreshed `REQ-UIPRIM-005` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-UIPRIM-005` in ADDED Requirements above.

### Requirement: Spinner shall be the first headless/themed component pair
**Reason**: Replaced by refreshed `REQ-UIPRIM-006` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-UIPRIM-006` in ADDED Requirements above.

### Requirement: FileInput and FileDropzone shall ship as two-layer headless and themed pairs with tokenized styles
**Reason**: Replaced by refreshed `REQ-UIPRIM-007` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-UIPRIM-007` in ADDED Requirements above.
