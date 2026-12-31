# UI Form Controls Specification

## Purpose

First-party form controls — Input, Textarea, Select, Checkbox, Switch, Radio/RadioGroup, and the FormField wrapper — as headless/themed pairs built on the UI primitives foundation. Controls render native form elements through Light DOM custom element wrappers and bind either to a forms-module `Field` (via the framework `:bind` mechanism) or to raw value/change props. FormField composes label, control, and error region with correct ARIA wiring, deriving hydration-stable association ids from its transfer id and confining their DI provision to its own slot render pass. Validation state is exposed through the `data-state` vocabulary, and themed defaults live in the primitives stylesheet.

## Requirements

### Requirement: Form controls shall support Field binding and raw value binding [REQ-UIFORM-001]

- **Boundary**: `api`

Each control (`Input`, `Textarea`, `Select`, `Checkbox`, `Switch`, `RadioGroup`) SHALL accept `field` or `value` plus `on_change`. In field mode it SHALL bind via `:bind` (write-back sets `dirty`; blur sets `touched`). A plain `value` SHALL seed state only; a `Signal` value SHALL synchronize both ways. Supplying both modes SHALL raise `WebComPyException`.

#### Scenario: [API] Field-bound input updates validation state

- **WHEN** an `Input` bound to a required `Field` receives user text and loses focus
- **THEN** the `Field` value SHALL reflect the text, `dirty` SHALL be true after write-back, and `touched` SHALL be true after blur

#### Scenario: [API] Raw value mode works without a Field

- **WHEN** an `Input` is given a plain `value` and a change callback without a `Field`
- **THEN** user edits SHALL invoke the callback with the new value and no `Field` state SHALL be involved

#### Scenario: [API] Raw Signal value synchronizes in both directions

- **WHEN** an `Input` is given a `Signal` value that later changes programmatically
- **THEN** the rendered value SHALL reflect the new `Signal` value
- **AND** user edits SHALL write back into the same `Signal`

#### Scenario: [API] Both binding modes rejected

- **WHEN** a control is constructed with both `field` and `value` props
- **THEN** `WebComPyException` SHALL be raised identifying the conflict

### Requirement: Controls shall render native elements with framework binding [REQ-UIFORM-002]

- **Boundary**: `end-user`

`Input` and `Textarea` SHALL render native `<input>`/`<textarea>`; `Select` SHALL render a native `<select>` from value/label `options`; `Checkbox` and `Radio` SHALL render native checkbox/radio inputs. Keyboard, pointer, and form participation SHALL come from the native elements via named Light DOM custom-element wrappers preserving id-based ARIA references.

#### Scenario: [EndUser] Select renders options from props

- **WHEN** a `Select` is given three `options`
- **THEN** the native `<select>` SHALL contain three corresponding `<option>` elements and binding SHALL reflect the selected value

#### Scenario: [EndUser] Native control reaches the DOM inside its wrapper

- **WHEN** a themed `Input` renders in a browser
- **THEN** a native `<input>` SHALL be reachable in the light DOM so an external `<label for>` referencing its id resolves to it

### Requirement: Switch shall use the switch ARIA pattern [REQ-UIFORM-003]

- **Boundary**: `end-user`

`Switch` SHALL render a checkbox input with `role="switch"` and `aria-checked` `"true"`/`"false"` matching its current value, toggled by the native checkbox interaction and bound like `Checkbox`.

#### Scenario: [EndUser] Switch state is exposed correctly

- **WHEN** a bound `Switch` is toggled on
- **THEN** `aria-checked` SHALL be `"true"` and the bound value SHALL be true

### Requirement: RadioGroup shall render grouped native radios from an options prop [REQ-UIFORM-004]

- **Boundary**: `end-user`

`RadioGroup` SHALL render a `fieldset` (with `legend` only when legend text is given) holding one native radio per `options` entry, all sharing a `name` generated from its transfer id. Group value SHALL bind one `field` or raw `value`/`on_change`. Standalone `Radio` SHALL require author-supplied shared `name` and `option_value`.

#### Scenario: [EndUser] Native keyboard navigation within the group

- **WHEN** focus is on a radio in a `RadioGroup` and an arrow key is pressed
- **THEN** selection SHALL move to the adjacent radio per native behavior and the bound value SHALL update

#### Scenario: [EndUser] Group items share a generated name

- **WHEN** a `RadioGroup` renders three options
- **THEN** all three radios SHALL carry the same generated `name`, distinct from another `RadioGroup` instance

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

### Requirement: Bound controls shall expose validation state via data-state [REQ-UIFORM-006]

- **Boundary**: `end-user`

Bound controls SHALL carry `data-state="invalid"` only when touched and invalid, else `data-state="valid"`, on the native control element (`fieldset` for `RadioGroup`). Raw-mode controls SHALL carry `data-state="valid"`.

#### Scenario: [EndUser] Invalid styling hook follows gating

- **WHEN** a bound `Field` is invalid and untouched, then blurred
- **THEN** `data-state` SHALL be `"valid"` before blur and `"invalid"` after it

### Requirement: Form controls shall ship as headless/themed pairs per the foundation contract [REQ-UIFORM-007]

- **Boundary**: `api`

Each control and `FormField` SHALL exist as headless (behavior only, `data-state`, class pass-through) and themed (headless composed with token defaults in the primitives stylesheet for focus-visible, invalid, and disabled states) pairs, re-exported from `webcompy.ui`. Headless SHALL register `headless-*`; themed SHALL register `webcompy-*`.

#### Scenario: [API] Themed invalid state is visible

- **WHEN** a themed `Input` is touched-invalid
- **THEN** its styling SHALL indicate invalid with semantic tokens while keeping focus indication visible

#### Scenario: [API] Three import paths resolve

- **WHEN** `Input` is imported from `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`
- **THEN** the first SHALL yield the headless component and the second and third SHALL yield the themed component

### Requirement: FormField shall associate label and gated error regions with FileInput and FileDropzone [REQ-UIFORM-008]

- **Boundary**: `end-user`

Inside a `FormField` slot, the hidden `<input type="file">` of `FileInput`/`FileDropzone` SHALL adopt the context control id (explicit `id` wins) and, while touched-invalid, carry `aria-invalid="true"`, `aria-describedby` to the error region, with root `data-state="invalid"`. Outside the slot they SHALL NOT observe that context.

#### Scenario: [EndUser] Slotted FileDropzone receives FormField ARIA error linkage after blur or rejected touch

- **WHEN** a required `Field[list[LocalFile]]` bound to a `FileDropzone` inside `FormField({"label": "Dataset"})` becomes touched while empty
- **THEN** the `<label for>` SHALL match the hidden input `id`, the input SHALL carry `aria-invalid="true"` and `aria-describedby` to the error element, and the root SHALL carry `data-state="invalid"`

### Requirement: ui.Input SHALL forward min, max, and step attributes and preserve numeric zero [REQ-UIFORM-009]

- **Boundary**: `api`

`ui.Input` (both headless and themed, taking `TypedDict` props including `input_type`) SHALL accept `min`, `max`, and `step` as `NumAttr` (`int | float | str | SignalBase[Any] | None`), forward them using `is not None` checks (omitting `None`) onto the native `<input>`, and render `"0"` or `"0.0"` rather than `""` when its bound value is `0` or `0.0`.

#### Scenario: [API] ui.Input renders min, max, step, and zero value

- **WHEN** `ui.Input({"input_type": "number", "value": 0, "min": 0, "max": 10, "step": 0.5})` and `ui.Input({"input_type": "number", "value": 0.0, "min": None})` render
- **THEN** the first `<input>` SHALL have `value="0"`, `min="0"`, `max="10"`, and `step="0.5"`, and the second SHALL have `value="0.0"` with `min` omitted
