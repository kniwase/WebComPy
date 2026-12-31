## MODIFIED Requirements

### Requirement: FormField shall compose label, control, and error region with correct ARIA [REQ-UIFORM-005]

- **Boundary**: `end-user`

`FormField` SHALL require `field`, render `<label for>` for non-empty label text only, a control slot, and an error region stacking multiple errors vertically. Transfer-id-derived ids SHALL be confined to its slot render pass, including DSL subscript children; slotted controls SHALL adopt them (explicit `id` wins), siblings SHALL NOT. Only touched-invalid SHALL set `aria-invalid`/`aria-describedby`, show errors, and root `data-state`.

#### Scenario: [EndUser] Errors appear after blur, wired accessibly

- **WHEN** a required `Field` inside a `FormField` is left empty and blurred
- **THEN** the error SHALL display, the control SHALL carry `aria-invalid="true"`, and `aria-describedby` SHALL reference the error region

#### Scenario: [EndUser] No error flash before interaction

- **WHEN** a form first renders with invalid but untouched fields
- **THEN** no error SHALL display and no `aria-invalid` SHALL be present

#### Scenario: [EndUser] SSR and hydration ids match

- **WHEN** a `FormField` and its control are server-rendered and then hydrated
- **THEN** the control `id` and error region `id` SHALL equal the server-rendered markup values

#### Scenario: [EndUser] Sibling controls do not observe the provided ids

- **WHEN** a `FormField` and a separate bound control render as siblings (the control is outside the slot)
- **THEN** the standalone control SHALL NOT carry the `FormField` control id
- **AND** its `aria-describedby` SHALL NOT reference the `FormField` error region
- **AND** its `data-state` SHALL follow its own `Field` gating

#### Scenario: [EndUser] DSL subscript child adopts FormField ids while sibling stays isolated

- **WHEN** a themed `FormField` receives a bound control via subscript syntax alongside a sibling bound control
- **THEN** the subscript child SHALL adopt the `FormField` control `id` matching `<label for>`, `aria-invalid="true"`, and `aria-describedby` when touched and invalid
- **AND** the sibling control SHALL NOT receive the `FormField` control `id` or `aria-describedby`

#### Scenario: [EndUser] Multiple errors stack vertically in themed error region

- **WHEN** the themed stylesheet styles the `FormField` error region
- **THEN** the error region rule SHALL lay out multiple error messages in a vertical column with token spacing
