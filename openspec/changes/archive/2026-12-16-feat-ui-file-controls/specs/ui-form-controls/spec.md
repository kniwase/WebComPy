# Spec Delta

## ADDED Requirements

### Requirement: FormField shall associate label and gated error regions with FileInput and FileDropzone

When `FileInput` or `FileDropzone` is rendered inside a `FormField` slot, its hidden native `<input type="file">` SHALL adopt `FormFieldContext.control_id` (unless overridden by an explicit `id` prop) and, while its bound `Field` is touched and invalid, SHALL carry `aria-invalid="true"`, `aria-describedby` referencing `FormFieldContext.error_id`, and `data-state="invalid"` on the control root. Sibling file controls rendered outside the `FormField` slot SHALL NOT observe that `FormFieldContext`.

#### Scenario: Slotted FileDropzone receives FormField ARIA error linkage after blur or rejected touch
- **WHEN** a required `Field[list[LocalFile]]` bound to a `FileDropzone` inside `FormField({"label": "Dataset"})` becomes touched while empty
- **THEN** the `FormField` `<label for>` SHALL match the hidden `<input type="file">` `id`, the input SHALL carry `aria-invalid="true"` and `aria-describedby` pointing to the visible error message element, and the `FileDropzone` root SHALL carry `data-state="invalid"`
