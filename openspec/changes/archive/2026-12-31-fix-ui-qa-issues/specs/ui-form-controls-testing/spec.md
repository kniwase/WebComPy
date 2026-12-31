## MODIFIED Requirements

### Requirement: FormField ARIA composition verification [TEST-UIFORM-005]

- **Traces**: `REQ-UIFORM-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; label `for`, untouched suppression, touched-invalid ARIA, id parity, explicit/DSL-subscript sibling confinement, standalone control without context, vertical error CSS, missing-`field` error
- **Pass-Criteria**: SHALL hold: errors and linkage appear only when touched-invalid, ids match across renders, DSL subscript children adopt ids while siblings stay isolated, error CSS stacks vertically.

#### Scenario: Traced requirement 005 holds

- **WHEN** fake-DOM renders `FormField` with slotted controls (explicit `slots` and DSL subscript) plus sibling controls, checks untouched then touched-invalid states, re-renders with the same instance ids, and inspects the themed stylesheet
- **THEN** every stated pass criterion SHALL hold with exact value equality
