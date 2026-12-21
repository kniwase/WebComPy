# Delta Specification: ui-file-controls

## MODIFIED Requirements

### Requirement: FileInput and FileDropzone shall preserve browser User Activation via native label association and clear input value for same-file re-selection

Both headless controls SHALL render an interactive `<label>` linked via `for` to a visually hidden native `<input type="file">` carrying the resolved control `id` (omitting `for` and setting `aria-disabled="true"` when `disabled` is truthy) so mouse clicks and native `<input>` keyboard interaction (`Space` / `Enter`) invoke the browser file picker directly on the main thread. When `clearable` is `True` (default) and at least one file is selected, a sibling `<button type="button">` rendered outside the `<label>` SHALL clear the bound value to `[]` without triggering the file picker. After every `@change` extraction and whenever the bound list becomes `[]` (including via `field.reset()`), the hidden `<input>` DOM `.value` property SHALL be reset to `""`.

#### Scenario: Resetting a bound Field clears the underlying native file input value
- **WHEN** a `FileInput` bound to `field` selects a file and `field.reset()` is subsequently called
- **THEN** `field.value.value` SHALL equal `[]` and the underlying `<input type="file">` node's `value` property SHALL equal `""`
